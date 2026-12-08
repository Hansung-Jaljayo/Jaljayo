# 말투 표본 142개 + 새 문장을 합쳐 학습 추가분(1,746개)을 만들고 검사합니다(2026-10-17)
#
# 새 문장은 style_1017_posture.py, style_1017_alarm.py, style_1017_other.py, style_1017_more.py, style_1017_fix.py에 정답과 함께 있습니다.
# 검사: 규격(check.py parse), 공용 정답 목록(answers.json) 모양, 글자 규칙(문장부호·숫자·영문·같은 낱말 연속),
#       같은 문장 중복, 학습·개발·새 평가와 똑같은 문장, 학습과 띄어쓰기만 다른 문장, 개발·새 평가와 앞말·말끝만 다른 문장,
#       앞말·말끝을 지운 글자가 같은데 정답이 다른 경우(글자 비교일 뿐 뜻 전체를 본 검사는 아님),
#       새 평가와 글자 겹침 0.8 이상, 개발과 0.9 이상. 학습과 앞말·말끝만 다른 문장은 말투 변형이라 막지 않고 종류별로 셉니다.
# 새 평가 146개는 겹침 검사에만 쓰고 문장을 화면이나 파일에 적지 않습니다.
#
# 실행: python3 ai/data/scripts/build_style_1017.py [--write]
#   --write가 있으면 문제 0개일 때 ai/data/gen/style_1746_1017.tsv와 .md를 씁니다.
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
# 학습·개발·새 평가와 겹쳐서 뺀 문장(2차 검사), 1,746개에 맞추려고 뺀 4개, 검수 뒤 학습과 띄어쓰기만 달라 뺀 34개.
# 1차 검사에서 걸린 문장과 지금 울리는 알람을 멈추는 말·시각 대답으로도 읽히는 unclear는 문장 파일에서 바로 지웠습니다
L.DROP.update("""
머리 부분|다리 영도로 내려|아까 거로 다시|이분만 더|아 오분만|딱 오분만 더|지금 시각 알려줘|뭐라고 했어|다시 들려줘
에어컨 온도 낮춰|침대 데워줘|오늘 회사에서 혼났어|엄마랑 통화했어|그거 하지 말자|예약 다 취소|응 그렇게 해줘|어 그래 해줘
티비 자세로 바꿔바|독서 자세로 바꿔바|잠자세 예약 열두시로 바꿔|저녁 알람 지워줘|침대 진동 켜|십분만 더 잘게|방금 말 다시 해줘
머리 이십도 올려바|등받이 오도만 올려|티비 자세 예약 없애|지금 몇시냐|못 들었다 다시 말해
머리 십오도 내려줘|다리 이십도 더 올려|잠자세 예약 취소해|알람 맞춰줘|알람 다시 켜줘|일곱시 알람 지워|토요일 알람 지워줘
주말 알람 꺼줘|알람 꺼놔|이십분만 미뤄줘|아니아니|발쪽|이번 한번만|일곱시|다섯시 사십분|여덟시 십분|저녁 여섯시|새벽 네시|열두시
배달 시켜줘|침대 흔들어줘|몇시냐|몇시나 됐어|몇시 몇분이야|내일 알람 몇시야|맞춰놓은 알람 알려줘|주말에 뭐하지|뭐해|되돌려놔
다음 알람 한번 쉬어|알람 다시 켜놔|일곱시 반 알람 켜줘|알람 몇개 있어|내일 몇시 알람이야
그래서 어떻게 됐냐면|아 웃겨 죽겠네|알람 하나만 해놔|오늘 세시에 알람""".replace('\n', '|').split('|'))
import style_1017_posture, style_1017_alarm, style_1017_other, style_1017_more, style_1017_fix  # noqa: 문장을 L.ROWS에 채움

DATA = os.path.join(ROOT, 'data', 'datasets', 'v0.6')
SAMPLE = os.path.join(ROOT, 'data', 'gen', 'style_sample_1017.tsv')
OUT = os.path.join(ROOT, 'data', 'gen', 'style_1746_1017')
TARGET = 1746
SIM = 0.6      # 이 이상은 개수만 알림
SIM_HARD = 0.8 # 새 평가와 이 이상이면 문제(평가 점수가 부풀지 않게)
SIM_DEV = 0.9  # 개발과 이 이상이면 문제. 승인된 표본(s)은 빼지 않고 알림만
# 표본에서 뺀 것과 겹침 기준을 넘어도 남긴 것. 새 평가 문장은 읽지 않고 코드로 낱말 수와 정답 같음만 셌습니다.
# 남긴 3개는 평가와 따로 떨어진 표현이라는 뜻이 아니라, 허용하기로 한 기본 표현 공유이면서 뜻을 가르는 예라는 뜻입니다
SAMPLE_DROP = {
    's026': '새 평가 문장에 "좀" 하나를 더한 모양이고 정답도 같음(평가 문장을 사실상 다시 쓴 것)',
    's103': '개발 문장에 "뭐" 하나를 더한 모양이고 정답도 같음',
    's121': '"내일 아침에 해줘"는 날짜·오전 대답으로도 읽혀 unclear의 확실한 예가 아님',
}
SAMPLE_KEEP = {
    's001': '새 평가와 0.8. 기본 표현 "머리 올려"를 같이 쓰는 경우로, 각도를 말하지 않은 기본 올리기와 숫자를 말한 올리기를 가르는 예',
    's012': '새 평가와 0.86. 기본 표현을 같이 쓰는 경우로, 숫자가 "좀"보다 먼저라는 규칙과 각도 값을 가르는 예',
    's018': '새 평가와 0.8. 기본 표현을 같이 쓰는 경우로, 잔다는 말보다 말한 부위가 먼저라는 규칙을 가르는 예',
}
LEAD = r'^(야|아|어|음|저기|나|지금|그냥|자|에이)\s+'  # 좀·쫌은 조금(small)이라 지우지 않음


def norm(q):
    q = q.strip()
    while True:
        q2 = re.sub(LEAD, '', q)
        if q2 == q: break
        q = q2
    q = q.replace(' ', '')
    return re.sub(r'(바|봐|줘|줄래|주라|라|요)$', '', q) or q


def load_jsonl(name):
    return [json.loads(l) for l in open(os.path.join(DATA, name))]


def main():
    sample = []
    for line in open(SAMPLE):
        if line.startswith('#') or not line.strip(): continue
        i, q, out, grp = line.rstrip('\n').split('\t')
        if i not in SAMPLE_DROP: sample.append((i, q, out, grp))
    new = [(f'n{k + 1:04d}', q, out, grp) for k, (q, out, grp) in enumerate(L.ROWS)]
    rows = sample + new
    train, dev, test = load_jsonl('train.jsonl'), load_jsonl('dev.jsonl'), load_jsonl('test.jsonl')
    # 학습에 이미 합쳐진 이 추가분(id가 style-1017-)은 빼고 원래 학습과만 비교
    train = [d for d in train if not d['id'].startswith('style-1017-')]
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

    exact = {'train': {d['utterance']: d['output'] for d in train}, 'dev': {d['utterance']: d['output'] for d in dev},
             'test': {d['utterance']: d['output'] for d in test}}
    normed = {k: defaultdict(set) for k in exact}
    for k, src in (('train', train), ('dev', dev), ('test', test)):
        for d in src: normed[k][norm(d['utterance'])].add(d['output'])
    nospace = {d['utterance'].replace(' ', ''): d['utterance'] for d in train}
    normed_src = defaultdict(list)
    for d in train: normed_src[norm(d['utterance'])].append((d['utterance'], d['output']))
    variants = []
    mine = defaultdict(set)
    for i, q, out, grp in rows: mine[norm(q)].add((out, i, q))
    for n, outs in mine.items():
        if len({o for o, _, _ in outs}) > 1: issues['추가분 안에서 같은 말 다른 정답'].append(sorted((i, q, o[:70]) for o, i, q in outs))
    for i, q, out, grp in rows:
        for k in exact:
            shown = q if k != 'test' else '(새 평가 문장은 적지 않음)'
            if q in exact[k]: issues[f'{k}와 똑같은 문장'].append((i, q, shown))
            elif k == 'train' and q.replace(' ', '') in nospace: issues['train와 띄어쓰기만 다름'].append((i, q, nospace[q.replace(' ', '')]))
            elif norm(q) in normed[k]:
                if out in normed[k][norm(q)]:
                    if k == 'train': variants.append((i, q, *variant_kind(q, out, normed_src[norm(q)])))
                    else: issues[f'{k}와 앞말·말끝만 다름(정답 같음)'].append((i, q))
                else: issues[f'{k}와 같은 말인데 정답 다름'].append((i, q, k == 'test' and '-' or sorted(normed[k][norm(q)])[0][:70]))

    # 개발·새 평가와 글자 겹침
    soft = Counter(); sample_sim = []
    for k, src in (('dev', dev), ('test', test)):
        cands = [d['utterance'].replace(' ', '') for d in src]
        for i, q, out, grp in rows:
            a = q.replace(' ', '')
            best, who = 0, ''
            for b in cands:
                sm = SequenceMatcher(None, a, b)
                if sm.real_quick_ratio() < SIM or sm.quick_ratio() < SIM: continue
                r = sm.ratio()
                if r > best: best, who = r, b
            hard_at = SIM_HARD if k == 'test' else SIM_DEV
            if best >= hard_at and i not in SAMPLE_KEEP: issues[f'{k}와 글자 겹침 {hard_at} 이상'].append((i, q, round(best, 2), who if k == 'dev' else '-'))
            elif best >= hard_at: sample_sim.append((k, i, q, round(best, 2)))
            elif best >= SIM: soft[k] += 1

    # 개수
    def key(out):
        m = re.match(r'<(\w+)>\((.*)\)<maum_end>', out); tok, body = m.groups()
        kv = dict(p.split('=', 1) for p in body.split(', ')) if body else {}
        return tok + ' ' + kv.get('command', kv.get('type', kv.get('reason', '')))
    per = Counter(key(o) for _, _, o, _ in rows)
    grp = Counter(g for *_, g in rows)
    print('합계', len(rows), '(표본', len(sample), '+ 새', len(new), ') 목표', TARGET)
    print('갈래', dict(grp))
    print('글자 겹침 0.6 이상 문제 기준 미만(알림만)', dict(soft))
    print('표본 중 겹침 기준 이상(이유를 적고 남김)', sample_sim)
    print('학습과 앞말·말끝만 다름(말투 변형, 막지 않음)', dict(Counter(v[3] for v in variants)))
    for k, v in sorted(per.items()): print(f'  {v:4d} {k}')
    for k, v in issues.items():
        print(f'## {k}: {len(v)}')
        for x in v[:200]: print('   ', x)

    hard = list(issues)
    if '--write' in sys.argv:
        if len(rows) != TARGET or any(issues[k] for k in hard):
            print('쓰지 않음: 개수나 문제를 먼저 고쳐야 합니다'); return
        write(rows, per, grp, variants, sample_sim, soft)


def variant_kind(q, out, cands):
    """학습에서 앞말·말끝을 지운 글자가 같고 정답도 같은 문장과 어디가 다른지: 앞말, 말끝, 앞말과 말끝"""
    def split(x):
        body = x
        while True:
            y = re.sub(LEAD, '', body)
            if y == body: return x[:len(x) - len(body)].split(), body.replace(' ', '')
            body = y
    best = None
    for t, o in cands:
        if o != out: continue
        (pq, bq), (pt, bt) = split(q), split(t)
        kind = {(True, False): '앞말', (False, True): '말끝', (True, True): '앞말과 말끝'}[(pq != pt, bq != bt)]
        rank = ['앞말', '말끝', '앞말과 말끝'].index(kind)
        if best is None or rank < best[0]: best = (rank, t, kind)
    return best[1], best[2]


def write(rows, per, grp, variants, sample_sim, soft):
    with open(OUT + '.tsv', 'w') as f:
        f.write('# 말투 확장 학습 추가분 1,746개(2026-10-17). 표본(s) + 새 문장(n). 열: id, 문장, 정답, 갈래\n')
        f.write('# 만든 파일: ai/data/scripts/build_style_1017.py (새 문장 원본은 style_1017_posture·alarm·other·more·fix.py)\n')
        for r in rows: f.write('\t'.join(r) + '\n')
    names = ['unclear', '새칸', '짝', '경계', '말투']
    ns = sum(1 for r in rows if r[0].startswith('s'))
    M = ['# 말투 확장 학습 추가분 1,746개 (2026-10-17)', '',
         f'`ai/data/gen/style_1746_1017.tsv`를 사람이 읽게 풀어 쓴 표입니다. v0.6 규칙 기준이고, 표본 {ns}개(s)에 새 문장 {len(rows) - ns}개(n)를 더했습니다.', '',
         '## 검사', '',
         '- 규격, 공용 정답 목록, 문장부호·숫자·영문, 같은 낱말 연속: 문제 0',
         '- 추가분 안 중복 0. 학습·개발·새 평가와 똑같은 문장 0. 학습과 띄어쓰기만 다른 문장 0',
         '- 개발·새 평가와 앞말·말끝만 다른 문장 0. 새 평가와 글자 겹침 0.8 이상 0(아래 표본 예외 3개 뺌), 개발과 0.9 이상 0',
         '- 앞말·말끝을 지운 글자가 같은데 정답이 다른 경우 0. 글자 비교일 뿐이고 뜻 전체를 검사한 것은 아님',
         f'- 글자 겹침 0.6 이상이지만 기준 미만(알림만): 개발 {soft["dev"]}개, 새 평가 {soft["test"]}개. 짧은 말이 많아 "발 올려"와 "올려"도 0.8이 됨',
         f'- 학습과 앞말·말끝만 다르고 정답이 같은 문장 {len(variants)}개(말투 변형이라 남김): ' + ', '.join(f'{k} {v}개' for k, v in Counter(v[3] for v in variants).most_common()), '',
         '### 표본에서 뺀 것', '', '| 번호 | 이유 |', '|---|---|'] + [f'| {k} | {v} |' for k, v in SAMPLE_DROP.items()] + ['',
         '### 겹침 기준을 넘어도 남긴 표본', '', '| 번호 | 문장 | 이유 |', '|---|---|---|'] + \
        [f'| {i} | {q} | {SAMPLE_KEEP[i]} |' for _, i, q, _ in sample_sim] + ['',
         '### 학습과 앞말·말끝만 다른 문장', '', '| 번호 | 추가분 문장 | 학습 문장 | 다른 곳 |', '|---|---|---|---|'] + \
        [f'| {i} | {q} | {t} | {kind} |' for i, q, t, kind in variants] + ['',
         '## 개수', '', '| 갈래 | 개수 |', '|---|---:|'] + [f'| {g} | {grp[g]} |' for g in names] + ['', '| 기능 | 개수 |', '|---|---:|'] + \
        [f'| {k} | {v} |' for k, v in sorted(per.items())] + ['']
    for g in names:
        sub = [r for r in rows if r[3] == g]
        M += [f'## {g} ({len(sub)}개)', '', '| 번호 | 문장 | 정답 풀이 |', '|---|---|---|']
        M += [f'| {i} | {q} | {explain(o)} |' for i, q, o, _ in sub] + ['']
    open(OUT + '.md', 'w').write('\n'.join(M))
    print('씀:', OUT + '.tsv', OUT + '.md')


if __name__ == '__main__':
    main()
