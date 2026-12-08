# 쓰는 법: say.py G_xxxx.pth 출력.wav "문장"
import sys, types
sys.modules['monotonic_align'] = types.ModuleType('monotonic_align')
import torch, soundfile as sf, utils, commons
from models import SynthesizerTrn
from text import cleaned_text_to_sequence
from text.symbols import symbols
hps = utils.get_hparams_from_file('configs/jjy.json')
net = SynthesizerTrn(len(symbols), hps.data.filter_length // 2 + 1, hps.train.segment_size // hps.data.hop_length, **hps.model).eval()
utils.load_checkpoint(sys.argv[1], net, None); torch.manual_seed(0)
seq = commons.intersperse(cleaned_text_to_sequence(sys.argv[3]), 0)
x = torch.LongTensor(seq)[None]
with torch.no_grad(): a = net.infer(x, torch.LongTensor([x.size(1)]), noise_scale=.667, noise_scale_w=0.8, length_scale=1)[0][0, 0].numpy()
sf.write(sys.argv[2], a, hps.data.sampling_rate); print(round(len(a)/hps.data.sampling_rate, 1), '초')
