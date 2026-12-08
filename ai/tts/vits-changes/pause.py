# 말 덩어리 사이에 짧은 쉼 넣기(다시 학습 없이, 길이 정하는 단계에서만 바꿈)
# 쓰는 법: pause.py G.pth 출력.wav 방식(none|space|comma) "문장"
import sys, types, re
sys.modules['monotonic_align'] = types.ModuleType('monotonic_align')
import torch, soundfile as sf, utils, commons
from models import SynthesizerTrn
from text import cleaned_text_to_sequence
from text.symbols import symbols
SP, CM = symbols.index(' '), symbols.index(',')
STRONG = ('대신', '뒤에', '전에', '동안', '면', '서', '고', '지만', '니까', '는데', '은데')
WEAK = ('은', '는', '을', '를', '에', '에서', '으로', '로', '이', '가', '처럼')
BOUND = ('쪽', '것', '거', '수', '때', '데', '줄', '분', '시', '도')   # 앞말에 붙어 한 덩어리인 말
FR = 22050 / 256   # 1초 = 86.1 프레임

def breaks(words):
    """단어 뒤마다 쉴 길이(초). 문장부호로 끝나는 단어는 이미 쉬니까 0."""
    out, since = [], 0
    for i, w in enumerate(words[:-1]):
        since += 1; s = 0
        if w[-1] in ',.?!': since = 0
        elif w.endswith(STRONG) and len(w) >= 2: s = 0.17
        elif w.endswith(WEAK) and len(w) >= 2 and since >= 2 and not re.sub(r'[,.?!]', '', words[i + 1]).startswith(BOUND): s = 0.08
        if s: since = 0
        out.append(s)
    return out + [0]

def build(text, mode):
    words = text.split(); bs = breaks(words); seq, extra = [], {}
    for w, b in zip(words, bs):
        seq += cleaned_text_to_sequence(w)
        if w is not words[-1]:
            if b and mode == 'comma': seq.append(CM); extra[len(seq) - 1] = ('set', b)
            seq.append(SP)
            if b and mode == 'space': extra[len(seq) - 1] = ('add', b)
    return seq, extra, ' '.join(w + (' /' if b else '') for w, b in zip(words, bs))

hps = utils.get_hparams_from_file('configs/jjy.json')
net = SynthesizerTrn(len(symbols), hps.data.filter_length // 2 + 1, hps.train.segment_size // hps.data.hop_length, **hps.model).eval()
utils.load_checkpoint(sys.argv[1], net, None)
mode, text = sys.argv[3], sys.argv[4]
seq, extra, shown = build(text, mode)
seq = commons.intersperse(seq, 0)
x = torch.LongTensor(seq)[None]; xl = torch.LongTensor([x.size(1)])
torch.manual_seed(0)
with torch.no_grad():
    xx, m_p, logs_p, x_mask = net.enc_p(x, xl)
    logw = net.dp(xx, x_mask, g=None, reverse=True, noise_scale=0.8)
    w = torch.ceil(torch.exp(logw) * x_mask)
    for k, (how, sec) in extra.items():
        j = 2 * k + 1
        if how == 'add': w[0, 0, j] += round(sec * FR)
        else: w[0, 0, j] = round(sec * FR); w[0, 0, j - 1] = w[0, 0, j + 1] = 1
    yl = torch.clamp_min(w.sum([1, 2]), 1).long()
    y_mask = commons.sequence_mask(yl, None).unsqueeze(1).to(x_mask.dtype)
    attn = commons.generate_path(w, x_mask.unsqueeze(2) * y_mask.unsqueeze(-1))
    m = torch.matmul(attn.squeeze(1), m_p.transpose(1, 2)).transpose(1, 2)
    lg = torch.matmul(attn.squeeze(1), logs_p.transpose(1, 2)).transpose(1, 2)
    z = net.flow(m + torch.randn_like(m) * torch.exp(lg) * 0.667, y_mask, g=None, reverse=True)
    a = net.dec(z * y_mask)[0, 0].numpy()
sf.write(sys.argv[2], a, hps.data.sampling_rate)
print(mode, round(len(a) / hps.data.sampling_rate, 1), '초 |', shown)
