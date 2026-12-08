# AI Hub 실제 녹음에서 학습용·검증용을 칸마다 고르게 뽑아 16kHz wav로 꺼낸다(잘린 녹음 제외)
import json, os, re, io, zipfile, random, collections, numpy as np, soundfile as sf
from scipy.signal import resample_poly
random.seed(5)
W = os.path.expanduser('~/aihub'); rows = json.load(open(f'{W}/work/index.json'))
OK = re.compile(r'^[가-힣 .,?!]+$')
def norm(t): return re.sub(r'\s+', ' ', re.sub(r'[.,?!]', '', t)).strip()
pool = collections.defaultdict(list)
for r in rows:
    if not r.get('full') or r['q'] != 'Good' or not (1.0 <= r['sec'] <= 10) or not OK.match(r['text']): continue
    pool[('valid' if 'validation' in r['zip'] else 'train', r['top'], r['age'], r['gender'])].append(r)
CAP = {'train': 700, 'valid': 25}
out = {'train': [], 'valid': []}; zc = {}
for k in sorted(pool):
    split = k[0]; c = pool[k]; random.shuffle(c)
    for r in c[:CAP[split]]:
        z = zc.setdefault(r['zip'], zipfile.ZipFile(r['zip']))
        a, sr = sf.read(io.BytesIO(z.read(r['member'])), dtype='float32')
        if a.ndim > 1: a = a.mean(1)
        if sr != 16000: a = resample_poly(a, 16000, sr).astype(np.float32)
        d = f"{W}/data/real/{split}"; os.makedirs(d, exist_ok=True)
        f = f"{d}/{r['id']}.wav"; sf.write(f, a, 16000)
        t = norm(r['text'])
        out[split].append(dict(key=r['id'], source=f, target=t, text_language='<|ko|>', cell=f"{k[1]}_{k[2]}_{k[3]}"))
    print(k, min(len(c), CAP[split]), flush=True)
for s in out:
    with open(f'{W}/data/real_{s}.jsonl', 'w') as fo:
        for x in out[s]: fo.write(json.dumps(x, ensure_ascii=False) + '\n')
    print(s, len(out[s]))
