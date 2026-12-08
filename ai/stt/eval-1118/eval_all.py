# 변형 소리 전부를 받아쓰기 모델로 재서 조건(또박또박/붙여 읽기 × 그대로/빠르게/보드처럼)별로 틀린 종류를 센다. 쓰는 법: eval_all.py 모델폴더 이름 [test만]
import sys, os, re, json, collections, sherpa_onnx as so, soundfile as sf, numpy as np
md, tag = sys.argv[1], sys.argv[2]; only_test = len(sys.argv) > 3
W = os.path.expanduser('~/aihub/work/asr1118')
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
    return tot + (d or 0)
NUMRE = re.compile(r'(머리|다리)?([일이삼사오육칠팔구십]+)(도로|도|으로|로)')
def meaning(t):
    n = norm(t); return [(m[1] or '', val(m[2]), '로' in m[3]) for m in NUMRE.finditer(n)], next((v for v in ('올려', '내려', '맞춰') if v in n), '')
def kind(t, h):
    if norm(t) == norm(h): return '맞음'
    a, b = meaning(t), meaning(h)
    if a == b: return '뜻맞음'
    if [x[1] for x in a[0]] != [x[1] for x in b[0]]: return '숫자'
    if [x[2] for x in a[0]] != [x[2] for x in b[0]]: return '로'
    if [x[0] for x in a[0]] != [x[0] for x in b[0]]: return '부위'
    return '동작'
xs = [json.loads(l) for l in open(f'{W}/var.jsonl')]
if only_test:
    test = set(json.load(open(f'{W}/test_spk.json'))); xs = [x for x in xs if x['spk'] in test]
tab = collections.defaultdict(collections.Counter); hyps = {}
for x in xs:
    a, _ = sf.read(x['source'], dtype='float32'); s = r.create_stream(); s.accept_waveform(16000, a); r.decode_stream(s)
    h = s.result.text.strip(); hyps[x['key']] = h; tab[(x['set'], x['cond'])][kind(x['target'], h)] += 1
print(f'== {tag} {"(시험 화자만)" if only_test else "(전부)"} ==')
for k in sorted(tab):
    c = tab[k]; n = sum(c.values()); wrong = n - c['맞음'] - c['뜻맞음']
    print(f"{k[0]:9s} {k[1]:6s} {n:4d}개  뜻 틀림 {wrong:3d} ({100*wrong/n:4.1f}%)  숫자 {c['숫자']} · 로 {c['로']} · 부위 {c['부위']} · 동작 {c['동작']}")
json.dump(hyps, open(f'{W}/hyps_{tag}{"_test" if only_test else ""}.json', 'w'), ensure_ascii=False)
bad = [(x['target'], hyps[x['key']], x['set'], x['cond']) for x in xs if kind(x['target'], hyps[x['key']]) in ('숫자', '로')]
for t, h, s, c in bad[:60]: print(f'  [{s}/{c}] {t} → {h}')
