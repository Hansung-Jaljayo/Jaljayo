# 받은 원천(녹음) zip의 wav 이름과 라벨 zip의 json을 짝지어 화자 정보 목록을 만든다
import zipfile, json, glob, os, sys, collections
out = []
for top in ['elder', 'adult', 'child']:
    zs = glob.glob(os.path.expanduser(f'~/aihub/{top}/00*/**/*.zip'), recursive=True)
    if not zs: continue
    wav = {}
    for z in zs:
        if '원천' not in z: continue
        for n in zipfile.ZipFile(z).namelist():
            if n.endswith('.wav'): wav[os.path.basename(n)[:-4]] = (z, n)
    print(top, 'wav', len(wav), file=sys.stderr)
    for z in zs:
        if '라벨링' not in z: continue
        zf = zipfile.ZipFile(z)
        for n in zf.namelist():
            b = os.path.basename(n)[:-5]
            if not n.endswith('.json') or b not in wav: continue
            d = json.loads(zf.read(n).decode('utf-8-sig'))
            s = d['화자정보']; f = d.get('파일정보', {})
            out.append(dict(top=top, id=b, zip=wav[b][0], member=wav[b][1], text=d['전사정보']['LabelText'],
                            spk=s.get('SpeakerName'), gender=s.get('Gender'), age=s.get('Age'),
                            sec=float(f.get('FileLength') or 0), q=d.get('기타정보', {}).get('QualityStatus'),
                            dev=d.get('환경정보', {}).get('RecordingDevice'), noise=d.get('환경정보', {}).get('NoiseEnviron')))
json.dump(out, open(os.path.expanduser('~/aihub/work/index.json'), 'w'), ensure_ascii=False)
c = collections.Counter((r['top'], r['age'], r['gender']) for r in out)
for k in sorted(c): print(k, c[k])
