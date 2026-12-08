# 헷갈리는 숫자 말 전부: 부위 × 5도 단위 숫자 × "도·도로·(으)로" × 올려·내려·맞춰. 문장마다 AI Hub 화자 3명(서로 다른 나이·성별 칸)
import json, random, os
random.seed(17)
W = os.path.expanduser('~/aihub')
NUM = {5: '오', 10: '십', 15: '십오', 20: '이십', 25: '이십오', 30: '삼십', 35: '삼십오', 40: '사십', 45: '사십오', 50: '오십', 55: '오십오', 60: '육십'}
LIM = {'머리': 60, '다리': 40}
def ro(n): return n + ('으로' if n.endswith('십') else '로')   # 받침 ㅂ이면 으로
texts = []
for p, lim in LIM.items():
    for v, n in NUM.items():
        if v > lim: continue
        texts += [f'{p} {n} 도 올려 줘', f'{p} {n} 도로 올려 줘', f'{p} {ro(n)} 올려 줘',
                  f'{p} {n} 도 내려 줘', f'{p} {n} 도로 내려 줘', f'{p} {n} 도로 맞춰 줘']
for _ in range(20):
    a = random.choice([v for v in NUM if v <= 60]); b = random.choice([v for v in NUM if v <= 40])
    texts += [f'머리 {NUM[a]} 도 다리 {NUM[b]} 도 올려 줘', f'머리 {NUM[a]} 도 다리 {NUM[b]} 도로 맞춰 줘']
texts = list(dict.fromkeys(texts))
old = json.load(open(f'{W}/data/synth_jobs.json'))
spk = {j['spk']: j for j in old}
byCell = {}
for j in old: byCell.setdefault(j['cell'], []).append(j['spk'])
cells = sorted(byCell)
jobs = {}
for i, t in enumerate(texts):
    for c in random.sample(cells, 3):
        s = random.choice(byCell[c]); j = jobs.setdefault(s, dict(spk=s, cell=c, ref=spk[s]['ref'], ref_text=spk[s]['ref_text'], texts=[]))
        j['texts'].append(t)
json.dump(list(jobs.values()), open('jobs.json', 'w'), ensure_ascii=False, indent=0)
print('문장', len(texts), '소리', sum(len(j['texts']) for j in jobs.values()), '화자', len(jobs))
