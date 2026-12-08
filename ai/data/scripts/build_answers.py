# 정답 목록 만들기
#
# 규격(ai/spec/spec.py)이 허용하는 정답을 빠짐없이 늘어놓습니다. 학습 문장은 이 정답마다 따로 만듭니다.
# 시각·날짜·각도처럼 값이 끝없이 많은 칸은 값 하나하나가 아니라 "값 종류"로 셉니다.
#   예: time=07:00과 time=11:30은 같은 종류(HH:MM)라 정답 모양 하나로 셉니다.
# 정답 모양마다 실제 값을 넣은 예시 정답을 몇 개 함께 만들고, check.py의 parse로 규격 검사를 통과한 것만 남깁니다.
#
# 실행: python3 ai/data/scripts/build_answers.py
# 결과: ai/data/answers/answers.json(정답 모양과 예시 정답), ai/data/answers/answers.md(사람이 보는 표)
import itertools, json, os, random, re, sys
from collections import Counter
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'spec'))
from spec import SPEC, render, PURPOSE, RESERVE_TARGET
from check import parse

OUT_DIR = os.path.join(ROOT, 'data', 'answers')
EXAMPLES = 3          # 정답 모양마다 만드는 예시 정답 수
random.seed(20261015)

# 값 종류. 오른쪽은 실제 값을 뽑는 방법
DATE_KINDS = ['none', 'today', 'tomorrow', '+N', 'weekday', 'next_weekday']
DAYS_KINDS = ['none', 'daily', 'weekdays', 'weekend', 'one_day', 'some_days']
WEEK = ['mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun']

# 끝 값(경계). 정답 모양마다 첫 번째 예시는 이 목록을 차례로 돌며 쓰고, 나머지는 흔한 값에서 뽑는다
# 2026-10-15 검사: 예시 값 범위가 규격보다 좁았다(24:00, 80~90도, 999 같은 값이 한 번도 안 나옴)
EDGE = {
    'clock': ['00:00', '12:00', '23:59', '24:00', '12:30', '00:30'],      # 오전·오후 없이 들은 시각
    'clock_ampm': ['12:00', '01:00', '11:59', '12:30'],                    # 오전·오후와 함께 들은 시각(1~12시)
    'length': ['00:01', '00:59', '01:00', '24:00', '00:05', '12:00'],     # 걸리는 시간
    'N_angle': ['1', '40', '60', '80', '90'],                              # 0도는 따로 모양(amount=0)이 있어 뺀다. 80·90은 침대 범위(머리 60, 다리 40)를 넘는 말. 앱이 줄인다
    'N_minutes': ['1', '59', '60', '30'],
    'N_period': ['1', '59', '60', '7'],
    'N_number': ['0', '18', '19', '99', '100', '198', '199', '999'],
    'some_days': ['mon+wed', 'mon+tue+wed+thu', 'mon+tue+wed+thu+fri+sat', 'mon+tue+wed+thu+fri+sat+sun', 'sat+sun', 'tue+thu+sat'],
}
EDGE_TURN = [0]   # 첫 예시를 만들 때만 다음 끝 값으로 넘어간다

def pick(kind, ampm='none', length=False, edge=False):
    """값 종류 하나를 실제 값으로 바꾼다. length=True면 걸리는 시간(00:30 같은). edge=True면 끝 값 목록에서 고른다."""
    if edge:
        key = 'length' if (kind == 'HH:MM' and length) else ('clock_ampm' if ampm != 'none' else 'clock') if kind == 'HH:MM' else kind
        if key in EDGE:
            pool = EDGE[key]; v = pool[EDGE_TURN[0] % len(pool)]
            return v
    if kind in ('none', 'all', 'max', 'small', '0', 'today', 'tomorrow', 'daily', 'weekdays', 'weekend'): return kind
    if kind == '+N': return '+2'
    if kind == 'weekday': return random.choice(WEEK)
    if kind == 'next_weekday': return 'next_' + random.choice(WEEK)
    if kind == 'MM-DD':
        m = random.randint(1, 12); return f'{m:02d}-{random.randint(1, [31, 29, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][m - 1]):02d}'
    if kind == 'D': return 'D' + str(random.randint(1, 31))
    if kind == 'one_day': return random.choice(WEEK)
    if kind == 'some_days': return '+'.join(sorted(random.sample(WEEK, random.choice([2, 2, 3, 4, 5])), key=WEEK.index))
    if kind == 'HH:MM':
        mm = random.choice(['00', '00', '00', '30', '30', '10', '15', '20', '40', '45', '50'])
        if length:
            h = random.choice([0, 0, 0, 0, 1, 1, 2, 3, 5, 8, 12])
            if h == 0 and mm == '00': mm = '30'
            return f'{h:02d}:{mm}'
        h = random.randint(1, 12) if ampm != 'none' else random.choice(list(range(1, 13)) * 3 + list(range(13, 24)) + [0])
        return f'{h:02d}:{mm}'
    if kind == 'N_angle': return str(random.choice([3, 5, 5, 10, 10, 15, 20, 20, 25, 30, 30, 35, 40, 45, 50, 60, 70, 80, 90]))
    if kind == 'N_minutes': return str(random.choice([1, 2, 3, 5, 5, 10, 10, 15, 20, 30, 40, 45, 60]))
    if kind == 'N_period': return str(random.choice([1, 2, 3, 5, 7, 10, 14, 20, 30, 60]))
    if kind == 'N_number': return str(random.choice([random.randint(0, 18), random.randint(10, 198), random.randint(0, 999)]))
    raise ValueError(kind)

def time_ok(time, tt, ampm, date, cmd):
    """시각·time_type·오전오후·날짜가 함께 말이 되는지(check.py 규칙 + 뜻 규칙)."""
    if time == 'none' and tt in ('absolute', 'relative'): return False
    if time != 'none' and tt == 'none': return False
    if tt in ('relative', 'earlier', 'later') and ampm != 'none': return False
    # 시각 없이 날짜·오전오후만 말해도 말한 값은 남긴다("내일 아침에 깨워" -> date=tomorrow, ampm=am, time=none). 빠진 시각은 앱이 묻는다(설계서 562줄)
    if tt == 'relative' and date != 'none': return False   # "지금부터 삼십 분 뒤"에 날짜를 함께 말하는 경우는 두지 않음
    if cmd == 'change_reserve' and tt != 'absolute' and date != 'none': return False
    return True

def target_combos():
    """대상 알람을 고르는 세 칸(target, target_ampm, target_days)의 조합."""
    out = []
    for t in ['HH:MM', 'all', 'none']:
        for a in ['am', 'pm', 'none']:
            # all은 "조건에 맞는 알람 전부"라 오전·오후·요일과 함께 쓴다("아침 알람 전부 지워", 2026-10-15 결정)
            for d in DAYS_KINDS:
                out.append({'target': t, 'target_ampm': a, 'target_days': d})
    return out

def patterns():
    """(토큰, command, {칸: 값 종류}, 이유 메모) 를 모두 만든다."""
    P = []
    add = lambda tok, cmd, f: P.append((tok, cmd, f))
    # 자세
    for p in PURPOSE + ['none']: add('maum_0', 'call', {'purpose': p})   # none: "기본으로 가자"처럼 목적 없이 부름(앱이 물음)
    for part, dr, am, at in itertools.product(['head', 'leg', 'both', 'none'], ['up', 'down', 'same', 'none'],
                                               ['N_angle', 'max', '0', 'none'], ['delta', 'target', 'none']):
        if (am == 'none') != (at == 'none'): continue
        if am in ('0', 'max') and at != 'target': continue
        add('maum_0', 'adjust', {'part': part, 'direction': dr, 'amount': am, 'amount_type': at})
    add('maum_0', 'undo', {})
    for p in PURPOSE + ['none']: add('maum_0', 'set_default', {'purpose': p})
    for p, dt, ap, tm, tt in itertools.product(RESERVE_TARGET, DATE_KINDS, ['am', 'pm', 'none'], ['HH:MM', 'none'], ['absolute', 'relative', 'none']):
        if time_ok(tm, tt, ap, dt, 'reserve'): add('maum_0', 'reserve', {'purpose': p, 'date': dt, 'ampm': ap, 'time': tm, 'time_type': tt})
    for p, dt, ap, tm, tt in itertools.product(RESERVE_TARGET, DATE_KINDS, ['am', 'pm', 'none'], ['HH:MM', 'none'], ['absolute', 'earlier', 'later', 'none']):
        if time_ok(tm, tt, ap, dt, 'change_reserve'): add('maum_0', 'change_reserve', {'purpose': p, 'date': dt, 'ampm': ap, 'time': tm, 'time_type': tt})
    for p in RESERVE_TARGET: add('maum_0', 'cancel_reserve', {'purpose': p, 'confirm': 'no'})
    # 확인하고 취소하는 간접 표현은 설계서에 정한 잠 예약 표현뿐이다("야 안 잘래", "내가 알아서 잘게", 설계서 121줄)
    add('maum_0', 'cancel_reserve', {'purpose': 'sleep', 'confirm': 'yes'})
    # 알람 설정
    for dt, ap, tm, tt, ty, rp, dy, cf in itertools.product(DATE_KINDS, ['am', 'pm', 'none'], ['HH:MM', 'none'], ['absolute', 'relative', 'none'],
                                                           ['basic', 'leave_bed', 'question', 'none'], ['once', 'weekly', 'none'], DAYS_KINDS, ['no', 'yes']):
        if not time_ok(tm, tt, ap, dt, 'set'): continue
        # 요일만 말하고 반복을 말하지 않으면 repeat=none(앱이 "매주 울릴까요, 이번만 울릴까요?" 물음, 설계서 157줄)
        # "매주"만 말하고 요일이 없으면 repeat=weekly, days=none(앱이 요일을 물음). 이번 한 번은 요일이 아니라 날짜로 말한다
        if rp == 'once' and dy != 'none': continue
        # 매일·평일·주말은 그 자체로 되풀이되는 말이라 반복(weekly)으로 쓴다. 이름을 댄 요일만 반복 여부를 묻는다(2026-10-15)
        if dy in ('daily', 'weekdays', 'weekend') and rp != 'weekly': continue
        # "내일"처럼 하루가 분명한 날짜를 말하면 그날 한 번만 울린다(설계서 157줄). 날짜가 있으면 요일은 두지 않는다
        if dt != 'none' and dy != 'none': continue
        if rp == 'weekly' and dt != 'none': continue
        if tt == 'relative' and (rp == 'weekly' or dy != 'none'): continue   # "삼십 분 뒤에 한 번만"은 있음, 매주·요일은 없음
        # 확인하고 맞추는 간접 표현("삼십분 뒤에 노래해라", 설계서 158줄)은 알람이라 말하지 않은 말이라 종류·반복·요일을 함께 말하지 않는다. 날짜는 붙을 수 있다
        if cf == 'yes' and (ty, rp, dy) != ('none', 'none', 'none'): continue
        add('maum_1', 'set', {'date': dt, 'ampm': ap, 'time': tm, 'time_type': tt, 'type': ty, 'repeat': rp, 'days': dy, 'confirm': cf})
    # 기존 알람 다루기
    for tg in target_combos():
        for dt, ap, tm, tt, sc in itertools.product(DATE_KINDS, ['am', 'pm', 'none'], ['HH:MM', 'none'], ['absolute', 'earlier', 'later', 'none'], ['once', 'none']):
            if not time_ok(tm, tt, ap, 'none', 'change_time'): continue
            # 바꿀 시각도 방향도 없어도("이번만 알람 시간 바꿔줘") 말한 날짜·범위는 남긴다. 새 시각은 앱이 묻는다
            if dt != 'none' and sc != 'once': continue           # 날짜를 말하면 그 회차 하나만(once). 2026-10-17
            add('maum_1', 'change_time', {**tg, 'date': dt, 'ampm': ap, 'time': tm, 'time_type': tt, 'scope': sc})
        for dt, ty, sc in itertools.product(DATE_KINDS, ['basic', 'leave_bed', 'question', 'none'], ['once', 'none']):
            if dt != 'none' and sc != 'once': continue
            add('maum_1', 'change_type', {**tg, 'date': dt, 'type': ty, 'scope': sc})
        for lv in ['one', 'two', 'up', 'down', 'none']: add('maum_1', 'change_level', {**tg, 'level': lv})
        for dt in DATE_KINDS: add('maum_1', 'skip', {**tg, 'date': dt})
        for un, pe in itertools.product(DATE_KINDS, ['N_period', 'none']):
            if un != 'none' and pe != 'none': continue
            add('maum_1', 'disable', {**tg, 'until': un, 'period': pe})
        for cmd in ('enable', 'delete', 'off'): add('maum_1', cmd, dict(tg))
    # 대답
    for ty in ['yes', 'no', 'good', 'bad', 'cancel', 'unclear']: add('maum_2', None, {'type': ty, 'value': 'none'})
    for v in ['am', 'pm']: add('maum_2', None, {'type': 'ampm', 'value': v})
    for v in ['head', 'leg']: add('maum_2', None, {'type': 'part', 'value': v})
    for v in ['once', 'always']: add('maum_2', None, {'type': 'scope', 'value': v})
    for v in [k for k in DATE_KINDS if k != 'none']: add('maum_2', None, {'type': 'date', 'value': v})
    for v in ['HH:MM', 'am_HH:MM', 'pm_HH:MM']: add('maum_2', None, {'type': 'time', 'value': v})
    add('maum_2', None, {'type': 'number', 'value': 'N_number'})
    # 기타
    for r in ['out_of_scope', 'app_only', 'unclear']: add('maum_3', None, {'reason': r})
    for cmd in ('tell_time', 'repeat_last', 'tell_alarms'): add('maum_4', cmd, {})
    add('General_Conversation', None, {})
    return P

def concrete(tok, cmd, kinds, edge=False):
    """값 종류를 실제 값으로 바꿔 정답 글자를 만든다."""
    names = [n for n, _, _ in SPEC[(tok, cmd)]]
    vals = {}
    for n in names:
        k = kinds[n]
        if n in ('time',):
            vals[n] = pick(k, kinds.get('ampm', 'none'), length=kinds.get('time_type') in ('relative', 'earlier', 'later'), edge=edge)
        elif n == 'target': vals[n] = pick(k, kinds.get('target_ampm', 'none'), edge=edge)
        elif n == 'value' and k in ('HH:MM', 'am_HH:MM', 'pm_HH:MM'):
            vals[n] = (k[:3] if k != 'HH:MM' else '') + pick('HH:MM', 'am' if k != 'HH:MM' else 'none', edge=edge)
        elif n == 'value' and k in DATE_KINDS: vals[n] = pick(k)
        else: vals[n] = pick(k, edge=edge) if (k.startswith('N_') or k in DATE_KINDS or k in DAYS_KINDS or k == 'HH:MM') else k
    fields = ([('command', cmd)] if cmd else []) + [(n, vals[n]) for n in names]
    return render(tok, fields)

_legacy_patterns = patterns

def patterns():
    rows=[]
    for tok,cmd,kinds in _legacy_patterns():
        variants=[dict(kinds)]
        additions = {'disable': [('start',['none','today','tomorrow'])], 'enable': [('date',DATE_KINDS),('create',['yes','no'])], 'off':[('date',DATE_KINDS)]}.get(cmd,[]) if tok=='maum_1' else []
        if cmd in ('set_default','skip'): additions += [('confirm',['no','yes'])]
        for field,values in additions:
            variants=[dict(v, **{field:x}) for v in variants for x in values]
        rows.extend((tok,cmd,v) for v in variants)
    rows.append(('maum_0','halt',{}))
    for part,dr in itertools.product(['head','leg','both','none'],['up','down','same','none']):
        rows.append(('maum_0','adjust',dict(part=part,direction=dr,amount='small',amount_type='delta')))
    return rows

def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    rows = []
    for i, (tok, cmd, kinds) in enumerate(patterns()):
        shape = render(tok, ([('command', cmd)] if cmd else []) + [(n, kinds[n]) for n, _, _ in SPEC[(tok, cmd)]])
        ex = []
        # 숫자 대답·미루기 분처럼 모양이 하나뿐인 값은 그 모양의 예시로 끝 값을 모두 보인다
        few = [k for k in kinds.values() if k in ('N_number', 'N_minutes')]
        n_edge = len(EDGE[few[0]]) if few else 1
        for t in range(n_edge):
            out = concrete(tok, cmd, kinds, edge=True); EDGE_TURN[0] += 1
            if parse(out) is None and out not in ex: ex.append(out)
        for t in range(EXAMPLES * 4):
            if len(ex) >= max(EXAMPLES, n_edge + 2): break
            out = concrete(tok, cmd, kinds)
            if parse(out) is None and out not in ex: ex.append(out)
        if not ex: raise SystemExit(f'예시 정답이 규격 검사를 통과하지 못함: {shape}')
        rows.append({'id': f'A{i + 1:04d}', 'token': tok, 'command': cmd, 'kinds': kinds, 'shape': shape, 'examples': ex})
    # 지금 데이터(v0.2)에 이미 있는 정답 모양인지 표시
    used = Counter()
    for split in ('train', 'dev', 'final'):
        for _, out, _ in json.load(open(os.path.join(ROOT, 'data', 'datasets', 'v0.2', f'{split}.json'))):
            used[shape_of(out)] += 1
    for r in rows: r['now_in_v0.2'] = used.get(r['shape'], 0)
    json.dump(rows, open(os.path.join(OUT_DIR, 'answers.json'), 'w'), ensure_ascii=False, indent=1)
    write_md(rows)
    per = Counter((r['token'], r['command']) for r in rows)
    print('정답 모양', len(rows), '개 / 지금 데이터에 있는 모양', sum(1 for r in rows if r['now_in_v0.2']), '개')
    for k, v in per.items(): print(' ', k, v)

def shape_of(out):
    """실제 정답 글자를 값 종류 모양으로 바꾼다(지금 데이터와 대조용)."""
    m = re.match(r'<(\w+)>\((.*)\)<maum_end>$', out); tok, body = m.groups()
    kv = [p.split('=', 1) for p in body.split(', ')] if body else []
    res = []
    for k, v in kv:
        if k == 'value' and dict(kv).get('type') == 'number': res.append((k, 'N_number')); continue
        if k == 'command' or v in ('none', 'all', 'max', 'small', '0', 'today', 'tomorrow', 'daily', 'weekdays', 'weekend'): res.append((k, v)); continue
        if k in ('time', 'target'): res.append((k, 'HH:MM')); continue
        if k == 'amount': res.append((k, 'N_angle')); continue
        if k == 'minutes': res.append((k, 'N_minutes')); continue
        if k == 'period': res.append((k, 'N_period')); continue
        if k in ('date', 'until') or (k == 'value' and dict(kv).get('type') == 'date'):
            res.append((k, '+N' if v.startswith('+') else 'D' if re.fullmatch(r'D\d+', v) else 'MM-DD' if re.fullmatch(r'\d\d-\d\d', v)
                        else 'next_weekday' if v.startswith('next_') else 'weekday' if v in WEEK else v)); continue
        if k in ('days', 'target_days'): res.append((k, 'some_days' if '+' in v else 'one_day')); continue
        if k == 'value' and dict(kv).get('type') == 'time': res.append((k, v[:3] + 'HH:MM' if v[:3] in ('am_', 'pm_') else 'HH:MM')); continue
        if k == 'value' and dict(kv).get('type') == 'number': res.append((k, 'N_number')); continue
        res.append((k, v))
    return render(tok, res)

def write_md(rows):
    per = Counter((r['token'], r['command']) for r in rows)
    have = Counter((r['token'], r['command']) for r in rows if r['now_in_v0.2'])
    L = ['# 정답 목록', '', '`ai/data/scripts/build_answers.py`가 만든 파일입니다. 고칠 때는 그 파일을 고치고 다시 실행해 주세요.', '',
         '시각·날짜·각도처럼 값이 끝없이 많은 칸은 값 종류로 셉니다. HH:MM은 시각, N_angle은 각도 숫자, +N은 N일 뒤, weekday는 요일, one_day·some_days는 요일 하나·여러 개입니다.', '',
         f'정답 모양 {len(rows)}개. 그중 지금 데이터(v0.2)에 이미 문장이 있는 모양 {sum(1 for r in rows if r["now_in_v0.2"])}개.', '',
         '| 이름표 | 명령 | 정답 모양 수 | 지금 데이터에 있는 모양 |', '|---|---|---:|---:|']
    for k, v in per.items(): L.append(f'| {k[0]} | {k[1] or "-"} | {v} | {have.get(k, 0)} |')
    L += ['', '## 전체 목록', '', '| 번호 | 정답 모양 | 예시 정답 | 지금 문장 수 |', '|---|---|---|---:|']
    for r in rows: L.append(f'| {r["id"]} | `{r["shape"]}` | `{r["examples"][0]}` | {r["now_in_v0.2"]} |')
    open(os.path.join(OUT_DIR, 'answers.md'), 'w').write('\n'.join(L) + '\n')

if __name__ == '__main__':
    main()
