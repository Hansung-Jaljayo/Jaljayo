# 공통: 모델 불러오기, 문장 → 토큰(쉼표 쉼 포함), 파이토치 기준 경로(pause.py와 같은 계산)
import os, sys, types, re, glob
HERE = os.path.dirname(os.path.abspath(__file__))
VITS = os.path.join(os.path.dirname(HERE), 'vits')
sys.path.insert(0, VITS)
sys.modules.setdefault('monotonic_align', types.ModuleType('monotonic_align'))
import numpy as np
import torch
import torch.nn.functional as F
import utils, commons, attentions
from models import SynthesizerTrn
from text import cleaned_text_to_sequence
from text.symbols import symbols

CKPT = os.path.join(os.path.dirname(HERE), 'r5', 'G_18000.pth')   # 시작할 때 가장 큰 번호
SR = 22050
FR = SR / 256
SP, CM = symbols.index(' '), symbols.index(',')

# ---- pause.py 의 breaks/build 를 그대로 옮김 (verify.py 에서 원본과 같은지 확인) ----
STRONG = ('대신', '뒤에', '전에', '동안', '면', '서', '고', '지만', '니까', '는데', '은데')
WEAK = ('은', '는', '을', '를', '에', '에서', '으로', '로', '이', '가', '처럼')
BOUND = ('쪽', '것', '거', '수', '때', '데', '줄', '분', '시', '도')

def breaks(words):
    out, since = [], 0
    for i, w in enumerate(words[:-1]):
        since += 1; s = 0
        if w[-1] in ',.?!': since = 0
        elif w.endswith(STRONG) and len(w) >= 2: s = 0.17
        elif w.endswith(WEAK) and len(w) >= 2 and since >= 2 and not re.sub(r'[,.?!]', '', words[i + 1]).startswith(BOUND): s = 0.08
        if s: since = 0
        out.append(s)
    return out + [0]

def build(text):
    """comma 방식만. 반환: 토큰(빈칸 끼우기 전), {쉼표 토큰 위치(끼우기 전): 초}"""
    words = text.split(); bs = breaks(words); seq, extra = [], {}
    for w, b in zip(words, bs):
        seq += cleaned_text_to_sequence(w)
        if w is not words[-1]:
            if b: seq.append(CM); extra[len(seq) - 1] = b
            seq.append(SP)
    return seq, extra

def ids_and_pauses(text):
    """빈칸(0) 끼운 토큰 + {끼운 뒤 쉼표 위치: 초}"""
    seq, extra = build(text)
    return commons.intersperse(seq, 0), {2 * k + 1: s for k, s in extra.items()}

# ---- 모델 ----
def load_net(ckpt=CKPT):
    hps = utils.get_hparams_from_file(os.path.join(VITS, 'configs', 'jjy.json'))
    net = SynthesizerTrn(len(symbols), hps.data.filter_length // 2 + 1,
                         hps.train.segment_size // hps.data.hop_length, **hps.model).eval()
    utils.load_checkpoint(ckpt, net, None)
    return net

def torch_ref(net, text, noise_scale=0.667, noise_scale_w=0.8, seed=0, noise_w=None, noise_z=None):
    """pause.py comma 경로와 같은 계산. 잡음을 넘기면 그걸 쓰고, 아니면 pause.py처럼 seed 후 randn 순서대로.
    반환: 소리, 실제 쓴 noise_w, noise_z, 프레임 길이"""
    ids, pauses = ids_and_pauses(text)
    x = torch.LongTensor(ids)[None]; xl = torch.LongTensor([x.size(1)])
    torch.manual_seed(seed)
    with torch.no_grad():
        xx, m_p, logs_p, x_mask = net.enc_p(x, xl)
        if noise_w is None: noise_w = torch.randn(1, 2, x.size(1))
        logw = sdp_reverse(net.dp, xx, x_mask, noise_w * noise_scale_w)
        w = torch.ceil(torch.exp(logw) * x_mask)
        for j, sec in pauses.items():
            w[0, 0, j] = round(sec * FR); w[0, 0, j - 1] = w[0, 0, j + 1] = 1
        yl = torch.clamp_min(w.sum([1, 2]), 1).long()
        y_mask = commons.sequence_mask(yl, None).unsqueeze(1).to(x_mask.dtype)
        attn = commons.generate_path(w, x_mask.unsqueeze(2) * y_mask.unsqueeze(-1))
        m = torch.matmul(attn.squeeze(1), m_p.transpose(1, 2)).transpose(1, 2)
        lg = torch.matmul(attn.squeeze(1), logs_p.transpose(1, 2)).transpose(1, 2)
        if noise_z is None: noise_z = torch.randn_like(m)
        z = net.flow(m + noise_z * torch.exp(lg) * noise_scale, y_mask, g=None, reverse=True)
        a = net.dec(z * y_mask)[0, 0].numpy()
    return a, noise_w, noise_z, int(yl)

def sdp_reverse(dp, x, x_mask, z):
    """StochasticDurationPredictor reverse 와 같은 계산, 다만 잡음 z(이미 noise_scale_w 곱한 것)를 밖에서 받음"""
    x = dp.pre(x); x = dp.convs(x, x_mask); x = dp.proj(x) * x_mask
    flows = list(reversed(dp.flows)); flows = flows[:-2] + [flows[-1]]
    for flow in flows:
        z = flow(z, x_mask, g=x, reverse=True)
    return z[:, :1]

# ---- ONNX 내보내기용: 길이에 따라 파이썬 if 로 갈리는 부분을 텐서 계산으로 바꿈 ----
def _rel_emb_dynamic(self, rel, length):
    # 원래: max() 로 덧대기/자르기를 고름 → 추적 때 상수로 굳음. 항상 length 만큼 양쪽 덧대고 고정 시작점(w+1)부터 2*length-1 개.
    padded = F.pad(rel, (0, 0, length, length))
    return padded[:, self.window_size + 1: self.window_size + 2 * length]

def patch_for_export():
    attentions.MultiHeadAttention._get_relative_embeddings = _rel_emb_dynamic

def strip_weight_norm(net):
    for mod in net.modules():
        if hasattr(mod, 'weight_g'):
            torch.nn.utils.remove_weight_norm(mod)
