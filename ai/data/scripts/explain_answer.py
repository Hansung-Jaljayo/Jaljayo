# 정답 글자를 한국어 풀이로 바꾸기
#
# 사람이 표본을 검토할 때 "<maum_1>(command=set, date=tomorrow, ...)" 대신
# "알람 새로 맞추기 · 날짜 내일 · 시각 7시"처럼 읽을 수 있게 합니다. 말하지 않은 칸(none)은 적지 않습니다.
#
# 사용: from explain_answer import explain; explain('<maum_4>(command=tell_time)<maum_end>')
# 직접 실행하면 예시 몇 개를 풀어 보여 줍니다.
import re

PURPOSE = {'read': '독서', 'tv': '티비', 'rest': '휴식', 'sleep': '잠', 'flat': '평평하게'}
PART = {'head': '머리', 'leg': '다리', 'both': '머리와 다리'}
DAY = {'mon': '월', 'tue': '화', 'wed': '수', 'thu': '목', 'fri': '금', 'sat': '토', 'sun': '일'}
TYPE = {'basic': '기본 알람(버튼으로 끔)', 'leave_bed': '침대에서 나와야 꺼지는 알람', 'question': '덧셈 문제 알람'}
LEVEL = {'one': '한 자리 덧셈', 'two': '두 자리 덧셈', 'up': '더 어렵게', 'down': '더 쉽게'}
SCOPE = {'once': '이번만', 'always': '매주(앞으로 계속)'}  # 대답(maum_2)의 scope
AMPM = {'am': '오전', 'pm': '오후'}

def fields(out):
    m = re.match(r'<(\w+)>\((.*)\)<maum_end>$', out)
    tok, body = m.groups()
    return tok, dict(p.split('=', 1) for p in body.split(', ')) if body else {}

def date(v):
    if v == 'today': return '오늘'
    if v == 'tomorrow': return '내일'
    if v == '+2': return '모레'
    if v.startswith('+'): return f'{v[1:]}일 뒤'
    if v in DAY: return f'다가오는 {DAY[v]}요일'
    if v.startswith('next_'): return f'다음 주 {DAY[v[5:]]}요일'
    if v.startswith('D'): return f'{v[1:]}일'
    if re.match(r'\d\d-\d\d$', v): return f'{int(v[:2])}월 {int(v[3:])}일'
    return v

def clock(v):
    h, m = v.split(':'); h, m = int(h), int(m)
    return f'{h}시' + (f' {m}분' if m else '')

def length(v):
    h, m = v.split(':'); h, m = int(h), int(m)
    return ' '.join(x for x in [f'{h}시간' if h else '', f'{m}분' if m else ''] if x) or '0분'

def days(v):
    return {'daily': '매일', 'weekdays': '평일', 'weekend': '주말'}.get(v) or '·'.join(DAY[d] for d in v.split('+')) + '요일'

def target(f):
    """기존 알람을 고르는 칸(target, target_ampm, target_days)을 한 구로"""
    bits = []
    if f.get('target_days', 'none') != 'none': bits.append(days(f['target_days']))
    if f.get('target_ampm', 'none') != 'none': bits.append(AMPM[f['target_ampm']])
    t = f.get('target', 'none')
    if t not in ('none', 'all'): bits.append(clock(t))
    s = ' '.join(bits)
    if t == 'all': return f'대상 {s + " " if s else ""}알람 전부'
    if s: return f'대상 {s} 알람'
    return '대상 안 말함(하나면 처리, 여럿이면 어떤 알람인지 질문 · 추가 질문 한 번 뒤에도 미확정이면 미변경 종료)'

def when(f, kind):
    """날짜·오전오후·시각·시간 종류를 한 구로. kind는 set/reserve/change_reserve/change_time"""
    bits = []
    if f.get('date', 'none') != 'none': bits.append('날짜 ' + date(f['date']))
    if f.get('ampm', 'none') != 'none': bits.append(AMPM[f['ampm']])
    t, tt = f.get('time', 'none'), f.get('time_type', 'none')
    if tt == 'absolute': bits.append(('새 시각 ' if kind.startswith('change') else '시각 ') + clock(t))
    elif tt == 'relative': bits.append(f'지금부터 {length(t)} 뒤')
    elif tt in ('earlier', 'later'):
        word = '앞당기기' if tt == 'earlier' else '늦추기'
        bits.append(f'{length(t)} {word}' if t != 'none' else f'{word}(얼마나인지 안 말함)')
    elif not kind.startswith('change') and not bits: bits.append('시각 안 말함')
    return bits

def scope(f):
    # 2026-10-17 결정: 날짜를 말했거나 "이번만"이면 once(그 회차 하나만), 그 밖은 none(반복 설정 전체를 묻지 않고 바꿈)
    if f['scope'] == 'once': return '그날 것만' if f.get('date', 'none') != 'none' else '다음 한 번만'
    if f['scope'] == 'always': return '앞으로 계속(옛 규칙 값, 10/17부터 쓰지 않음)'
    return '반복 설정 전체'

# 풀이에는 사용자가 말한 정보만 표시합니다. 완료 안내의 날짜/반복/오전오후/시각은
# 보드가 선택한 실제 알람에서 얻습니다. 이 함수는 보드 상태를 몰라 완료 발화를 만들지 않습니다.
ALARM_RESPONSE_RULE = "대상 날짜 또는 반복 + 실제 오전오후·시각 + 처리 결과. 전체 대상은 조건과 전체로 안내. 말로 신규 설정 시 완전 포함은 생성 안 함, 일부 겹침은 별도 생성, 앱은 겹쳐도 저장. 다른 알람 덮어쓰기 없음."

def explain(out):
    tok, f = fields(out)
    c = f.get('command')
    if tok == 'General_Conversation': return '일반 대화(침대는 아무것도 안 함)'
    if tok == 'maum_3': return {'out_of_scope': '할 수 없는 일', 'app_only': '스마트폰 잘자요 앱에서만 되는 일',  'unclear': "요청 뜻을 판단하기 어려움 · 첫 안내: 무엇을 할까요? '머리 올려'나 '알람 꺼'처럼 말씀해 주세요. · 두 번째도 불분명하면: 어떤 요청인지 모르겠어요. 설정은 바꾸지 않았어요. · 요청 종료(횟수는 보드가 관리)"}[f['reason']]
    if tok == 'maum_4': return {'tell_time': '지금 시각 알려 주기', 'repeat_last': '방금 한 말 다시 하기', 'tell_alarms': '내일 알람 알려 주기'}[c]
    if tok == 'maum_2':
        t, v = f['type'], f['value']
        simple = {'yes': '예', 'no': '아니오', 'good': '좋음(지금 자세가 마음에 듦)', 'bad': '싫음(지금 자세가 불편함)', 'cancel': '하던 것 취소', 'unclear': '숫자를 여러 개 말해 불분명'}
        if t in simple: return '대답 · ' + simple[t]
        if t == 'ampm': return '대답 · ' + AMPM[v]
        if t == 'time':
            ap = v.split('_')[0] if '_' in v else None
            return '대답 · 시각 ' + (AMPM[ap] + ' ' if ap else '') + clock(v.split('_')[-1])
        if t == 'date': return '대답 · 날짜 ' + date(v)
        if t == 'part': return '대답 · 부위 ' + PART[v]
        if t == 'scope': return '대답 · ' + SCOPE[v]
        if t == 'number': return f'대답 · 숫자 {v}'
    # 예약은 목적이 없으면 앱이 묻고, 예약 바꾸기·취소는 목적이 없으면 걸려 있는 예약을 가리킨다
    P = lambda none_text='목적 안 말함': (f'목적 {PURPOSE[f["purpose"]]}' if f.get('purpose', 'none') != 'none' else none_text)
    if tok == 'maum_0':
        if c == 'call': return '자세 부르기 · ' + (f'{PURPOSE[f["purpose"]]} 자세' if f['purpose'] != 'none' else '목적 안 말함(앱이 어떤 자세로 바꿀지 물어봄)')
        if c == 'halt': return '이동 중이면 정지 · 정지 중 예약이 있으면 취소 확인 · 임의 예약 삭제 없음'
        if c == 'undo': return '직전 조절 전으로 되돌리기'
        if c == 'set_default': return '지금 자세를 기본으로 저장 · ' + (f'{PURPOSE[f["purpose"]]} 자세' if f['purpose'] != 'none' else '목적 안 말함(현재 목적에 저장할지 확인, 현재 목적이 없으면 어느 자세인지 질문)') + (' · 저장 전 확인' if f.get('confirm') == 'yes' else '')
        if c == 'adjust':
            a, at, d = f['amount'], f['amount_type'], f['direction']
            if f['part'] == 'none' and d == 'up' and a == 'max':
                return '자세 조절 · 어느 부위를 끝까지 올릴지 먼저 질문 · 부위 확인 전 움직이지 않음'
            if a == 'small': return '자세 조절 · ' + PART.get(f['part'], '유효한 직전 부위 또는 질문') + ' · ' + {'up':'5도 올림','down':'5도 내림','same':'직전 방향 5도','none':'방향 질문'}[d]
            if d == 'same':
                # 설계서 1절: 직전 조절의 부위와 방향이 분명할 때만 이어 적용, 아니면 다시 명령을 받음
                part = PART.get(f['part'], '')
                more = '끝까지' if a == 'max' else (f'{a}도만큼 더' if at == 'delta' else '10도 더')
                return ' · '.join(x for x in ['자세 조절', part, f'직전 조절과 같은 방향으로 {more}(직전 조절이 분명하지 않으면 다시 물어봄)'] if x)
            part = PART.get(f['part'], '부위 안 말함(움직이는 동안·종료 후 10초 내 직전 부위, 없으면 질문)')
            dw = {'up': '올리기', 'down': '내리기', 'none': ''}[d]
            if a == 'max': return ' · '.join(x for x in ['자세 조절', part, (dw + ' ' if dw else '') + '끝까지'] if x)
            if at == 'target':
                # 숫자 목표는 말한 방향과 상관없이 그 각도로 간다
                return ' · '.join(['자세 조절', part, f'목표 {a}도' + ('(말한 방향보다 목표 각도가 먼저)' if dw else '')])
            amt = f'{a}도만큼' if at == 'delta' else {'up':'기본 10도 추가','down':'끝까지 내림','none':'방향 질문'}.get(d,'양 안 말함')
            return ' · '.join(x for x in ['자세 조절', part, dw, amt] if x)
        if c == 'reserve': return ' · '.join(['자세 예약', P('목적 안 말함(앱이 어떤 자세로 예약할지 물어봄)')] + when(f, 'reserve'))
        if c == 'change_reserve':
            b = when(f, 'change_reserve')
            return ' · '.join(['자세 예약 시간 바꾸기', P('걸려 있는 예약')] + (b or ['얼마나 바꿀지 안 말함']))
        if c == 'cancel_reserve':
            return ' · '.join(['자세 예약 취소', P('걸려 있는 예약')] + (['돌려 말해서 앱이 먼저 확인함'] if f['confirm'] == 'yes' else []))
    if tok == 'maum_1':
        if c == 'set':
            b = ['알람 새로 맞추기'] + when(f, 'set')
            if f['type'] != 'none': b.append(TYPE[f['type']])
            if f['repeat'] == 'weekly': b.append('매주 반복')
            if f['repeat'] == 'once': b.append('한 번만')
            if f['days'] != 'none': b.append('요일 ' + days(f['days']) + ('' if f['repeat'] == 'weekly' else '(요일만 말하면 매주)' ))
            if f['confirm'] == 'yes': b.append('새 알람 제안: 동의 전 기존 알람 변경 없음. 더 자기·다시 깨우기·맨말 기간 제안은 질문 알람 답변 중에만 현재 회차 미루기(최대 30분)')
            return ' · '.join(b)
        if c == 'change_time':
            b = ['알람 시각 바꾸기', target(f)] + when(f, 'change_time')
            if f['time_type'] == 'none' and f['time'] == 'none': b.append('새 시각 안 말함')
            b.append(scope(f))
            if f['time_type']=='later': b.append('시작 전: 예정 시각 변경 / 질문 알람 답변 중: 지금부터 이번 회차만 최대 30분, 초과 시 다시 질문')
            return ' · '.join(b)
        if c == 'change_type':
            b = ['알람 종류 바꾸기', target(f)]
            if f['date'] != 'none': b.append('날짜 ' + date(f['date']))
            b.append(TYPE[f['type']] + '(으)로' if f['type'] != 'none' else '새 종류 안 말함')
            b.append(scope(f))
            return ' · '.join(b)
        if c == 'change_level': return ' · '.join(['알람 문제 난이도 바꾸기', target(f), LEVEL.get(f['level'], '어떻게 바꿀지 안 말함')])
        if c == 'skip': return ' · '.join(['알람 한 번 건너뛰기', target(f)] + (['건너뛸 날 ' + date(f['date'])] if f['date'] != 'none' else ['다음 한 번']) + (['먼저 제안하고 동의한 뒤 실행'] if f.get('confirm') == 'yes' else []))
        if c == 'disable':
            b = ['알람 잠시 끄기', target(f)]
            if f.get('start','none') != 'none': b.append(date(f['start']) + '부터')
            if f['until'] != 'none': b.append(date(f['until']) + '까지')
            elif f['period'] != 'none': b.append(f'{f["period"]}일 동안')
            else: b.append('기간 안 말함')
            return ' · '.join(b)
        if c == 'enable': return '알람 켜기 · ' + target(f) + (' · ' + date(f['date']) + ' 회차만' if f.get('date','none') != 'none' else '') + (' · 없으면 생성' if f.get('create') == 'yes' else ' · 없으면 안내')
        if c == 'delete': return '알람 삭제 · ' + target(f)
        if c == 'off': return '알람 자체 끄기(삭제 아님) · ' + target(f) + (' · 대상 날짜 ' + date(f['date']) if f.get('date','none') != 'none' else '')
    return out

if __name__ == '__main__':
    for o in ['<maum_1>(command=set, date=tomorrow, ampm=am, time=07:00, time_type=absolute, type=none, repeat=none, days=none, confirm=no)<maum_end>',
              '<maum_0>(command=adjust, part=leg, direction=down, amount=20, amount_type=target)<maum_end>',
              '<maum_1>(command=change_time, target=all, target_ampm=am, target_days=weekdays, date=none, ampm=none, time=00:30, time_type=later, scope=once)<maum_end>',
              '<maum_1>(command=change_time, target=07:00, target_ampm=none, target_days=none, date=tomorrow, ampm=none, time=06:00, time_type=absolute, scope=once)<maum_end>',
              '<maum_2>(type=time, value=pm_06:30)<maum_end>']:
        print(explain(o))
