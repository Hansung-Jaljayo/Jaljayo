# 규격 v0.9 검사 도구(v0.8 + skip 통합). 검사하는 것은 아래 항목뿐이며, 문장의 뜻이 정답과 맞는지는 사람이 검토한다
import json, re, sys
from collections import Counter, defaultdict
from .spec import SPEC, END, ANSWER_VALUES
DAYNAMES = {'mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun'}
PAT = re.compile(r'^<(maum_[0-4]|General_Conversation)>\((.*)\)' + re.escape(END) + r'$')
def norm(q):
    while True:
        q2 = re.sub(r'^(나|지금|그냥)\s+', '', q)
        if q2 == q: return q
        q = q2
def is_date(v):
    if v in ('today', 'tomorrow') or v in DAYNAMES: return True
    if v.startswith('next_') and v[5:] in DAYNAMES: return True
    return v == '+2'

def check_value(kind, v, kv):
    if isinstance(kind, list): return v in kind
    if kind == 'time': return v in ('none', '24:00') or (re.fullmatch(r'\d\d:\d\d', v) is not None and int(v[:2]) < 24 and int(v[3:]) < 60)
    if kind == 'order': return v in ('none','last') or re.fullmatch(r'index_[1-9][0-9]*',v) is not None
    if kind == 'skip_start': return v == 'ask' or check_value('alarm_date', v, kv)
    if kind in ('alarm_date','alarm_skip_date'):
        return v=='none' or is_date(v) or (re.fullmatch(r'days_[1-9][0-9]*',v) is not None and int(v[5:])>=3) or (kind=='alarm_skip_date' and v=='this_weekend')
    if kind == 'target_angle': return v == 'none' or (v.isdigit() and 0 <= int(v) <= 90)
    if kind == 'angle': return v in ('none', 'max', 'small', 'large') or (v.isdigit() and 0 <= int(v) <= 90)
    if kind == 'set_angle': return v.isdigit() and 0 <= int(v) <= 90
    if kind == 'set_angle_move': return v in ('none', 'max', 'small', 'large') or (v.isdigit() and 0 <= int(v) <= 90)
    if kind == 'set_angle_none': return v == 'none' or (v.isdigit() and 0 <= int(v) <= 90)
    if kind == 'target': return v in ('none', 'all') or check_value('time', v, kv)
    if kind == 'period': return v == 'none' or (v.isdigit() and 1 <= int(v) <= 60)
    if kind == 'skip_date': return v == 'this_weekend' or check_value('date',v,kv)
    if kind == 'date': return v == 'none' or is_date(v)
    if kind == 'days':
        # 요일 묶음은 겹치지 않게, 월요일부터 일요일 순서로 쓴다(mon+wed. wed+mon, mon+mon은 틀림)
        if v in ('none', 'daily', 'weekdays', 'weekend'): return True
        ds = v.split('+'); order = ['mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun']
        return set(ds) <= DAYNAMES and len(set(ds)) == len(ds) and ds == sorted(ds, key=order.index)
    if kind == 'answer':
        allowed = ANSWER_VALUES.get(kv.get('type'))
        if isinstance(allowed, list): return v in allowed
        if allowed == 'answer_duration_days' and v.startswith('days_'):
            return re.fullmatch(r'days_[1-9][0-9]*',v) is not None and 1 <= int(v[5:]) <= 60
        if allowed in ('answer_duration','answer_duration_days'): return v not in ('none','00:00') and check_value('time',v,kv)
        if allowed == 'answer_date': return v!='none' and check_value('alarm_date',v,kv)
        if allowed == 'answer_order': return v!='none' and check_value('order',v,kv)
        if allowed == 'answer_number': return v.isdigit() and 0 <= int(v) <= 999
        if allowed == 'answer_time':
            t = v.split('_', 1)[1] if v[:3] in ('am_', 'pm_') else v
            return check_value('time', t, kv) and t != 'none' and (t == v or 1 <= int(t[:2]) <= 12)
        return False
    return False
def parse(out):
    m = PAT.fullmatch(out)
    if not m: return '토큰·끝 토큰 형식 불일치'
    tok, body = m.groups()
    pairs = [] if body == '' else body.split(', ')
    kv = {}
    for p in pairs:
        if not re.fullmatch(r'\w+=[A-Za-z0-9_:+\-]+', p): return f'값 표기 오류: {p}'
        k, v = p.split('=', 1)
        if k in kv: return f'값 이름 중복: {k}'
        kv[k] = v
    cmd = kv.pop('command', None)
    key = (tok, cmd)
    if key not in SPEC: return f'정의되지 않은 토큰·명령: {key}'
    names = [n for n, _, _ in SPEC[key]]
    if list(kv) != names: return f'값 이름·순서 불일치: {list(kv)}'
    for n, _, kind in SPEC[key]:
        if not check_value(kind, kv[n], kv): return f'허용되지 않은 값: {n}={kv[n]}'
    if 'amount' in kv and (kv['amount'] == 'none') != (kv['amount_type'] == 'none'): return '양과 양 종류가 어긋남'
    for n, a in (('time', 'ampm'), ('target', 'target_ampm')):
        if kv.get(n, 'none') not in ('none', 'all') and kv.get(a, 'none') != 'none' and not (1 <= int(kv[n][:2]) <= 12):
            return f'오전·오후를 말했는데 시가 1에서 12 사이가 아님: {n}={kv[n]}'
    if kv.get('target_ampm') in ('dawn', 'morning') and kv.get('target', 'none') not in ('none', 'all'): return '새벽·아침(dawn·morning)은 시각 없이 고를 때만'
    # 칸 사이 조합 검사
    if cmd == 'set_volume':
        v, st = kv['volume'], kv['step']
        if v in ('max', 'min') and st != 'none': return '가장 크게·작게인데 칸 수가 있음'
        if v == 'set' and not st.isdigit(): return '단계로 맞추는데 단계 숫자가 없음'
        if v in ('up', 'down') and st == '10': return '열 칸 이상은 max·min으로 적음'
    if cmd == 'set_angles':
        # 2026-11-24 경계 12: 머리·다리 방향 칸 따로(head_type·leg_type)
        for part in ('head', 'leg'):
            v, t = kv[part], kv[part + '_type']
            if t == 'target' and v in ('small', 'large'): return f'{part}: 조금·많이는 올려·내려(up·down)에만'
            if t in ('up', 'down') and v in ('max', '0'): return f'{part}: 끝까지·0도는 목표 각도(target)로'
            if kv['purpose'] != 'none' and t != 'target': return '자세 이름 저장은 목표 각도(target)만'
        tgt_none = [p for p in ('head', 'leg') if kv[p] == 'none' and kv[p + '_type'] == 'target']
        if tgt_none and (kv['purpose'] == 'none' or len(tgt_none) == 2): return '자세 이름 없이 각도를 비움(또는 둘 다 비움)'
        if kv['head_type'] == kv['leg_type'] != 'target' and kv['head'] == kv['leg'] and not kv['head'].isdigit(): return '같은 방향·같은 양(숫자 없음)은 adjust part=both'
    tt = kv.get('time_type')
    if tt is not None:
        if kv.get('time', 'none') != 'none' and tt == 'none': return '시각이 있는데 time_type이 none'
        # 앞당기기·늦추기는 얼마나인지 말하지 않아도 방향을 남긴다(앱이 "얼마나 늦출까요?"처럼 물음)
        if kv.get('time', 'none') == 'none' and tt not in ('none', 'earlier', 'later', 'keep'): return '시각이 없는데 time_type이 absolute·relative'
        if tt in ('relative', 'earlier', 'later') and kv.get('ampm', 'none') != 'none': return '걸리는 시간인데 ampm이 있음'
    # 예약 변경에서 날짜는 새 시각(absolute)의 새 날짜로만 쓴다. 앞당기기·늦추기에서 기존 예약을 가리키는 날짜는 버린다
    if cmd == 'reserve' and tt in ('earlier', 'later') and kv.get('date', 'none') != 'none': return '예약 앞당기기·늦추기에는 날짜를 쓰지 않음(2026-11-23 예약 합침)'
    if kv.get('until', 'none') != 'none' and kv.get('period', 'none') != 'none': return 'until과 period를 함께 씀'
    # v0.9 skip(건너뛰기·기간 끄기 통합): 하루는 date 하나로만 쓴다(2026-11-03)
    if cmd == 'skip':
        if kv['date'] != 'none' and any(kv[k] != 'none' for k in ('start', 'until', 'period')): return '하루(date)와 기간(start·until·period)을 함께 씀'
        if kv['start'] != 'none' and (kv['period'] == '1' or kv['start'] == kv['until']): return '이름 붙은 하루는 date로 씀'
        if kv['until'] == 'today' and kv['start'] in ('none', 'today'): return '오늘 하루는 date=today로 씀'
        if kv['start'] == 'ask' and kv['until'] == 'none' and kv['period'] == 'none': return '시작일을 물을 때는 기간(until·period)이 있어야 함'
    # 알람 바꾸기의 범위는 말한 대로 once·always·none(말하지 않음). 날짜만 있으면 none으로 두고 보드가 묻는다(2026-11-04, 10/17 규칙을 바꿈)
    if kv.get('amount') == 'small' and kv.get('amount_type') != 'delta': return '조금은 delta'
    if kv.get('amount') == 'large' and kv.get('amount_type') != 'delta': return '많이(large)는 delta'
    if cmd in ('adjust', 'reserve_adjust') and kv.get('amount_type') == 'target' and kv.get('direction') != 'none' and not (kv.get('amount') == 'max' and kv.get('direction') == 'same'): return '각도 숫자(target)의 방향은 none, 계속 끝까지만 max·same(2026-11-10 R3·Q7)'
    if kv.get('amount') in ('0', 'max') and kv.get('amount_type') != 'target': return '0도와 max는 목표 각도(target)일 때만 쓸 수 있음'
    if tt in ('relative','earlier','later') and kv.get('time')=='00:00': return '0시간 뒤·이동은 허용하지 않음'
    if tt == 'relative' and kv.get('date','none') != 'none': return 'relative에는 날짜를 함께 쓰지 않음'
    if kv.get('direction') == 'context_up' and not (kv.get('part') in ('head','leg') and kv.get('amount') == 'small' and kv.get('amount_type') == 'delta'): return 'context_up은 명시 부위와 small delta에만 씀'
    if kv.get('direction') == 'context_up' and kv.get('confirm') != 'yes': return '추론한 방향(context_up)은 실행 동의가 필요함'
    if tt=='keep' and (cmd!='change_reserve' or kv['time']!='none' or kv['ampm']!='none' or kv['date']=='none'): return '기존 시각 유지에는 새 날짜만 지정'
    if kv.get('target_order','none')!='none' and kv.get('target')=='all': return '전체 대상과 단일 순번을 동시에 지정할 수 없음'
    if kv.get('context')=='required' and any(kv.get(k,'none')!='none' for k in ('target','target_ampm','target_days','target_type','target_order','date','scope')): return '맥락 전용 난이도 요청에 명시 알람 대상이 있음'
    if cmd == 'select_alarm':
        if kv['target'] == 'all': return '전체 선택은 selection=all 사용'
        if all(v == 'none' for v in kv.values()): return '대상 정보가 없는 select_alarm'
    if cmd == 'request':
        if kv['operation'] not in ('delay','advance') and kv['time'] != 'none': return '기간은 delay/advance만 허용'
        if kv['operation'] != 'skip' and kv['date'] != 'none': return '날짜는 skip만 허용'
    if cmd == 'delay_active' and kv['time'] == '00:00': return '0분 미루기는 허용하지 않음'
    return None
def run(path):
    data = json.load(open(path)); issues = defaultdict(list)
    for s, rows in data.items():
        for f, out, q in rows:
            if not q.strip(): issues['빈 문장'].append((s, q))
            if re.search(r'[.,?!~\'"]', q): issues['문장부호 포함'].append((s, q))
            if re.search(r'[A-Za-z0-9]', q): issues['한글 외 문자(영문·숫자)'].append((s, q))
            if re.search(r'(^|\s)(\S+)\s+\2(\s|$)', q): issues['같은 낱말 연속 반복'].append((s, q))
            err = parse(out)
            if err: issues['출력 규격 위반'].append((s, q, err))
        for q, n in Counter(q for _, _, q in rows).items():
            if n > 1: issues['같은 세트 안 중복 문장'].append((s, q, n))
        outs = defaultdict(set)
        for _, o, q in rows: outs[q].add(o)
        for q, o in outs.items():
            if len(o) > 1: issues['같은 문장에 다른 정답(충돌)'].append((s, q))
    tr = {q for _, _, q in data['train']}; trn = {norm(q) for q in tr}
    for s in ('val', 'test'):
        for _, _, q in data[s]:
            if q in tr: issues['학습과 완전히 같은 검증·평가 문장'].append((s, q))
            elif norm(q) in trn: issues['학습과 앞말만 다른 검증·평가 문장'].append((s, q))
    vn = {norm(q) for _, _, q in data['val']}
    for _, _, q in data['test']:
        if norm(q) in vn: issues['검증과 평가 사이 겹침(앞말 제거 기준)'].append(('test', q))
    per = defaultdict(Counter)
    for s, rows in data.items():
        for f, _, _ in rows: per[f][s] += 1
    res = {'문장 수': {k: len(v) for k, v in data.items()}, '기능별 문장 수': {f: dict(c) for f, c in per.items()},
           '문제 건수': {k: len(v) for k, v in issues.items()}, '문제 예시': {k: v[:5] for k, v in issues.items()}}
    json.dump(res, open(path.replace('.json', '_check.json'), 'w'), ensure_ascii=False, indent=1)
    return res
if __name__ == '__main__':
    r = run(sys.argv[1]); print(json.dumps({k: r[k] for k in ('문장 수', '문제 건수')}, ensure_ascii=False))
