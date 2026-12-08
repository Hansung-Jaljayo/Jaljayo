# 리듬 비교: C 방식(직접 넣은 쉼표 0.15초, 양옆 blank 1프레임) 고정, noise_scale 0.333 고정, 길이 흔들림(noise_scale_w) 0.4 vs 0.8, 잡음 seed 3개씩
import sys, types
sys.modules['monotonic_align'] = types.ModuleType('monotonic_align')
import torch, numpy as np, soundfile as sf, utils, commons
from models import SynthesizerTrn
from text import cleaned_text_to_sequence
from text.symbols import symbols
CM = symbols.index(','); FR = 22050 / 256
hps = utils.get_hparams_from_file('configs/jjy.json')
net = SynthesizerTrn(len(symbols), hps.data.filter_length // 2 + 1, hps.train.segment_size // hps.data.hop_length, **hps.model).eval()
utils.load_checkpoint('../r5/G_18000.pth', net, None)
def say(text, nw, seed):
    x = torch.LongTensor(commons.intersperse(cleaned_text_to_sequence(text), 0))[None]
    with torch.no_grad():
        xx, m_p, logs_p, x_mask = net.enc_p(x, torch.LongTensor([x.size(1)]))
        torch.manual_seed(seed); w = torch.ceil(torch.exp(net.dp(xx, x_mask, g=None, reverse=True, noise_scale=0.8)) * x_mask)
        for j in range(x.size(1)):
            if x[0, j].item() == CM: w[0, 0, j] = round(0.15 * FR); w[0, 0, j - 1] = w[0, 0, j + 1] = 1
        yl = torch.clamp_min(w.sum([1, 2]), 1).long(); y_mask = commons.sequence_mask(yl, None).unsqueeze(1).to(x_mask.dtype)
        attn = commons.generate_path(w, x_mask.unsqueeze(2) * y_mask.unsqueeze(-1))
        m = torch.matmul(attn.squeeze(1), m_p.transpose(1, 2)).transpose(1, 2); lg = torch.matmul(attn.squeeze(1), logs_p.transpose(1, 2)).transpose(1, 2)
        torch.manual_seed(seed + 100); z = net.flow(m + torch.randn_like(m) * torch.exp(lg) * nw, y_mask, g=None, reverse=True)
        return net.dec(z * y_mask)[0, 0].numpy()
S = [('2_삼십도로맞춤', '머리를 삼십 도로 맞췄어요.'),
     ('3_알람맞춤', '내일 아침 일곱 시, 기본 알람으로 맞췄어요.'),
     ('5_머리나다리', '머리나 다리를 말씀해 주세요.')]
g1 = np.zeros(int(22050 * 0.7)); g2 = np.zeros(int(22050 * 2.0))
for name, t in S:
    out = []
    for nw in (0.667, 0.333):
        for seed in (1, 2, 3): out += [say(t, nw, seed), g1]
        out += [g2]
    sf.write(f'../noise/{name}_소리흔들림 큼0.667세번→작음0.333세번.wav', np.concatenate(out), 22050)
print('끝')
