# 정답 출력의 값 종류로 칸을 나눈다(2026-10-21 지시).
# 칸 = 명령 + 항목마다 값 종류. 열거형 값(up·down·target·delta·yes·no 등)은 그대로 칸을 가르고,
# 숫자·시각처럼 값이 이어지는 항목은 종류로 묶는다(20도 올려와 30도 올려는 같은 칸).
# 가능한 조합은 규격 검사(check.parse)를 통과하는 조합 전부. 학습 문장이 0개인 칸도 표에 나온다.
# 쓰는 법: python3 output_cells_1021.py <자료.jsonl 또는 .json> [<결과 접두어>]
#   자료의 각 줄에서 output 칸만 읽는다(문장은 읽지 않음). 개발·평가 파일도 같은 정의로 셀 수 있다.
import json, sys, itertools, os
from collections import Counter
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'spec'))
from v07.spec import SPEC, ANSWER_VALUES
from v07.check import parse, PAT

WEEK = ['mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun']
# 종류 이름과, 가능한 조합을 만들 때 쓰는 대표 값
KINDS = {
    'angle': {'숫자': '30', 'max': 'max', 'small': 'small', 'none': 'none'},
    'time': {'값': '07:00', 'none': 'none'},
    'date': {'today': 'today', 'tomorrow': 'tomorrow', '+2': '+2', '요일': 'sat', '다음주요일': 'next_sat', 'none': 'none'},
    'skip_date': {'today': 'today', 'tomorrow': 'tomorrow', '+2': '+2', '요일': 'sat', '다음주요일': 'next_sat', 'this_weekend': 'this_weekend', 'none': 'none'},
    'days': {'none': 'none', 'daily': 'daily', 'weekdays': 'weekdays', 'weekend': 'weekend', '요일하나': 'mon', '요일여럿': 'mon+wed'},
    'target': {'시각': '07:00', 'all': 'all', 'none': 'none'},
    'period': {'숫자': '3', 'none': 'none'},
}
ANSWER_KINDS = {'answer_date': {'today': 'today', 'tomorrow': 'tomorrow', '+2': '+2', '요일': 'sat', '다음주요일': 'next_sat'},
                'answer_time': {'오전시각': 'am_07:00', '오후시각': 'pm_07:00', '시각': '07:00'},
                'answer_number': {'숫자': '30'}, 'answer_duration': {'값': '00:30'}}

def kind_of(kind, v, kv):
    if isinstance(kind, list): return v
    if kind == 'answer':
        allowed = ANSWER_VALUES[kv['type']]
        if isinstance(allowed, list): return v
        if allowed == 'answer_time': return {'am_': '오전시각', 'pm_': '오후시각'}.get(v[:3], '시각')
        if allowed == 'answer_date': return kind_of('date', v, kv)
        return next(iter(ANSWER_KINDS[allowed]))
    if kind == 'angle': return v if v in ('max', 'small', 'none') else '숫자'
    if kind in ('time', 'period'): return 'none' if v == 'none' else next(iter(KINDS[kind]))
    if kind == 'target': return v if v in ('all', 'none') else '시각'
    if kind in ('date', 'skip_date'):
        if v.startswith('next_'): return '다음주요일'
        return '요일' if v in WEEK else v
    if kind == 'days':
        if v in ('none', 'daily', 'weekdays', 'weekend'): return v
        return '요일하나' if '+' not in v else '요일여럿'
    raise ValueError(kind)

def cell_of(out):
    tok, body = PAT.fullmatch(out).groups()
    kv = dict(p.split('=', 1) for p in body.split(', ')) if body else {}
    cmd = kv.pop('command', None)
    return (tok, cmd), tuple(kind_of(k, kv[n], kv) for n, _, k in SPEC[tok, cmd])

def render(tok, cmd, pairs):
    body = ', '.join(([f'command={cmd}'] if cmd else []) + [f'{n}={v}' for n, v in pairs])
    return f'<{tok}>({body})<maum_end>'

def possible():
    # 명령마다 항목별 종류의 곱을 만들고 규격 검사를 통과하는 조합만 남긴다
    cells = {}
    for (tok, cmd), fs in SPEC.items():
        if tok == 'maum_2' and cmd is None:
            for t, allowed in ANSWER_VALUES.items():
                opts = {v: v for v in allowed} if isinstance(allowed, list) else ANSWER_KINDS[allowed]
                for name, rep in opts.items():
                    cells.setdefault((tok, cmd), []).append((t, name))
            continue
        opts = [({v: v for v in k} if isinstance(k, list) else KINDS[k]) for _, _, k in fs]
        for combo in itertools.product(*[list(o.items()) for o in opts]):
            out = render(tok, cmd, [(fs[i][0], rep) for i, (_, rep) in enumerate(combo)])
            if parse(out) is None:
                cells.setdefault((tok, cmd), []).append(tuple(name for name, _ in combo))
    return cells

def load(path):
    if path.endswith('.jsonl'): return [json.loads(l)['output'] for l in open(path) if l.strip()]
    d = json.load(open(path))
    rows = d if isinstance(d, list) else [r for v in d.values() for r in v]
    return [r['output'] if isinstance(r, dict) else r[1] for r in rows]

if __name__ == '__main__':
    outs = load(sys.argv[1]); prefix = sys.argv[2] if len(sys.argv) > 2 else None
    cnt = Counter(cell_of(o) for o in outs)
    cells = possible()
    bad = [c for c in cnt if c[1] not in cells.get(c[0], [])]
    assert not bad, f'가능 조합 목록에 없는 실제 칸: {bad[:5]}'
    rows = []
    for key, combos in cells.items():
        names = ['type', 'value'] if key == ('maum_2', None) else [n for n, _, _ in SPEC[key]]
        for c in combos:
            rows.append({'token': key[0], 'command': key[1] or '', 'cell': dict(zip(names, c)), 'count': cnt.get((key, c), 0)})
    print('문장', len(outs), '가능한 칸', len(rows), '문장 있는 칸', sum(1 for r in rows if r['count']))
    if prefix: json.dump(rows, open(prefix + '.json', 'w'), ensure_ascii=False, indent=0)
