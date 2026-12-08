# 나이·성별 칸마다 화자 한 명, 3~6초 또렷한 녹음 하나를 고른다
import json, os, random, zipfile, io, numpy as np, soundfile as sf
random.seed(7)
rows = json.load(open(os.path.expanduser('~/aihub/work/index.json')))
cells = {}
for r in rows:
    if r['q'] != 'Good' or not (3.0 <= r['sec'] <= 6.0) or len(r['text']) < 8: continue
    cells.setdefault((r['age'], r['gender']), []).append(r)
od = os.path.expanduser('~/aihub/work/ref'); os.makedirs(od, exist_ok=True)
picked = []
for k in sorted(cells):
    c = cells[k]; random.shuffle(c)
    for r in c[:40]:
        a, sr = sf.read(io.BytesIO(zipfile.ZipFile(r['zip']).read(r['member'])), dtype='float32')
        if a.ndim > 1: a = a.mean(1)
        rms = np.sqrt(np.mean(a**2)); peak = np.abs(a).max()
        # 너무 작거나 찌그러진 녹음은 뺀다
        if rms < 0.01 or peak > 0.99: continue
        # 11/16: 일부 녹음은 설명서 길이보다 짧게 잘려 있다. 실제 길이가 맞는 것만 쓴다
        if abs(len(a)/sr - r['sec']) > 0.15: continue
        age = k[0].replace('~', '-'); g = 'F' if k[1] == 'Female' else 'M'
        name = f"{age}_{g}"
        sf.write(f"{od}/{name}.wav", a, sr)
        picked.append(dict(name=name, text=r['text'], sr=sr, sec=round(len(a)/sr, 2), spk=r['spk'], id=r['id']))
        break
json.dump(picked, open(f"{od}/picked.json", 'w'), ensure_ascii=False, indent=1)
for p in picked: print(p['name'], p['sec'], p['text'])
