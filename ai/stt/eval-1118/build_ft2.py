# ft2 학습 묶음: 헷갈리는 숫자 말 중 시험용 화자(25%)는 빼고, 나머지 세 조건 소리를 두 번씩 기존 학습 묶음에 더한다.
# 합성이 망가진 소리(ft1이 거의 못 받아쓴 것: 빈 결과이거나 글자 수가 정답의 60% 미만)는 뺀다
import os, json, random, re, hashlib
random.seed(3); W = os.path.expanduser('~/aihub'); A = f'{W}/work/asr1118'
xs = [json.loads(l) for l in open(f'{A}/var.jsonl')]
hy = json.load(open(f'{A}/hyps_ft1.json'))
spks = sorted({x['spk'] for x in xs}); test = [s for s in spks if int(hashlib.md5(s.encode()).hexdigest(), 16) % 4 == 0]
json.dump(test, open(f'{A}/test_spk.json', 'w'))
def n(t): return re.sub(r'[\s.,?!]', '', t)
broken = {x['base'] for x in xs if x['cond'] == 'clean' and len(n(hy[x['key']])) < 0.6 * len(n(x['target']))}
add = [dict(key=x['key'], source=x['source'], target=x['target'], text_language='<|ko|>', cell=x['cell']) for x in xs if x['spk'] not in test and x['base'] not in broken] * 2
old = [json.loads(l) for l in open(f'{W}/data/train.jsonl')]
allt = old + add; random.shuffle(allt)
with open(f'{A}/ft2_train.jsonl', 'w') as fo:
    for x in allt: fo.write(json.dumps(x, ensure_ascii=False) + '\n')
print('시험 화자', len(test), '/', len(spks), '망가진 합성 뺌', len(broken), '더한 소리', len(add), '전체', len(allt))
