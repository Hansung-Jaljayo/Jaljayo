# 받아쓰기 모델 평가: 보드 실제 녹음(이름·명령)과 AI Hub 검증 녹음. 쓰는 법: evalsv.py 모델폴더 [이름]
import sys, os, json, re, sherpa_onnx as so, soundfile as sf, numpy as np
from scipy.signal import resample_poly
md = sys.argv[1]; tag = sys.argv[2] if len(sys.argv) > 2 else os.path.basename(md.rstrip('/'))
r = so.OfflineRecognizer.from_sense_voice(f'{md}/model.int8.onnx', f'{md}/tokens.txt', num_threads=6, language='ko', use_itn=False)
D = '영일이삼사오육칠팔구'
def sino(n):
    n = int(n)
    if n == 0: return '영'
    s = ''
    for v, u in ((1000, '천'), (100, '백'), (10, '십')):
        q = n // v; n %= v
        if q: s += ('' if q == 1 else D[q]) + u
    return s + (D[n] if n else '')
def norm(t): return re.sub(r'[\s.,?!]', '', re.sub(r'\d+', lambda m: sino(m.group()), t))
def ed(a, b):
    d = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        p, d[0] = d[0], i
        for j, y in enumerate(b, 1): p, d[j] = d[j], min(d[j] + 1, d[j - 1] + 1, p + (x != y))
    return d[-1]
def asr(f):
    a, sr = sf.read(f, dtype='float32')
    if a.ndim > 1: a = a.mean(1)
    if sr != 16000: a = resample_poly(a, 16000, sr).astype(np.float32)
    s = r.create_stream(); s.accept_waveform(16000, a); r.decode_stream(s); return s.result.text.strip()
res = {}; rows = []
for name, path in [('board', os.path.expanduser('~/aihub/eval/board.jsonl')), ('aihub_valid', os.path.expanduser('~/aihub/data/real_valid.jsonl')),
                   ('synth_valid', os.path.expanduser('~/aihub/data/synth_valid.jsonl'))]:
    if not os.path.exists(path): continue
    xs = [json.loads(l) for l in open(path)]
    E = N = ex = dup = 0
    for x in xs:
        h = asr(x['source']); a, b = norm(x['target']), norm(h)
        e = ed(a, b); E += e; N += len(a); ex += a == b
        if '침대' in x['target'] and re.search(r'침대[대데]|침데', h): dup += 1
        rows.append(dict(set=name, source=x['source'], target=x['target'], hyp=h))
    res[name] = dict(n=len(xs), cer=round(100 * E / max(N, 1), 2), exact=round(100 * ex / len(xs), 1), 침대대=dup)
    print(tag, name, res[name], flush=True)
json.dump(dict(model=tag, res=res, rows=rows), open(os.path.expanduser(f'~/aihub/eval/result_{tag}.json'), 'w'), ensure_ascii=False, indent=0)
