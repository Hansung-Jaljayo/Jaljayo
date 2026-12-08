# 잘자요 학습 데이터 규격
#
# 모델이 사용자 말을 받아 어떤 모양으로 답해야 하는지 정한 파일입니다.
# 예: "내일 오전 일곱 시 깨워줘" -> <maum_1>(command=set, date=tomorrow, ampm=am, time=07:00, ...)<maum_end>
#
# 이 파일에 들어 있는 것
# - SPEC: 이름표(토큰)와 명령마다 쓰는 칸 이름, 칸에 들어갈 수 있는 값
# - FUNCS: 기능 목록과 예시 문장 (제출 문서의 기능 표에 씁니다)
# - render: 이름표와 칸 값을 받아 정답 글자를 만드는 함수
# - FUNC_DESC: 이름표마다 붙이는 함수 설명. 학습 문장 뒤에 붙여 모델이 이름표와 값의 뜻을 함께 배우게 합니다
#
# 출력 규칙
# - 명령마다 정해진 칸만 아래 SPEC의 순서대로 씁니다. 다른 명령의 칸은 쓰지 않습니다.
# - 사용자 말에 없는 값은 none이라고 씁니다. none은 따옴표 없는 글자이며, 숫자 칸에서도 같습니다.
# - 시각은 들은 숫자 그대로 HH:MM으로 쓰고, 오전·오후를 말했으면 따로 ampm 칸에 씁니다. 바꾸는 계산은 앱이 합니다.
#   예: 밤 열한 시 반 -> ampm=pm, time=11:30 / 열여덟 시 -> ampm=none, time=18:00
#   아침·새벽·오전은 am, 오후·저녁·밤은 pm입니다. 정오는 pm, 12:00입니다. 자정과 밤 열두 시는 ampm=none, 24:00입니다(2026-11-09 통일, 보드가 다음 자정으로 해석).
#   오전·오후를 말했으면 시는 1에서 12 사이입니다. 24시는 24:00만 받고 "그날이 끝나는 자정"으로 앱이 해석합니다(24:30은 없음).
# - 예약 취소와 알람 설정에는 confirm 칸이 있습니다. 분명한 명령은 no, 간접 표현으로 지원하기로 정한 말("삼십분 뒤에 노래해라")은 yes입니다.
# - 숫자는 학습 문장에서 모두 한글로 씁니다(삼십). STT가 숫자(30)로 적으면 앱이 모델에 넣기 전에 한글로 바꿉니다.
#   바꾸는 규칙은 docs/interfaces/stt-to-model-text.md에 있습니다(11시는 열한 시, 11분은 십일 분).
# - 같은 항목을 아니(아니다)로 고쳐 말하면 그 항목만 마지막 값으로 쓰고 다른 값은 그대로 둡니다.
#   예: 내일 오전 일곱 시 아니 여덟 시 -> date=tomorrow, ampm=am, time=08:00. "아니"만 말하면 type=no입니다.
# - 날짜는 오늘 today, 내일 tomorrow, 모레 +2, 요일 sat, 다음 주 요일 next_sat만 지원합니다.
#   숫자 날짜(17일, 10월 17일)는 out_of_scope입니다.
#   "내일만", "오 일 뒤만"처럼 날짜에 만을 붙인 대답도 날짜(type=date)로 씁니다. 그날만이라는 뜻은 앱이 앞 질문으로 압니다.
#   지금부터 얼마 뒤를 뜻하는 시간(relative, earlier, later)은 걸리는 시간을 HH:MM으로 씁니다. 예: 삼십 분 뒤 -> time=00:30
#   걸리는 시간은 24시간(24:00)까지만 받습니다. 하루가 넘는 일은 날짜로 말합니다.
#
# 이 파일을 읽는 곳: check.py(데이터 검사), ai/data/scripts/의 데이터 만드는 파일들
# 규칙의 근거는 docs/system-design.md에 있습니다. 값을 바꾸면 check.py의 검사 범위도 함께 확인해 주세요.
# 9/29 파일럿 때 처음 만들었고(v0.1), 그 뒤 설계서와 대조해 고쳤습니다.
END = '<maum_end>'
# 목적 자세는 네 가지(설계서 1절). 목적 없이 저장하는 따로의 기본 자세(base)는 두지 않는다. 쉬는 자세는 rest가 맡는다(2026-10-15 결정)
PURPOSE = ['read', 'tv', 'rest', 'sleep']
PURPOSE_DESC = 'read, tv, rest, sleep'
# 예약 명령(reserve, change_reserve, cancel_reserve)에서만 쓰는 대상. flat은 저장된 잠 자세와 상관없이 머리와 다리 모두 0도
RESERVE_TARGET = PURPOSE + ['flat', 'none']
RESERVE_DESC = PURPOSE_DESC + ', flat(머리와 다리 모두 0도, 예약에만), none'
AMPM = ['am', 'pm', 'none']
WEEK = ['mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun']
DATE = 'date'  # 검사는 check.py의 날짜 규칙
DATE_DESC = 'today, tomorrow, +2(모레), 요일 mon에서 sun, next_요일(다음 주 요일), none. 숫자 날짜와 모레보다 먼 N일 뒤는 지원하지 않음'
DAYS = 'none, daily, weekdays, weekend, 또는 요일을 +로 연결(mon+wed)'
TIME_DESC = '들은 그대로 HH:MM(00:00에서 23:59, 그리고 24:00), none'
# 대상 알람을 가리키는 칸. 시각·오전오후·요일로 고르고, all이면 전부
# all은 "함께 말한 조건(오전·오후, 요일)에 맞는 알람 전부"다. "아침 알람 전부 지워" -> target=all, target_ampm=am
# 전부라고 하지 않고 조건만 말하면("아침 알람 지워") target=none이고, 맞는 알람이 여럿이면 앱이 어느 것인지 묻는다(2026-10-15 결정)
TARGET = [('target', '대상 알람 시각 HH:MM, all(조건에 맞는 알람 전부), none', 'target'), ('target_ampm', '대상 알람의 오전·오후 am, pm, none', AMPM),
          ('target_days', '대상 알람의 요일 mon, mon+wed, weekdays, weekend, daily, none', 'days')]
# 2026-10-17 결정: 날짜(오늘·내일·모레·이번 토요일·토요일만)를 말했거나 "이번만"이면 once, 그 밖은 none.
# always는 none과 동작이 같아(말하지 않으면 묻지 않고 반복 설정 전체를 바꿈, 10/16) 뺐다. 대답(maum_2)의 scope는 그대로 once·always
SCOPE = ('scope', 'once(날짜를 말했거나 "이번만": 그 회차 하나만), none(그 밖: 그 알람의 반복 설정 전체)', ['once', 'none'])
ALARM_TYPE = ('type', 'basic, leave_bed, question, none', ['basic', 'leave_bed', 'question', 'none'])
# 대답(maum_2)의 type마다 value에 들어갈 수 있는 값. 목록이 아닌 것은 check.py가 모양을 검사한다
ANSWER_VALUES = {
 'yes': ['none'], 'no': ['none'], 'good': ['none'], 'bad': ['none'], 'cancel': ['none'], 'unclear': ['none'],
 'ampm': ['am', 'pm'], 'part': ['head', 'leg'], 'scope': ['once', 'always'],
 'date': 'answer_date',      # DATE와 같은 모양, none은 안 됨
 'time': 'answer_time',      # HH:MM, 오전·오후를 말했으면 am_HH:MM 또는 pm_HH:MM
 'number': 'answer_number',  # 들은 숫자 그대로 0에서 999. 맞는지는 앱이 덧셈 정답과 비교한다
}
# (토큰, command) -> [(값 이름, 허용 값 설명, 허용 값 목록 또는 검사 종류)]
SPEC = {
 ('maum_0', 'call'): [('purpose', PURPOSE_DESC + ', none("기본으로 가자"처럼 목적 없이 부름. 앱이 "어떤 자세로 바꿀까요?"라고 물음)', PURPOSE + ['none'])],
 ('maum_0', 'adjust'): [('part', 'head, leg, both(머리와 다리 모두, "평평"), none', ['head', 'leg', 'both', 'none']),
                        ('direction', 'up, down, same(직전 조절과 같은 방향, "조금 더"), none', ['up', 'down', 'same', 'none']),
                        ('amount', '0에서 90 사이 정수, max(끝까지), small(조금: 보드 기본 5도), none. 명시한 숫자가 small과 기본값보다 우선', 'angle'),
                        ('amount_type', 'delta(direction 쪽으로 바꿀 양), target(목표 각도. max와 0은 target. 숫자 목표는 말한 방향과 무관하게 해당 각도로 이동한다. 0도 목표도 허용한다. max는 direction 쪽의 끝이라 방향이 필요하다("끝까지 내려"는 아래 끝)), none', ['delta', 'target', 'none'])],
 ('maum_0', 'undo'): [],
 ('maum_0', 'halt'): [], # 자세 바꾸지마/움직이지마: 보드가 이동 중이면 정지, 대기 예약이면 취소 확인
 ('maum_0', 'set_default'): [('purpose', PURPOSE_DESC + ', none(현재 목적에 저장할지 확인하고, 현재 목적이 없으면 어느 자세로 저장할지 질문)', PURPOSE + ['none']), ('confirm', 'yes(저장 전 확인), no(명시적 저장). 목적 없으면 보드가 현재 목적을 확인하거나 어느 자세인지 질문', ['yes','no'])],
 ('maum_0', 'reserve'): [('purpose', RESERVE_DESC, RESERVE_TARGET), ('date', DATE_DESC, DATE),
                         ('ampm', 'am, pm, none', AMPM), ('time', TIME_DESC + '. relative면 지금부터 걸리는 시간', 'time'), ('time_type', 'absolute(정해진 시각), relative(지금부터), none', ['absolute', 'relative', 'none'])],
 ('maum_0', 'change_reserve'): [('purpose', RESERVE_DESC + ' (none이면 걸려 있는 예약)', RESERVE_TARGET),
                                ('date', DATE_DESC + ' (absolute일 때만 새 날짜. 말하지 않으면 none이고 앱은 기존 예약 날짜를 기준으로 함. earlier·later면 늘 none: "내일 예약 한 시간 앞당겨"의 "내일"처럼 기존 예약을 가리키는 날짜는 버림. 예약은 하나뿐임)', DATE), ('ampm', 'am, pm, none (absolute일 때 새 시각의 오전·오후)', AMPM),
                                ('time', TIME_DESC + '. earlier·later면 기존 예약에서 바꿀 시간', 'time'),
                                ('time_type', 'absolute(이 시각으로), earlier(기존 예약에서 이만큼 앞당김), later(기존 예약에서 이만큼 늦춤), none. 얼마나인지 말하지 않아도 방향을 말했으면 time=none에 earlier·later', ['absolute', 'earlier', 'later', 'none'])],
 ('maum_0', 'cancel_reserve'): [('purpose', RESERVE_DESC + ' (none이면 걸려 있는 예약)', RESERVE_TARGET), ('confirm', 'yes(간접 표현이라 앱이 확인한 뒤 실행), no(분명한 명령). 모델의 자신감이 아니라 표현마다 정해 둔 값', ['yes', 'no'])],
 ('maum_1', 'set'): [('date', DATE_DESC, DATE), ('ampm', 'am, pm, none', AMPM), ('time', TIME_DESC + '. relative면 지금부터 걸리는 시간', 'time'),
                     ('time_type', 'absolute(정해진 시각), relative(지금부터), none', ['absolute', 'relative', 'none']),
                     ALARM_TYPE, ('repeat', 'once, weekly, none', ['once', 'weekly', 'none']), ('days', DAYS, 'days'), ('confirm', 'yes(간접 표현이라 앱이 확인한 뒤 실행), no(분명한 명령). 모델의 자신감이 아니라 표현마다 정해 둔 값', ['yes', 'no'])],
 ('maum_1', 'change_time'): TARGET + [('date', DATE_DESC + ' (바꿀 날)', DATE), ('ampm', 'am, pm, none (새 시각의 오전·오후)', AMPM),
                             ('time', TIME_DESC + '. absolute면 새 시각, earlier·later면 당기거나 늦출 시간', 'time'),
                             ('time_type', 'absolute(이 시각으로), earlier(이만큼 당기기), later(이만큼 늦추기), none. 얼마나인지 말하지 않아도 방향을 말했으면 time=none에 earlier·later', ['absolute', 'earlier', 'later', 'none']), SCOPE],
 ('maum_1', 'change_type'): TARGET + [('date', DATE_DESC + ' (바꿀 날)', DATE), ALARM_TYPE, SCOPE],
 ('maum_1', 'change_level'): TARGET + [('level', 'one(한 자리), two(두 자리), up(한 단계 어렵게), down(한 단계 쉽게), none', ['one', 'two', 'up', 'down', 'none'])],
 ('maum_1', 'skip'): TARGET + [('date', DATE_DESC + ' (건너뛸 날)', DATE), ('confirm', 'yes(간접 요청은 제안 후 동의 필요), no(명시적 건너뛰기)', ['yes','no'])],
 ('maum_1', 'disable'): TARGET + [('start', '끄기 시작일: today, tomorrow, none. 모레 이후 시작은 지원하지 않음', ['today', 'tomorrow', 'none']), ('until', DATE_DESC + ' (날짜를 말했을 때. 이날까지 끄고 다음 날 다시 켬)', DATE),
                                  ('period', '1에서 60 사이 정수 일, none ("오 일간"처럼 기간을 말했을 때. 끝나는 날은 앱이 계산)', 'period')],
 ('maum_1', 'enable'): TARGET + [('date', DATE_DESC, DATE), ('create', 'yes(켜: 없으면 생성), no(다시 켜: 없으면 안내)', ['yes', 'no'])],
 ('maum_1', 'delete'): list(TARGET),
 ('maum_1', 'off'): TARGET + [('date', DATE_DESC + ' (대상 회차를 찾는 날짜; 해당 알람 자체를 끔)', DATE)],
 ('maum_2', None): [('type', ', '.join(ANSWER_VALUES), list(ANSWER_VALUES)),
                    ('value', 'type마다 정해진 값(ANSWER_VALUES). yes, no, good, bad, cancel, unclear는 none', 'answer')],
 ('maum_3', None): [('reason', 'out_of_scope(뜻은 분명하지만 지원하지 않음), app_only(폰 앱에서만 됨), unclear(요청 의도를 판단하기 어려움)', ['out_of_scope', 'app_only', 'unclear'])],
 ('maum_4', 'tell_time'): [],
 ('maum_4', 'repeat_last'): [],
 ('maum_4', 'tell_alarms'): [],
 ('General_Conversation', None): [],
}
# 보고서·기획 시트에 쓸 기능 목록: (파일럿 여부, 분류, 기능명, 토큰, command, 예시 출력, 예시 문장)
FUNCS = [
 ('파일럿', '자세', '목적 자세 부르기', 'maum_0', 'call', 'command=call, purpose=read', '책 좀 읽을래'),
 ('파일럿', '자세', '자세 조절', 'maum_0', 'adjust', 'command=adjust, part=head, direction=down, amount=5, amount_type=delta', '머리 오 도 내려'),
 ('파일럿', '자세', '되돌리기', 'maum_0', 'undo', 'command=undo', '아까 자세로 돌려줘'),
 ('정의', '자세', '기본 정하기', 'maum_0', 'set_default', 'command=set_default, purpose=none, confirm=yes', '이 자세가 이제 기본이야'),
 ('정의', '자세', '자세 예약', 'maum_0', 'reserve', 'command=reserve, purpose=sleep, date=none, ampm=pm, time=11:30, time_type=absolute', '밤 열한 시 반에 잠 자세로 해줘'),
 ('정의', '자세', '예약 시각 바꾸기', 'maum_0', 'change_reserve', 'command=change_reserve, purpose=none, date=none, ampm=none, time=00:30, time_type=later', '예약 삼십 분 늦춰줘'),
 ('정의', '자세', '평평하게 예약', 'maum_0', 'reserve', 'command=reserve, purpose=flat, date=none, ampm=none, time=12:00, time_type=absolute', '열두 시에 평평하게 해 줘'),
 ('정의', '자세', '예약 취소', 'maum_0', 'cancel_reserve', 'command=cancel_reserve, purpose=none, confirm=no', '자세 예약 취소해'),
 ('파일럿', '알람', '알람 설정', 'maum_1', 'set', 'command=set, date=tomorrow, ampm=am, time=07:00, time_type=absolute, type=none, repeat=none, days=none, confirm=no', '내일 오전 일곱 시 깨워줘'),
 ('정의', '알람', '알람 시각 바꾸기', 'maum_1', 'change_time', 'command=change_time, target=07:00, target_ampm=am, target_days=none, date=none, ampm=pm, time=08:00, time_type=absolute, scope=none', '오전 일곱 시 알람을 오후 여덟 시로 바꿔줘'),
 ('정의', '알람', '알람 종류 바꾸기', 'maum_1', 'change_type', 'command=change_type, target=none, target_ampm=none, target_days=none, date=none, type=leave_bed, scope=none', '침대에서 나와야 꺼지는 알람으로 해줘'),
 ('정의', '알람', '질문 알람 난이도 바꾸기', 'maum_1', 'change_level', 'command=change_level, target=none, target_ampm=none, target_days=none, level=two', '알람 문제 두 자리로 내'),
 ('정의', '알람', '한 번 건너뛰기', 'maum_1', 'skip', 'command=skip, target=none, target_ampm=none, target_days=none, date=tomorrow, confirm=no', '내일만 건너뛰어'),
 ('정의', '알람', '잠시 끄기', 'maum_1', 'disable', 'command=disable, target=all, target_ampm=none, target_days=none, until=none, period=5', '오 일간 알람 다 꺼'),
 ('정의', '알람', '다시 켜기, 삭제', 'maum_1', 'enable, delete', 'command=delete, target=07:00, target_ampm=am, target_days=wed', '수요일 오전 일곱 시 알람 삭제해'),
 ('정의', '알람', '끄기(건너뛰기와 삭제 중 모름, 앱이 되물음)', 'maum_1', 'off', 'command=off, target=none, target_ampm=none, target_days=none', '알람 꺼줘'),
 ('파일럿', '알람', '질문 알람 미루기', 'maum_1', 'change_time', 'command=change_time, target=none, target_ampm=none, target_days=none, date=none, ampm=none, time=00:10, time_type=later, scope=none', '십 분만 더'),
 ('파일럿', '대답', '숫자 대답', 'maum_2', '(없음)', 'type=number, value=15', '십오요'),
 ('정의', '대답', '예·아니오 대답', 'maum_2', '(없음)', 'type=yes, value=none', '응'),
 ('정의', '대답', '빠진 값 채우는 대답', 'maum_2', '(없음)', 'type=part, value=leg', '다리'),
 ('정의', '대답', '마음에 듦·안 듦', 'maum_2', '(없음)', 'type=bad, value=none', '불편해'),
 ('정의', '대답', '대상 없는 취소', 'maum_2', '(없음)', 'type=cancel, value=none', '그거 취소해'),
 ('파일럿', '기타', '지원하지 않는 요청', 'maum_3', '(없음)', 'reason=out_of_scope', '불 좀 꺼줘'),
 ('정의', '기타', '앱에서만 되는 요청', 'maum_3', '(없음)', 'reason=app_only', '알람 소리 줄여'),
 ('정의', '안내', '지금 시각 알려 주기', 'maum_4', 'tell_time', 'command=tell_time', '몇 시야'),
 ('정의', '안내', '방금 한 말 다시 들려주기', 'maum_4', 'repeat_last', 'command=repeat_last', '뭐라고'),
 ('정의', '안내', '내일 알람 알려 주기', 'maum_4', 'tell_alarms', 'command=tell_alarms', '알람 뭐뭐 있어'),
 ('파일럿', '기타', '일반 대화', 'General_Conversation', '(없음)', '(값 없음)', '오늘 날씨 어때'),
]
def render(tok, fields):
    body = ', '.join(f'{k}={v}' for k, v in fields)
    return f'<{tok}>({body}){END}'

# 함수 설명(Function Description). 마음AI 방식처럼 학습 문장 뒤에 붙여 모델이 토큰과 값의 뜻을 함께 배우게 한다
# 이름표 하나에 설명 하나. 값 목록은 위 SPEC과 같아야 한다. 실행하는 함수가 아니라 학습용 설명이다
# v0.6: 필드 목록은 SPEC에서 자동 생성해 규격과 설명의 드리프트를 막습니다.
# 2026-10-18: 학습용 설명은 출력 판정만 포함. 보드 실행·안내 규칙은 docs에 유지.
RULES = {
'maum_0': """Extract one utterance; never infer device state. Numeric angles override small/defaults: '십도로'=target, '십도 올려'=delta; 0/max use target. Missing amount=none. '좀/조금/쫌/살짝' movement=small,delta; '조금 더'=direction same. Too-high complaints imply down,small; absent part=none. '다 내려/전부 내려/평평/눕혀'=both,down,0,target. '다 올려'=part none,up,max,target. '잘래/졸려/잠온다'=both flat; explicit part/angle wins. Only explicit sleep posture/mode calls purpose=sleep. Future sleeping reserves flat. '책자세로 해'=call read; '이 각도 책자세로 해'=set_default read. No separate base posture; missing purpose=none. '자세 바꾸지마/움직이지마'=halt. Sleep negation and '내가 알아서 잘게'=out_of_scope, not cancellation. Explicit '잠자세 취소'=cancel_reserve sleep,confirm=no. '책읽을래'=read; unknown '책을래' and context-free '틀게'=unclear.""",
'maum_1': """Extract intent and stated values; never infer device state or a target. target=all only for explicit all; retain its ampm/days filters. Missing values=none. Change_time/type: date or '이번만/다음번만' ->scope=once; otherwise none, including '앞으로 계속'. Bare weekday selects target_days; '이번 토요일/토요일만' selects date. New set with bare weekday uses weekly. '오늘부터/내일부터' recurring set/change ignores start date; later starts are out_of_scope. Disable instead preserves start=today/tomorrow and period; later starts unsupported. Numeric calendar dates and '이번 주만' changes unsupported. Off differs from delete and skip: dated off selects that day's alarm; explicit only that occurrence uses skip. Enable: '켜'=create yes, '다시 켜'=no; preserve date. '일곱시 알람'=set time 07:00. '담주월 아침에 한 여섯시쯤'=set next_mon,am,06:00. '내일만 (그냥) 기본 알람'=change_type tomorrow,basic,once.
Explicit delay ('알람 N분 미뤄', '오분 미뤄바')=change_time later; earlier/later remains even if time=none. Preserve duration, including two hours=02:00; no snooze command or 30-minute output clamp. '삼십분만 잘게', sleep-more without explicit alarm change, and bare 'N분만 더/N분만' ->set relative,confirm=yes. A bare command '다시 깨워/다시 울려' with no ringing-alarm cue and no sleep-more wording ->set relative,confirm=no (user decision 2026-10-26). '이십분만 더 자게 미뤄' is such a proposal; explicit '알람 오분 미루고 더 잘래' is change_time. Missing proposal duration uses time/time_type=none. Direct new alarm requests use confirm=no. Indirect '내일 쉬니까 너도 쉬어'=skip all,tomorrow,confirm=yes. '오전 삼십분 일찍 출발해야돼'=change_time earlier 00:30,target_ampm=am. '일곱시에 네가 일해라/난 항상 앞으로 일곱시'=unclear.""",
'maum_2': """Extract short answers without guessing context. '싫어'=no. Part-only words=part; explicit direction is adjust, not part answer. Corrected values use the final correction. Competing numbers without a final choice=unclear. Scope answers once/always remain valid. Date answers, even with 만, use date. '아침에 말고/오전에 말고'=ampm pm. Time values use HH:MM or am_HH:MM/pm_HH:MM when stated; number values 0..999. Other value sets follow ANSWER_VALUES.""",
'maum_3': """unclear: intent cannot be determined ('그냥 틀게', unknown '책을래'). out_of_scope: understood but unsupported, including numeric calendar dates, settings starting after tomorrow, changing only this week, standalone sleep negations and '내가 알아서 잘게'. app_only: phone-only features, including alarm/voice volume requests or complaints; not repeat_last. A recognizable supported command missing parameters uses that command with none, not unclear. Shortness, dialect, spelling variation, repetition or incomplete grammar alone does not imply unclear. Meaningful ordinary conversation is General_Conversation. Ambiguous short answers use maum_2 type=unclear; malformed output is not semantic unclear.""",
'maum_4': """tell_time: current time. repeat_last: repeat the previous spoken message. tell_alarms: report alarms.""",
'General_Conversation': """Meaningful ordinary conversation without a supported bed command.""",
}
# 같은 칸 설명은 한 번만 쓰고 명령별 출력 순서는 SPEC에서 생성합니다.
_ALARM_FIELDS = {
 'target':'existing alarm HH:MM, all matching stated filters, or none',
 'target_ampm':'existing alarm am/pm/none', 'target_days':'existing alarm days',
 'date':'occurrence date; set=new date, change=affected date, off/enable=selected date',
 'ampm':'new time am/pm/none', 'time':'HH:MM as spoken; duration for relative/earlier/later; none if missing',
 'time_type':'absolute=new clock time, relative=from now, earlier/later=shift duration, none',
 'type':'basic/leave_bed/question/none', 'repeat':'once/weekly/none',
 'days':'none/daily/weekdays/weekend or ordered unique mon..sun joined by +',
 'confirm':'yes=indirect proposal, no=direct request; not model confidence',
 'scope':'once=specified date or explicit one occurrence; otherwise none',
 'level':'one/two digit arithmetic, up/down difficulty, none',
 'start':'today/tomorrow/none', 'until':'last disabled date, none',
 'period':'integer days 1..60 or none', 'create':'yes for 켜, no for 다시 켜',
}
# 2026-10-18: 부위와 이동 방향은 조사 및 문장 역할로 구분한다.
RULES['maum_0'] += " When referring to a bed section, 위/위쪽/위에/위를/위가 means head; 아래/아래쪽/밑/밑에 means leg. Directional 위로/아래로 means up/down, not a body part. Explicit body part and direction are independent: 위쪽 내려 is head/down; 다리 위로 is leg/up. 움직여/바꿔 without a direction is adjust with direction=none. A part-only selection is maum_2 part, not movement."
RULES['maum_2'] += " Section selections 위쪽/위가 좋아 mean part=head; 아래/밑/아래요 mean part=leg. If movement is requested, use maum_0 adjust instead; do not infer direction from the section name."
FUNC_DESC = {}
for _tok in RULES:
    _lines = [RULES[_tok], 'Times remain as spoken: eighteen -> 18:00 with ampm=none; evening seven -> 07:00 with ampm=pm. Midnight is am_12:00, noon pm_12:00. Corrections with 아니 use the final corrected value and preserve other fields. Dates beyond supported values are unsupported; numeric periods and durations are not calendar dates.', 'Output exactly the ordered fields below; missing information is none unless a field explicitly specifies otherwise.']
    if _tok == 'maum_1':
        _lines.append('Dates: today,tomorrow,+2,mon..sun,next_mon..next_sun,none. Clock/duration HH:MM up to 24:00; no 24:30. AM/PM clock hours 1..12. Repeated field definitions:')
        _lines.extend(n+': '+d for n,d in _ALARM_FIELDS.items())
    for (_t, _cmd), _fs in SPEC.items():
        if _t != _tok: continue
        _body = ', '.join(n for n,_,_ in _fs) if _tok == 'maum_1' else '; '.join(n + ': ' + d for n,d,_ in _fs)
        _lines.append(('command=' + _cmd if _cmd else 'No command field') + ': ' + _body)
    FUNC_DESC[_tok] = '\n'.join(_lines)
