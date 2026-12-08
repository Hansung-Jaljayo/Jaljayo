# 실제 말처럼: 같은 154문장을 ① 띄어쓰기 없이 ② 소리 나는 대로(십또·시보·시브로) 적어 읽힌다. 정답 글은 원래 문장. 화자는 문장마다 새로 3명
import json, random, os, re
random.seed(29)
W = os.path.expanduser('~/aihub')
base = list(dict.fromkeys(l.split('\t')[1] for l in open(f'{W}/work/confuse/manifest.tsv')))
def phon(t):
    s = t.replace(' ', '')
    for a, b in (('십오', '시보'), ('십으로', '시브로'), ('십도', '십또'), ('올려줘', '올려줘'), ('맞춰줘', '마춰줘')): s = s.replace(a, b)
    return s
old = json.load(open(f'{W}/data/synth_jobs.json')); spk = {j['spk']: j for j in old}
byCell = {}
for j in old: byCell.setdefault(j['cell'], []).append(j['spk'])
cells = sorted(byCell); jobs = {}; label = {}
for t in base:
    for style, say in (('nospace', t.replace(' ', '')), ('phon', phon(t))):
        for c in random.sample(cells, 3):
            s = random.choice(byCell[c]); j = jobs.setdefault(s, dict(spk=s, cell=c, ref=spk[s]['ref'], ref_text=spk[s]['ref_text'], texts=[], labels=[]))
            j['texts'].append(say); j['labels'].append(t)
json.dump(list(jobs.values()), open('jobs.json', 'w'), ensure_ascii=False, indent=0)
print('소리', sum(len(j['texts']) for j in jobs.values()), '예:', phon('머리 십오 도로 올려 줘'), phon('다리 이십으로 올려 줘'))
