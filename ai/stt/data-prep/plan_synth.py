# 합성 계획: 칸(나이·성별)마다 화자 8명, 화자마다 이름 부르기 13개 + 명령 10개
import json, os, random, re, io, zipfile, numpy as np, soundfile as sf
random.seed(11)
W = os.path.expanduser('~/aihub')
rows = json.load(open(f'{W}/work/index.json'))
FRUITS = ['사과','포도','수박','딸기','자두','복숭아','바나나','토마토','키위','참외','망고','오렌지']
CALLS = [f'{f} 침대' for f in FRUITS] + ['잘 자요']
utt = list({json.loads(l)['utterance'].strip() for l in open('ai/data/datasets/v0.9-round22/train.jsonl')})
utt = [u for u in utt if 2 <= len(u) <= 40 and not re.search(r'[0-9A-Za-z]', u)]
NUM = re.compile(r'(영|일|이|삼|사|오|육|칠|팔|구|십|백)(\s?)(도|시|분|단계|번)|한 시|두 시|세 시|네 시|다섯|여섯|일곱|여덟|아홉|열')
num = [u for u in utt if NUM.search(u)]; other = [u for u in utt if not NUM.search(u)]
cells = {}
for r in rows:
    if not r.get('full') or r['q'] != 'Good' or not (2.5 <= r['sec'] <= 7.0) or len(r['text']) < 6: continue
    if re.search(r'[0-9A-Za-z]', r['text']): continue
    cells.setdefault((r['top'], r['age'], r['gender']), {}).setdefault(r['spk'] + '|' + os.path.basename(r['zip']), []).append(r)
jobs = []; refdir = f'{W}/data/ref'; os.makedirs(refdir, exist_ok=True)
for k in sorted(cells):
    spks = list(cells[k].items()); random.shuffle(spks); got = 0
    for sk, clips in spks:
        if got >= 8: break
        random.shuffle(clips); ok = None
        for r in clips[:5]:
            a, sr = sf.read(io.BytesIO(zipfile.ZipFile(r['zip']).read(r['member'])), dtype='float32')
            if a.ndim > 1: a = a.mean(1)
            if abs(len(a) / sr - r['sec']) > 0.15 or np.sqrt(np.mean(a ** 2)) < 0.01 or np.abs(a).max() > 0.99: continue
            ok = (r, a, sr); break
        if not ok: continue
        r, a, sr = ok; name = f"{k[0]}_{k[1].replace('~','-')}_{k[2][0]}_{got}"
        sf.write(f'{refdir}/{name}.wav', a, sr)
        texts = CALLS + random.sample(num, 6) + random.sample(other, 4)
        jobs.append(dict(spk=name, cell='_'.join(k), ref=f'{refdir}/{name}.wav', ref_text=r['text'], texts=texts)); got += 1
    print(k, got)
json.dump(jobs, open(f'{W}/data/synth_jobs.json', 'w'), ensure_ascii=False, indent=0)
print('화자', len(jobs), '문장', sum(len(j['texts']) for j in jobs))
