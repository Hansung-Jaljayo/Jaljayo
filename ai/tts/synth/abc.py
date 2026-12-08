# 쉼 원인 가리기: A 쉼표 없음 / B 직접 넣은 쉼표 + 모델이 정한 길이 / C B와 같은 계산 결과에서 쉼표 길이만 0.15초로 강제(양옆 blank 1프레임, 이전 방식)
# 판 G_18000(총 42000) 고정, 설정 3(noise_scale 0.333, noise_scale_w 0.4), 잡음 seed 고정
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
def front(text):
    x = torch.LongTensor(commons.intersperse(cleaned_text_to_sequence(text), 0))[None]
    with torch.no_grad():
        xx, m_p, logs_p, x_mask = net.enc_p(x, torch.LongTensor([x.size(1)]))
        torch.manual_seed(1); logw = net.dp(xx, x_mask, g=None, reverse=True, noise_scale=0.4)
    return x, m_p, logs_p, x_mask, torch.ceil(torch.exp(logw) * x_mask)
def back(m_p, logs_p, x_mask, w):
    with torch.no_grad():
        yl = torch.clamp_min(w.sum([1, 2]), 1).long(); y_mask = commons.sequence_mask(yl, None).unsqueeze(1).to(x_mask.dtype)
        attn = commons.generate_path(w, x_mask.unsqueeze(2) * y_mask.unsqueeze(-1))
        m = torch.matmul(attn.squeeze(1), m_p.transpose(1, 2)).transpose(1, 2); lg = torch.matmul(attn.squeeze(1), logs_p.transpose(1, 2)).transpose(1, 2)
        torch.manual_seed(2); z = net.flow(m + torch.randn_like(m) * torch.exp(lg) * 0.333, y_mask, g=None, reverse=True)
        return net.dec(z * y_mask)[0, 0].numpy()
S = [('1_사과침대', '네 사과 침대예요.', '네, 사과 침대예요.'),
     ('2_삼십도로맞춤', '머리를 삼십 도로 맞췄어요.', None),
     ('3_알람맞춤', '내일 아침 일곱 시 기본 알람으로 맞췄어요.', '내일 아침 일곱 시, 기본 알람으로 맞췄어요.'),
     ('4_시계안내', '시계가 맞지 않아 알람이 멈춰 있어요. 스마트폰 잘자요 앱을 켜서 연결하면 다시 울려요.', '시계가 맞지 않아, 알람이 멈춰 있어요. 스마트폰 잘자요 앱을 켜서 연결하면, 다시 울려요.'),
     ('5_머리나다리', '머리나 다리를 말씀해 주세요.', None)]
gap = np.zeros(int(22050 * 0.8))
log = open('../abc/쉼표위치와길이.txt', 'w')
for name, a_txt, b_txt in S:
    x, m_p, logs_p, x_mask, w = front(a_txt); A = back(m_p, logs_p, x_mask, w)
    if b_txt is None:
        sf.write(f'../abc/{name}_A(쉼표없음).wav', A, 22050); log.write(f'{name}: 짧은 문장이라 쉼표 없음(A만)\n'); continue
    x, m_p, logs_p, x_mask, w = front(b_txt); B = back(m_p, logs_p, x_mask, w)
    wc = w.clone(); idx = [j for j in range(x.size(1)) if x[0, j].item() == CM]
    for j in idx: log.write(f'{name}: 쉼표 위치 {j}, 모델이 정한 길이 {int(w[0,0,j])}프레임({w[0,0,j].item()/FR:.2f}초), 양옆 blank {int(w[0,0,j-1])}/{int(w[0,0,j+1])}프레임\n')
    for j in idx: wc[0, 0, j] = round(0.15 * FR); wc[0, 0, j - 1] = wc[0, 0, j + 1] = 1
    C = back(m_p, logs_p, x_mask, wc)
    sf.write(f'../abc/{name}_A→B→C.wav', np.concatenate([A, gap, B, gap, C]), 22050)
log.close(); print(open('../abc/쉼표위치와길이.txt').read())
