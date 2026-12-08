# 헷갈리는 숫자 말(또박또박 462 + 붙여 읽기 924)을 16kHz로 바꾸고 세 가지로 만든다: 그대로 / 1.3배 빠르게 / 보드 마이크처럼(방 울림+보드 잡음)
import os, json, random, numpy as np, soundfile as sf, librosa
from scipy.signal import resample_poly, fftconvolve
random.seed(5); np.random.seed(5)
W = os.path.expanduser('~/aihub'); O = f'{W}/work/asr1118/var'
pcm = os.path.expanduser('~/GoodNight/ai-training-v5/reports/next-step-1107/round22/board_archive_1115/cont/cont-1115-165326.pcm')
noise = np.fromfile(pcm, dtype='<i2', count=16000 * 70).astype(np.float32) / 32768.0
def rir(rt):
    n = int(16000 * rt); t = np.arange(n) / 16000
    h = np.random.randn(n) * np.exp(-6.9 * t / rt); h[0] = 1.0; return (h / np.abs(h).sum() * 4).astype(np.float32)
def trim(a):
    i = np.where(np.abs(a) > 0.02 * np.abs(a).max())[0]
    return a[max(0, i[0] - 800): i[-1] + 800] if len(i) else a
def pad(a): return np.concatenate([np.zeros(random.randint(1600, 6400), np.float32), a, np.zeros(random.randint(3200, 8000), np.float32)])
def board(a):
    a = fftconvolve(a, rir(random.uniform(0.15, 0.5)))[:len(a) + 1600]; a = pad(a)
    s = random.randint(0, len(noise) - len(a) - 1); nz = noise[s:s + len(a)]
    a = a + nz * (np.sqrt(np.mean(a ** 2)) / (np.sqrt(np.mean(nz ** 2)) + 1e-9)) / 10 ** (random.uniform(5, 25) / 20)
    return a
rows = []
for setname in ('confuse', 'confuse2'):
    for l in open(f'{W}/work/{setname}/manifest.tsv'):
        x = l.rstrip('\n').split('\t'); f, t, spk, cell = x[:4]
        rows.append((setname, f, t, spk, cell))
out = []
for setname, f, t, spk, cell in rows:
    a, sr = sf.read(f, dtype='float32'); a = trim(resample_poly(a, 16000, sr).astype(np.float32)); base = f'{setname}_{os.path.basename(f)[:-4]}'
    for cond, b in (('clean', pad(a)), ('fast', pad(librosa.effects.time_stretch(a, rate=1.3))), ('board', board(a))):
        os.makedirs(f'{O}/{cond}', exist_ok=True); g = f'{O}/{cond}/{base}.wav'
        sf.write(g, (b / (np.abs(b).max() + 1e-9) * random.uniform(0.3, 0.9)).astype(np.float32), 16000)
        out.append(dict(key=f'{base}_{cond}', source=g, target=t, text_language='<|ko|>', cell=cell, spk=spk, set=setname, cond=cond, base=base))
with open(f'{W}/work/asr1118/var.jsonl', 'w') as fo:
    for x in out: fo.write(json.dumps(x, ensure_ascii=False) + '\n')
print('변형 소리', len(out))
