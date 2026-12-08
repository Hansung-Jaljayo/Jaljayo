# 맥(CPU)에서 저장본으로 시험 문장 읽기. 쓰는 법: infer_mac.py G_xxxx.pth 출력폴더 noise_scale
import sys, os, types
sys.modules['monotonic_align'] = types.ModuleType('monotonic_align')  # 읽기에는 안 씀
import torch, soundfile as sf, utils, commons
from models import SynthesizerTrn
from text import cleaned_text_to_sequence
from text.symbols import symbols
TEXTS = [l.split('\t', 1)[1].strip() for l in open('../sample_24000/texts.txt')]
hps = utils.get_hparams_from_file('configs/jjy.json')
net = SynthesizerTrn(len(symbols), hps.data.filter_length // 2 + 1, hps.train.segment_size // hps.data.hop_length, **hps.model).eval()
utils.load_checkpoint(sys.argv[1], net, None)
out = sys.argv[2]; ns = float(sys.argv[3]); os.makedirs(out, exist_ok=True)
torch.manual_seed(0)
for i, t in enumerate(TEXTS):
    seq = cleaned_text_to_sequence(t)
    if hps.data.add_blank: seq = commons.intersperse(seq, 0)
    x = torch.LongTensor(seq)[None]; xl = torch.LongTensor([x.size(1)])
    with torch.no_grad(): a = net.infer(x, xl, noise_scale=ns, noise_scale_w=0.8, length_scale=1)[0][0, 0].numpy()
    sf.write(f'{out}/{i:02d}.wav', a, hps.data.sampling_rate)
print('끝', out)
