# 헷갈리는 숫자 말을 받아쓰기 모델로 받아써서 틀린 곳을 종류별로 센다. 쓰는 법: eval.py 모델폴더 이름
import sys, os, re, json, collections, sherpa_onnx as so, soundfile as sf, numpy as np
from scipy.signal import resample_poly
md, tag = sys.argv[1], sys.argv[2]
r = so.OfflineRecognizer.from_sense_voice(f'{md}/model.int8.onnx', f'{md}/tokens.txt', num_threads=8, language='ko', use_itn=False)
D = '영일이삼사오육칠팔구'
def sino(n):
    n = int(n); s = ''
    if n == 0: return '영'
    for v, u in ((100, '백'), (10, '십')):
        q = n // v; n %= v
        if q: s += ('' if q == 1 else D[q]) + u
    return s + (D[n] if n else '')
def norm(t): return re.sub(r'[\s.,?!]', '', re.sub(r'\d+', lambda m: sino(m.group()), t))
def val(s):
    tot = 0; d = None
    for ch in s:
        if ch in D: d = D.index(ch)
        elif ch == '십': tot += (d if d is not None else 1) * 10; d = None
        elif ch == '백': tot += (d if d is not None else 1) * 100; d = None
    return tot + (d or 0)
# 뜻: [(부위, 숫자, "로" 붙음)] + 동작
NUMRE = re.compile(r'(머리|다리)?([일이삼사오육칠팔구십백]+)(도로|도|으로|로)')
def meaning(t):
    n = norm(t)
    nums = [(m[1] or '', val(m[2]), '로' in m[3]) for m in NUMRE.finditer(n)]
    verb = next((v for v in ('올려', '내려', '맞춰') if v in n), '')
    return nums, verb
def asr(f):
    a, sr = sf.read(f, dtype='float32')
    if a.ndim > 1: a = a.mean(1)
    if sr != 16000: a = resample_poly(a, 16000, sr).astype(np.float32)
    s = r.create_stream(); s.accept_waveform(16000, a); r.decode_stream(s); return s.result.text.strip()
rows = [l.rstrip('\n').split('\t') for l in open('manifest.tsv')]
kind = collections.Counter(); bad = []
for f, t, spk, cell in rows:
    h = asr(f); a, b = meaning(t), meaning(h)
    if norm(t) == norm(h): kind['완전히 맞음'] += 1; continue
    if a == b: kind['뜻은 맞음(글자만 다름)'] += 1; continue
    an, bn = a[0], b[0]
    if [x[1] for x in an] != [x[1] for x in bn]: k = '숫자 틀림'
    elif [x[2] for x in an] != [x[2] for x in bn]: k = '"로" 틀림'
    elif [x[0] for x in an] != [x[0] for x in bn]: k = '부위 틀림'
    else: k = '동작 틀림'
    kind[k] += 1; bad.append(dict(kind=k, target=t, hyp=h, cell=cell, file=f))
n = len(rows)
print(tag, '소리', n, {k: f'{v}({100*v/n:.1f}%)' for k, v in kind.most_common()})
for k in ('숫자 틀림', '"로" 틀림', '부위 틀림', '동작 틀림'):
    xs = [b for b in bad if b['kind'] == k]
    if xs: print(f'\n[{k}] {len(xs)}개'); [print(f"  {b['target']}  →  {b['hyp']}   ({b['cell']})") for b in xs[:40]]
json.dump(bad, open(f'bad_{tag}.json', 'w'), ensure_ascii=False, indent=0)
