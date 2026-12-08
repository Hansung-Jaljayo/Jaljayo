# 학습 묶음 만들기: 합성 소리(16kHz로)에 보드 마이크 잡음·방 울림·끝 늘이기·크기 변화를 입히고, 실제 사람 녹음과 합친다
# 화자 칸마다 한 명은 검증용으로 빼 둔다(synth_valid). 보드 녹음(평가)은 쓰지 않는다. 잡음은 보드 통째 녹음의 말 없는 앞 70초만 쓴다
import os, json, random, numpy as np, soundfile as sf, librosa
from scipy.signal import resample_poly, fftconvolve
random.seed(21); np.random.seed(21)
W = os.path.expanduser('~/aihub/data'); od = f'{W}/aug'; os.makedirs(od, exist_ok=True)
pcm = os.path.expanduser('~/GoodNight/ai-training-v5/reports/next-step-1107/round22/board_archive_1115/cont/cont-1115-165326.pcm')
noise = np.fromfile(pcm, dtype='<i2', count=16000 * 70).astype(np.float32) / 32768.0
def rir(rt):
    n = int(16000 * rt); t = np.arange(n) / 16000
    h = np.random.randn(n) * np.exp(-6.9 * t / rt); h[0] = 1.0; return (h / np.abs(h).sum() * 4).astype(np.float32)
def stretch_tail(a, frac):
    # 마지막 글자 부분(끝 frac)을 1.6~2.2배로 늘인다("침대애")
    k = int(len(a) * (1 - frac)); tail = librosa.effects.time_stretch(a[k:], rate=1 / random.uniform(1.6, 2.2))
    return np.concatenate([a[:k], tail])
def trim(a):
    i = np.where(np.abs(a) > 0.02 * np.abs(a).max())[0]
    return a[max(0, i[0] - 800): i[-1] + 800] if len(i) else a
def aug(a, kind):
    if kind in ('tail', 'full') : a = stretch_tail(a, random.uniform(0.15, 0.25))
    if kind in ('room', 'full'): a = fftconvolve(a, rir(random.uniform(0.15, 0.5)))[:len(a) + 1600]
    a = np.concatenate([np.zeros(random.randint(1600, 6400), np.float32), a, np.zeros(random.randint(3200, 8000), np.float32)])
    if kind != 'clean':
        s = random.randint(0, len(noise) - len(a) - 1); nz = noise[s:s + len(a)]
        snr = random.uniform(5, 25)   # 말소리 대 잡음 비(dB)
        a = a + nz * (np.sqrt(np.mean(a ** 2)) / (np.sqrt(np.mean(nz ** 2)) + 1e-9)) / 10 ** (snr / 20)
    return (a / (np.abs(a).max() + 1e-9) * random.uniform(0.3, 0.9)).astype(np.float32)
man = [l.rstrip('\n').split('\t') for l in open(f'{W}/synth_manifest.tsv')]
cells = {}
for f, t, spk, cell in man: cells.setdefault(cell, set()).add(spk)
hold = {sorted(v)[0] for v in cells.values() if len(v) >= 3}
tr, va = [], []
for f, t, spk, cell in man:
    a, sr = sf.read(f, dtype='float32'); a = trim(resample_poly(a, 16000, sr).astype(np.float32))
    base = os.path.basename(f)[:-4]
    if spk in hold:
        g = f'{od}/{base}_v.wav'; sf.write(g, aug(a, 'room'), 16000); va.append(dict(key=base, source=g, target=t, text_language='<|ko|>', cell=cell)); continue
    kinds = ['clean', random.choice(['room', 'noise'])] + (['tail', 'full'] if '침대' in t else [])
    for kd in kinds:
        g = f'{od}/{base}_{kd}.wav'; sf.write(g, aug(a, kd), 16000)
        tr.append(dict(key=f'{base}_{kd}', source=g, target=t, text_language='<|ko|>', cell=cell))
real = [json.loads(l) for l in open(f'{W}/real_train.jsonl')]
allt = tr + real; random.shuffle(allt)
for name, xs in (('train.jsonl', allt), ('synth_valid.jsonl', va)):
    with open(f'{W}/{name}', 'w') as fo:
        for x in xs: fo.write(json.dumps(x, ensure_ascii=False) + '\n')
print('합성 학습', len(tr), '실제 학습', len(real), '합성 검증', len(va), '검증 화자', len(hold))
