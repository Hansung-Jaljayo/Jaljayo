# 보드 마이크 실제 녹음 평가 묶음(학습에 쓰지 않음). 정답을 아는 것만: 이름 점수로 이름이 확정된 부르기 + 11/15 현상황 표의 확실한 구간
import os, re, json, glob
R = os.path.expanduser('~/GoodNight/ai-training-v5/reports/next-step-1107/round22')
out = []; seen = set()
for d in [f'{R}/board_archive_1115/rec', f'{R}/stt_1115/rec']:
    for l in open(f'{d}/list.tsv'):
        p = l.rstrip('\n').split('\t'); f = p[0]
        m = re.search(r'\[이름 (\S+) ', l)
        if m and m.group(1) != '-' and f not in seen:
            out.append(dict(source=f'{d}/{f}', target=f'{m.group(1)} 침대', kind='name')); seen.add(f)
KNOWN = {'011911': '사과 침대', '011958': '사과 침대', '012047': '사과 침대', '012135': '사과 침대',
         '011927': '복숭아 침대', '012013': '복숭아 침대', '012058': '복숭아 침대', '012153': '복숭아 침대',
         **{k: '포도 침대' for k in ['011943', '012027', '012031', '012114', '012119', '012207', '012222', '012248', '012310']},
         '012231': '삼십 도 이십 도 올려 줘', '012255': '머리 삼십 도 올려 줘', '012318': '알람 일곱 시에 맞춰 줘', '012330': '오전 일곱 시'}
for f in sorted(glob.glob(f'{R}/stt_1115/rec/1115-*.wav')):
    if f.endswith('-raw.wav'): continue
    k = os.path.basename(f)[5:11]
    if k in KNOWN and os.path.basename(f) not in seen:
        out.append(dict(source=f, target=KNOWN[k], kind='name' if '침대' in KNOWN[k] else 'cmd')); seen.add(os.path.basename(f))
with open(os.path.expanduser('~/aihub/eval/board.jsonl'), 'w') as fo:
    for x in out: fo.write(json.dumps(x, ensure_ascii=False) + '\n')
print(len(out), sum(x['kind'] == 'name' for x in out))
