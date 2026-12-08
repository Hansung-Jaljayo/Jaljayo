# 2차 학습 약점 보강 문장 600개를 만들고 검사합니다(2026-10-18)
#
# 2차 모델(v06-1)의 새 평가 오답에서 약점 "종류"만 가져와 새로 쓴 문장입니다. 평가 문장을 복사하거나 값만 바꾸지 않습니다.
# 문장 원본: style_1018_weak.py, 검사로 뺀 만큼 채운 style_1018_fill.py(정답 만드는 함수는 style_1017_lib.py). 갈래 칸은 약점 종류입니다.
# 검사: 규격(check.py parse), 공용 정답 목록(answers.json) 모양, 글자 규칙(문장부호·숫자·영문·같은 낱말 연속), 같은 문장 중복,
#       학습(10,000)·개발·새 평가와 똑같은 문장, 학습과 띄어쓰기만 다른 문장, 개발·새 평가와 앞말·말끝만 다른 문장,
#       앞말·말끝을 지운 글자가 같은데 정답이 다른 경우(글자 비교일 뿐 뜻 검사는 아님),
#       새 평가와 글자 겹침 0.75 이상(평가 문장을 본 뒤 쓴 문장이라 1,746개 때의 0.8보다 엄하게), 개발과 0.9 이상.
# 실행: python3 ai/data/scripts/build_style_1018.py [--write]  → ai/data/gen/style_600_1018.tsv, .md
import json, os, re, sys
from collections import Counter, defaultdict
from difflib import SequenceMatcher
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(ROOT, 'spec'))
from check import parse
from build_answers import shape_of
from explain_answer import explain
import style_1017_lib as L
# 검사로 뺀 문장: 학습·새 평가와 똑같거나 새 평가와 0.75 이상, 개발과 0.9 이상(1차·2차 검사)
L.DROP.update("""
테레비 보자|휴식|기본 자세|영시 반|머리 위로|티비|독서|책자세로 해|알람 구십분 늦춰줘|위에 거 올려|위 올려|위쪽 십도 올려
밑에 십도 올려|이 각도 책자세로 해둬|책 볼 자세 해|글 좀 읽을래|쉬고 싶어|오늘 이십시 반 알람|이십일시|다리이 내려줘|으음 티비 볼래
티티비 볼래|자고 싶다|자고 싶네|잘 거니까 다 펴줘|잠자고 싶어|그만 자고 싶어|잘 거니까 다리만 내려|잠자세 예약한 거 없애줘
머리 오십도로 올려|다 내려라|전부 평평하게 해|다 내려놔|다 올려줘
밑에 각도 이십오도로|위에 부분 움직여바|시집 좀 읽을래|음음 책 읽을래|머리 육십도로 올려바""".replace('\n', '|').split('|'))
import style_1018_weak, style_1018_fill  # noqa: 문장을 L.ROWS에 채움

DATA = os.path.join(ROOT, 'data', 'datasets', 'v0.6')
OUT = os.path.join(ROOT, 'data', 'gen', 'style_600_1018')
TARGET = 600
SIM, SIM_TEST, SIM_DEV = 0.6, 0.75, 0.9
LEAD = r'^(야|아|어|음|저기|나|지금|그냥|자|에이)\s+'  # 좀·쫌은 조금(small)이라 지우지 않음


def norm(q):
    q = q.strip()
    while True:
        q2 = re.sub(LEAD, '', q)
        if q2 == q: break
        q = q2
    q = q.replace(' ', '')
    return re.sub(r'(바|봐|줘|줄래|주라|라|요)$', '', q) or q


def load(name):
    return [json.loads(l) for l in open(os.path.join(DATA, name))]


def key(out):
    m = re.match(r'<(\w+)>\((.*)\)<maum_end>', out); tok, body = m.groups()
    kv = dict(p.split('=', 1) for p in body.split(', ')) if body else {}
    return tok + ' ' + kv.get('command', kv.get('type', kv.get('reason', '')))


def main():
    rows = [(f'w{k + 1:03d}', q, out, grp) for k, (q, out, grp) in enumerate(L.ROWS)]
    train, dev, test = load('train.jsonl'), load('dev.jsonl'), load('test.jsonl')
    shapes = {r['shape'] for r in json.load(open(os.path.join(ROOT, 'data', 'answers', 'answers.json')))}
    issues = defaultdict(list)
    seen = {}
    for i, q, out, grp in rows:
        err = parse(out)
        if err: issues['규격 위반'].append((i, q, err)); continue
        if shape_of(out) not in shapes: issues['정답 목록에 없는 모양'].append((i, q, shape_of(out)))
        if re.search(r'[.,?!~\'"]', q): issues['문장부호'].append((i, q))
        if re.search(r'[A-Za-z0-9]', q): issues['영문·숫자'].append((i, q))
        if re.search(r'(^|\s)(\S+)\s+\2(\s|$)', q): issues['같은 낱말 연속'].append((i, q))
        if q in seen: issues['추가분 안 중복'].append((i, q, seen[q]))
        seen.setdefault(q, i)
    mine = defaultdict(set)
    for i, q, out, grp in rows: mine[norm(q)].add((out, i, q))
    for n, outs in mine.items():
        if len({o for o, _, _ in outs}) > 1: issues['추가분 안 같은 말 다른 정답'].append(sorted((i, q, o[:70]) for o, i, q in outs))
    nospace = {d['utterance'].replace(' ', ''): d['utterance'] for d in train}
    variants = Counter()
    for k, src in (('train', train), ('dev', dev), ('test', test)):
        exact = {d['utterance'] for d in src}
        normed = defaultdict(set)
        for d in src: normed[norm(d['utterance'])].add(d['output'])
        for i, q, out, grp in rows:
            if q in exact: issues[f'{k}와 똑같은 문장'].append((i, q))
            elif k == 'train' and q.replace(' ', '') in nospace: issues['train와 띄어쓰기만 다름'].append((i, q, nospace[q.replace(' ', '')]))
            elif norm(q) in normed[k]:
                if out not in normed[k][norm(q)]: issues[f'{k}와 같은 말인데 정답 다름'].append((i, q, sorted(normed[k][norm(q)])[0][:70]))
                elif k == 'train': variants['학습과 앞말·말끝만 다름(남김)'] += 1
                else: issues[f'{k}와 앞말·말끝만 다름'].append((i, q))
    soft = Counter()
    for k, src, hard in (('dev', dev, SIM_DEV), ('test', test, SIM_TEST)):
        cands = [d['utterance'].replace(' ', '') for d in src]
        for i, q, out, grp in rows:
            a = q.replace(' ', ''); best = 0
            for b in cands:
                sm = SequenceMatcher(None, a, b)
                if sm.real_quick_ratio() < SIM or sm.quick_ratio() < SIM: continue
                best = max(best, sm.ratio())
            if best >= hard: issues[f'{k}와 글자 겹침 {hard} 이상'].append((i, q, round(best, 2)))
            elif best >= SIM: soft[k] += 1
    per = Counter(key(o) for _, _, o, _ in rows)
    grp = Counter(g for *_, g in rows)
    print('합계', len(rows), '목표', TARGET)
    print('약점 종류', dict(grp))
    print('글자 겹침 0.6 이상 기준 미만(알림만)', dict(soft), dict(variants))
    for k, v in sorted(per.items()): print(f'  {v:4d} {k}')
    for k, v in issues.items():
        print(f'## {k}: {len(v)}')
        for x in v[:300]: print('   ', x)
    if '--write' in sys.argv:
        if len(rows) != TARGET or any(issues.values()): print('쓰지 않음: 개수나 문제를 먼저 고쳐야 합니다'); return
        with open(OUT + '.tsv', 'w') as f:
            f.write('# 2차 학습 약점 보강 600개(2026-10-18). 열: id, 문장, 정답, 약점 종류\n')
            f.write('# 만든 파일: ai/data/scripts/build_style_1018.py (문장 원본 style_1018_weak.py)\n')
            for r in rows: f.write('\t'.join(r) + '\n')
        names = list(dict.fromkeys(g for *_, g in rows))
        M = ['# 2차 학습 약점 보강 600개 (2026-10-18)', '',
             '`ai/data/gen/style_600_1018.tsv`를 사람이 읽게 풀어 쓴 표입니다. 2차 모델의 새 평가 오답에서 약점 종류만 가져와 새로 썼습니다.', '',
             '## 검사', '',
             '- 규격, 공용 정답 목록, 문장부호·숫자·영문, 같은 낱말 연속, 추가분 안 중복: 문제 0',
             '- 학습(10,000)·개발·새 평가와 똑같은 문장 0, 학습과 띄어쓰기만 다른 문장 0, 개발·새 평가와 앞말·말끝만 다른 문장 0',
             '- 앞말·말끝을 지운 글자가 같은데 정답이 다른 경우 0(글자 비교일 뿐 뜻 검사는 아님)',
             f'- 새 평가와 글자 겹침 0.75 이상 0, 개발과 0.9 이상 0. 0.6 이상 기준 미만은 개발 {soft["dev"]}개, 새 평가 {soft["test"]}개(알림만)',
             f'- 학습과 앞말·말끝만 다르고 정답이 같은 문장 {variants["학습과 앞말·말끝만 다름(남김)"]}개(말투 변형이라 남김)', '',
             '## 개수', '', '| 약점 종류 | 개수 |', '|---|---:|'] + [f'| {g} | {grp[g]} |' for g in names] + ['', '| 기능 | 개수 |', '|---|---:|'] + \
            [f'| {k} | {v} |' for k, v in sorted(per.items())] + ['']
        for g in names:
            M += [f'## {g} ({grp[g]}개)', '', '| 번호 | 문장 | 정답 풀이 |', '|---|---|---|']
            M += [f'| {i} | {q} | {explain(o)} |' for i, q, o, gg in rows if gg == g] + ['']
        open(OUT + '.md', 'w').write('\n'.join(M))
        print('씀:', OUT + '.tsv', OUT + '.md')


if __name__ == '__main__':
    main()
