"""v0.9: v0.8 with skip and disable merged into skip (2026-11-03). v0.7: 2026-10-19 decisions. Same seven custom tokens; no board implementation."""
from copy import deepcopy
from . import legacy_spec as old
VERSION = 'v0.9'
REVISION = 'skip-merged-79-2026-11-03'
END = old.END
SPEC = deepcopy(old.SPEC)
ANSWER_VALUES = deepcopy(old.ANSWER_VALUES)
ANSWER_VALUES.pop("good", None)
# good is historical only; never an accepted answer in the current schema.
render = old.render
PURPOSE = old.PURPOSE
RESERVE_TARGET = old.RESERVE_TARGET

def replace_field(key, name, desc, kind):
    SPEC[key] = [(n, desc, kind) if n == name else (n,d,k) for n,d,k in SPEC[key]]

# Existing outputs are unchanged except halt and delete (explicit migration required).
SPEC.pop(('maum_0','halt'), None)  # merged into maum_2 reference keep
replace_field(('maum_0','adjust'),'direction','up/down/same/none; context_up only for part + small with no direction', ['up','down','same','none','context_up'])
replace_field(('maum_0','change_reserve'),'date','new date for absolute or missing clock (none); none for relative/earlier/later', 'date')
replace_field(('maum_0','change_reserve'),'time_type','absolute/relative/earlier/later/none; relative is from now', ['absolute','relative','earlier','later','none'])
replace_field(('maum_1','skip'),'date','date or this_weekend (only the two dates of this week)', 'skip_date')
SPEC['maum_1','delete'] += [('date','date selecting alarms to delete','date'),('state','enabled: only enabled; any: no state filter',['enabled','any'])]
SPEC['maum_1','delay_active'] = [('time','duration as spoken, none if omitted; board enforces 30-minute limit','time')]
ANSWER_VALUES.update({'duration':'answer_duration','relative_time':'answer_duration','selection':['all'],'wait':['none'],'reference':['keep'],'purpose':PURPOSE})
replace_field(('maum_2',None),'type',', '.join(ANSWER_VALUES),list(ANSWER_VALUES))
# Only composite target replies use a command. Simple time/date replies retain their old shape.
SPEC['maum_2','select_alarm'] = deepcopy(old.TARGET) + [('date','date','date')]
# Domain is intentionally absent: it must come from the pending request or a question.
SPEC['maum_2','request'] = [('operation','delay/advance/delete/skip/cancel',['delay','advance','delete','skip','cancel']),('target','all only if explicit, otherwise none',['all','none']),('date','date for skip; none otherwise','skip_date'),('time','duration for delay/advance; none otherwise','time')]
# 2026-10-19: direct posture requests vs proposals require explicit consent.
CONFIRM_NEW_COMMANDS = ('call', 'adjust', 'undo', 'reserve', 'change_reserve')
CONFIRM_POSTURE_COMMANDS = CONFIRM_NEW_COMMANDS + ('set_default', 'cancel_reserve')
for command in CONFIRM_NEW_COMMANDS:
    SPEC['maum_0', command] += [('confirm', 'yes: ask consent before any change; no: explicit request, still resolve missing values', ['yes', 'no'])]
SPEC['maum_0','reset_default'] = [('purpose','stored posture to restore; all only if explicit; ask if none',PURPOSE+['all','none']),('confirm','yes: proposal; no: direct request, resolve purpose first',['yes','no'])]
SPEC['maum_0','cancel_target_move'] = []
CONFIRM_POSTURE_COMMANDS += ('reset_default',)
SPEC['maum_0','reserve_undo'] = deepcopy(SPEC['maum_0','reserve'])
SPEC['maum_0','reserve_undo'] = [(n,d,k) for n,d,k in SPEC['maum_0','reserve_undo'] if n != 'purpose']
# Completion of short replies and state-dependent level changes.
ANSWER_VALUES['part'] = ['head','leg','both']
ANSWER_VALUES['duration'] = 'answer_duration_days'
SPEC['maum_1','change_level'] += [('date','date identifying the alarm or requested occurrence','date'),('scope','once only when explicitly limited to that occurrence; otherwise none',['once','none'])]
RULES = deepcopy(old.RULES)
# Remove superseded directives from the live description; preserve the historical source.
RULES['maum_2'] = RULES['maum_2'].replace("'싫어'=no.", "Declining the current proposal ends it (cancel); rejecting/correcting a value uses no.")
RULES['maum_0'] += " Explicitly movement-targeted stopping uses maum_2 reference keep; untargeted current-work interruption uses maum_2 cancel. Explicit movement prohibition or holding still also uses maum_2 reference keep, whether already stationary or moving. contextual is historical only and is rejected by this training schema. Motion never cancels or asks to cancel future reservations. Explicit current-angle storage updates saved angles, not movement; mere use intent is not storage. Part+small without direction uses context_up; explicit direction/numeric angle wins. Relative change_reserve is from now, not a shift of the old reservation."
RULES['maum_1'] = RULES['maum_1'].replace('no snooze command or 30-minute output clamp','no duration output clamp; delay_active is separate from changing a scheduled alarm')
RULES['maum_1'] += " Explicit current-ringing-occurrence postponement uses delay_active; preserve duration even above 30 minutes so the board can reject it. Do not infer an active alarm. Dated delete preserves date; enabled-only delete uses state=enabled, otherwise any. This-weekend-only skip uses date=this_weekend, not recurring off. Disable missing start remains none; a background event date is not a start instruction unless the disabled period is tied to that event (그 사이에, 그동안), then that date is the start. Type-only new alarm intent uses set with missing time, not automatic type change. Voice timbre/gender change is unsupported; volume is app_only."
RULES['maum_2'] += " Explicit duration reply uses duration: HH:MM for hours/minutes, days_N for an explicit number of days (weeks convert to days). From-now reply relative_time keeps HH:MM. No clock AM/PM on durations. Explicit all selection uses selection=all. Difficulty selections use maum_1 change_level, including short replies. Unfinished hesitation without a request/value uses wait; it is not yes or unclear (2026-11-14 exception: after a yes/no question a whole utterance of one syllable 음/엉/으/응/어/웅/허 is yes). Composite alarm-target replies use select_alarm. A context-referential change request for an unnamed prior thing uses request; established alarm-delay intent still uses change_time. Do not relabel solely because the alarm noun is absent; preserve operation, explicit all, skip date and shift duration, never infer alarm/posture. For request skip the board asks confirmation before skipping; no action until domain and target are resolved."
RULES['maum_0'] += " Consent is separate from intent and missing slots: every posture call/adjust/undo/reserve/change_reserve/set_default/cancel_reserve has confirm=yes/no. Direct movement/angle/posture/reservation/storage/cancellation requests use no; indirect wishes, activities, sleepiness, complaints or inferred preferences use yes. Bare activity nouns (book/TV/rest) are not explicit movement requests: propose with yes; explicit posture/mode calls are direct, but merely naming a posture inside a wish or preference does not make it direct; judge the whole request. Short numerical angle requests and imperatives are direct only when the whole utterance is a request; wishes/preferences remain confirm=yes even with numbers or max. Direction inferred via context_up always requires confirm=yes; unresolved direct requests ask for direction rather than guessing. Explicit action wins over background intent (sleepy plus lower head = direct head lowering). For yes, resolve required slots then ask about the concrete action; slot answers are not consent. No movement, reservation change, stored-purpose change or undo-history mutation before consent. Stop immediately for reference keep without consent. Preserve the intended posture/angle mapping; unclear utterances remain unclear, not guessed proposals. Future activity/sleep intent requires consent before scheduling, not a second consent at execution time."
RULES['maum_2'] += " Accepting a prior proposal, including 그걸로 해 줘/그거 좋겠다, uses type=yes,value=none. The board binds yes to the live unambiguous question: consent executes a proposed action, a proposed slot value fills that slot and continues required checks. Missing, stale, or ambiguous proposal means clarify, never execute by guessing. Explicit values and ordinal replies keep their own types. Keeping current configuration uses reference=keep, including 이대로 둬 (2026-11-13/14: after a yes/no proposal 그대로요/유지해 주세요 is no and 이대로 확정해 줘 is yes); explicit movement stop/prohibition also uses reference keep. reference keep never offers storage."
# Current-work interruption is semantic, not an exact phrase allowlist.
RULES['maum_2'] += " Ending or declining the current proposal/activity uses type=cancel,value=none. Do not split refusal versus interruption by wording or hidden state. Standalone content rejection uses type=no; board closes the pending question silently. Explicit corrected requests retain their action with confirm=yes. The board binds cancel to the current interaction: dismiss a pending proposal, otherwise stop its active work/guidance; For current-interaction termination (type=cancel), no live context means silent no-op. An underspecified cancellation request for a referent instead uses command=request, operation=cancel, target=none, date=none, time=none; if no unambiguous live referent exists, ask what to cancel without changing anything. If it refers to a pending proposal, dismiss only that proposal. Never infer deletion or skipping from cancellation alone. Never stop unrelated concurrent work or erase saved settings/future reservations. Explicit movement stops and named reservation cancellation/deletion keep their commands. Same input fields ([상태], [앞 질문], [앞 대답], [말]), same model output; other execution context belongs to the board."

RULES['maum_0'] += " Resetting/deleting saved posture settings means reset_default, not saving current angles or moving the bed. Explicit all/every saved posture uses purpose=all; plural alone does not imply all. All restores every purpose to product defaults without moving the bed; direct all requests do not ask which purpose or repeat consent, while confirm=yes requires consent. Preserve an explicitly named purpose; otherwise purpose=none and ask which preset to restore to product defaults, regardless of history. Direct reset requests use confirm=no; proposals yes. Cancelling a target-posture setup uses cancel_target_move, not general undo or reservation cancellation. Emit this intent independently of hidden history. Board retains the latest explicit target move identity and its pre-move angles; intervening adjustments do not invalidate it. A new target move replaces it. Missing history or an explicitly mismatched target means unsupported without movement. Preserve spoken target_angle and target_purpose for matching, never infer them from hidden history."

RULES['maum_0'] += " Reservation cancellation changes only the selected future reservation, even while the bed is moving; do not halt current motion. Reference keep stops/holds current motion and dismisses a pending proposal, never a future reservation. Already stationary means keep still, not unsupported. Explicit replacement requests after rejection words keep the replacement action with confirm=yes."

# Decisions confirmed on 2026-10-24. No new output tokens or reasons.
RULES['maum_0'] += " Numeric target angles override the spoken direction for execution, including up+target zero and same+numeric target. Preserve the stated direction in output. Zero delta is invalid. max means the end in the stated/context-resolved direction: down+max is valid. Directionless maximum requests such as 머리 최대로 use same. Direct continuation requests (좀 더, 더 가) use same,confirm=no; wishes use same,confirm=yes. small is a five-degree delta; a bare 더 keeps amount=none and the board uses ten degrees. During movement continuation is based on the previous commanded target, not an intermediate measured angle. No valid unambiguous adjustment history means unsupported and no movement. Directional complaints (too reclined/sagged versus too raised) imply up versus down,small,delta,confirm=yes; preserve named part, otherwise none. Discomfort without a directional clue uses maum_2 bad. Numeric/max wishes still require confirm=yes; direct 야 최대한 uses same,confirm=no. Halt stops/holds current movement and dismisses a pending proposal, never cancels a future reservation."
RULES['maum_1'] += " Explicit 매주 without weekday uses repeat=weekly,days=none; the board asks for the weekday. Interpret time expressions conditionally: 밤 열두 시 is am 12:00, not pm."
RULES['maum_2'] += " Standalone 이십일 or 이십일이요 is number,value=21. Explicit calendar-date context such as 이십일까지 꺼 is out_of_scope because numeric calendar dates are unsupported. Preserve request operation=cancel,target=all when explicitly stated; the board resolves the referent without guessing. Lack of a direction in discomfort alone means bad, not guessed adjustment."

# Team response decisions, 2026-10-24.
RULES['maum_2'] += " 모르겠어 without a concrete request/value uses type=unclear,value=none: no value is chosen. Board says 천천히 생각하셔도 돼요. 정하시면 말씀해 주세요. and waits until the current response deadline. Named posture selection/correction without an explicit action, e.g. 독서 말고 휴식 자세로, uses type=purpose,value=rest; do not guess call versus storage. Explicit movement or storage verbs retain their commands. The board binds purpose to the live compatible question; without one ask whether to move, never move automatically. Silence is not a model utterance: after the configured response timeout close only the current conversation."
RULES['maum_0'] += " A reservation change specifying a new date/day period but no clock, without 날짜만 or another explicit clock-preservation cue, preserves date and ampm with time=none,time_type=none; ask for the missing clock before changing anything. A scheduled return uses reserve_undo with destination and timing; resolve and snapshot the selected destination when accepting the reservation, not at execution. Never silently substitute flat except the specified saved-without-history fallback."

RULES['maum_0'] += " 잠 예약, 잠예약 and 잠 자세/수면 자세 reservation all refer to the sleep preset (2026-11-09: a user who wants flat just lies flat; a reservation is made to get the sleep posture). 쭉 내려 without a named part means both,down,0,target,confirm=no; preserve named part when present."
RULES['maum_2'] += " Actionless named posture choices use purpose even if 요 or filler 음 is absent (수면자세로 and 수면자세로요). Do not use politeness alone to distinguish call from a reply. Explicit movement/storage verbs still select call/set_default. Explicit 전체/다 해 줘 uses selection=all; board resolves the pending domain."

RULES['maum_2'] += " Part replies accept both as well as head/leg. Duration days_N preserves an explicit day unit; weeks convert to seven days per week. Bare numbers remain number, not a guessed duration. Do not use days_N for relative_time. Day duration answers use 1..60 days, matching disable period; unsupported longer day spans use out_of_scope."
RULES['maum_1'] += " Change_level preserves date and scope independently. A date identifying the alarm alone is not scope=once. Explicit 오늘만/내일은/이번만 or another occurrence limitation uses scope=once. Never infer repeat status from the utterance. The board resolves the target: a one-shot alarm may be updated for its sole occurrence; a repeating alarm with scope=once must be rejected without changing its persistent level. Scope=none updates the selected alarm persistently. Missing or ambiguous targets must be resolved first; no silent conversion of once to a persistent change."

from .undo_policy import apply as apply_undo
from .context_extensions import apply
apply(SPEC, ANSWER_VALUES, RULES)
apply_undo(SPEC, RULES)
from .action_policy_82 import apply as apply_action_policy
apply_action_policy(SPEC, RULES)
replace_field(("maum_2",None), "value", "type-specific value; yes/no/bad/cancel/unclear use none", "answer")
# 2026-10-26 7차 결정(). 학습 자료는 expressions/round7_decisions_1026.py·round7_additions_1026.py로 맞춘다.
replace_field(('maum_1','disable'),'start','start date as spoken: today/tomorrow/+2/days_N up to 60/weekday/next_weekday; 주말부터=sat, 다음 주부터=next_mon; none if not said','alarm_date')
RULES['maum_0'] += " 2026-10-26: Stopping, holding still, movement prohibition and keeping the current shape (멈춰, 움직이지 마, 그대로 둬, 여기서 더 바꾸지 마) all use maum_2 reference keep; halt is removed from SPEC; old datasets retain their own frozen schema. 덜 (덜 올라갔으면, 덜 세워) is small,delta. A downward limit (끝까지 내려, 맨 아래까지, 끝까지 눕혀) is always 0,target; max is only for up or unspecified direction. An activity while resting picks that activity's preset (책 보면서 쉬고 싶어=read, 영상/티비 보면서=tv); plain resting or other activities=rest. There is only one posture reservation: 하나만/두 개/여러 개/다/전부/모두 취소 and dated cancellations all cancel it with purpose=none. A spoken posture name is kept as purpose (티비 자세 예약 취소=tv); the board cancels only when it matches the reservation, otherwise it says which posture is reserved."
RULES['maum_1'] += " 2026-10-26: Disable is used only when a start, a number of days or an end date is stated; 잠깐/당분간/한동안/며칠/일단/나중에 켤게 without them is off. Disable start accepts alarm dates (today, tomorrow, +2, days_N up to 60, weekday, next_weekday); 주말부터=sat, 다음 주부터=next_mon, 주말까지/이번 주까지=until sun; weeks convert to days; months and years are out_of_scope. Enable never creates an alarm (create=no): 켜 targets an existing alarm. Any 덧셈/계산/문제 wording in change_level fills target_type=question; a named existing kind (소리/덧셈/침대에서 나와야) fills target_type in every alarm command. A deadline (내일 아홉 시까지 가야 해, 일곱 시까지는 깨야 돼) is not the alarm clock: keep the spoken date, time none, confirm=yes. Time-of-day words that describe an event or background (아침 회의, 새벽 배송, 저녁 먹고) are not am/pm."
RULES['maum_2'] += " 2026-10-26: 그대로/이대로/현재대로 replies are reference keep even after 응 (2026-11-13/14: not after a yes/no proposal, where they are no); 말한 그대로/그거 그대로/이대로 확정 refer to the proposal and stay yes."
RULES['maum_3'] += " 2026-10-26: Changing the alarm ringtone is app_only."
RULES["maum_2"] += " Positive approval/comfort including 좋아, 좋아아, 딱 좋아, 이 정도가 좋아 is yes,none; good is removed. The board resolves live confirmation versus recent adjustment satisfaction. Never propose saving from positivity. Bare posture names including repetitions and polite endings use purpose; activity wishes retain call yes. Bare 아니라니까/아니라고 reject content (no); explicit ending keeps cancel."

# Round7: halt has been migrated in both development and evaluation.
SPEC.pop(('maum_0', 'halt'), None)

# 2026-11-03 결정: 한 번 건너뛰기(skip)와 기간 끄기(disable)를 skip 하나로 합친다(81종 → 79종).
# 말한 적용 범위를 그대로 남긴다. 하루는 date, 여러 날은 start/until/period, 아무 범위도 없으면 다음 한 번.
# 다시 켤 때까지 계속 끄는 off는 그대로 둔다. v0.8 자료는 v08 폴더에 보존한다.
_skip = dict((n, (d, k)) for n, d, k in SPEC['maum_1', 'skip'])
_disable = dict((n, (d, k)) for n, d, k in SPEC['maum_1', 'disable'])
SPEC['maum_1', 'skip'] = [
    ('target',) + _skip['target'], ('target_ampm',) + _skip['target_ampm'], ('target_days',) + _skip['target_days'],
    ('date', 'one day the alarm does not ring, or this_weekend; none if no single day is stated', 'alarm_skip_date'),
    ('start', 'first day of a stated multi-day span; none if not said (from now)', 'alarm_date'),
    ('until', 'last day of a stated span; the alarm rings again the next day', 'alarm_date'),
    ('period', 'number of days of a stated span (1..60)', 'period'),
    ('target_type',) + _skip['target_type'], ('target_order',) + _skip['target_order'],
    ('confirm', 'no: explicit request; yes: wish or corrected request, ask first', ['no', 'yes'])]
SPEC.pop(('maum_1', 'disable'))
RULES['maum_1'] += (" 2026-11-03 (v0.9): skip and disable are one command, skip. skip silences only the stated scope and the alarm then rings"
    " on its usual schedule. Next occurrence (다음 한 번만, 이번만): date/start/until/period all none. One named day (오늘만, 내일 하루만,"
    " 오늘까지, 오늘 하루만 꺼): date=that day; never move a passed today to tomorrow. This weekend only: date=this_weekend. Several days:"
    " start (none=from now), until (last day) or period (days); a start alone keeps start and the board asks how long. A single named day"
    " is always written as date, never as start+period=1 or start=until. off keeps an alarm off until turned on again; a date that"
    " names which alarm (내일 알람 꺼 둬) stays off with date, while 내일만 limits when it is silent and is skip. Supersedes every"
    " earlier rule that mentions disable.")

# Definitions come directly from schema. Device timers and spoken responses stay in docs.
TYPE_HELP = {'time':'HH:MM 00:00..23:59 or 24:00, none','date':'today,tomorrow,+2,mon..sun,next_mon..next_sun,none','skip_date':'date or this_weekend','days':'none,daily,weekdays,weekend or ordered unique mon..sun joined by +','angle':'integer 0..90,max,small,none','target_angle':'integer 0..90 or none','target':'HH:MM,all,none','period':'integer 1..60 or none','answer':'value depends on type'}
TYPE_HELP.update({'alarm_date':'today,tomorrow,+2,days_N (N>=3),weekday,next_weekday,none','alarm_skip_date':'alarm_date or this_weekend','order':'index_N (N>=1),last,none'})
FUNC_DESC = {}
for tok in RULES:
    lines=[RULES[tok], 'Use exactly these ordered fields. Missing values are none unless explicitly specified. Numeric time retains spoken hour; am/pm hours 1..12. Midnight (자정, 밤 열두 시)=24:00,ampm=none (end of that day; 2026-11-09 unified); 오늘 자정=today,24:00,ampm=none. Noon=pm 12:00.']
    keys={}
    for (t,c),fs in SPEC.items():
        if t!=tok:continue
        lines.append(('command='+c if c else 'No command')+': '+', '.join(n for n,_,_ in fs))
        for n,d,k in fs:
            val='/'.join(k) if isinstance(k,list) else TYPE_HELP[k]
            keys.setdefault(n,set()).add(val)
    lines.extend(n+': '+'; '.join(sorted(v)) for n,v in keys.items())
    if tok=='maum_2':lines.append('Answer values: '+str(ANSWER_VALUES))
    FUNC_DESC[tok]='\n'.join(lines)

def output(tok, command=None, **values):
    fs=SPEC[tok,command]
    if set(values)!={n for n,_,_ in fs}:raise ValueError('Provide every declared field, no implicit guesses')
    return render(tok, ([('command',command)] if command else [])+[(n,values[n]) for n,_,_ in fs])

# Training-only concise rendering; full RULES remain above for specification/audit.
from .compact_description import build_descriptions, DESCRIPTION_REVISION
FUNC_DESC = build_descriptions(SPEC, ANSWER_VALUES, TYPE_HELP)

# Explicit shorthand/reference distinction; never infer the hidden preceding question.
RULES['maum_1'] += " Bare date/clock plus alarm, including polite endings, is set,no without an explicit existing-reference marker. Date plus clock alone is set; clock alone remains a time reply. A type-only new alarm noun is set with missing time. Difficulty date-topic particles restrict the occurrence; a bare dated alarm reference does not."
RULES['maum_2'] += " select_alarm requires an explicit existing-reference marker, order/all, or composite date/day-period filters without a clock. Polite endings alone never turn set into select_alarm. Hidden previous questions do not change model gold (the visible [앞 질문] and, from 2026-11-14, [앞 대답] fields do); the board routes shorthand set values to pending target selection. Explicit new requests remain new requests."

# ── 2026-11-04 경계 점검 결정(검토 결정표, "작업해") ─────────────────────────────
# 기준: 말한 정보는 보존하고, 행동·대상·범위가 불명확하면 바꾸기 전에 묻는다. 명확화 질문의 대답은 값을 채울 뿐 실행 동의가 아니다.
# R4: 고를 일을 침대에 맡기는 말(알아서 해·네가 정해·아무거나)은 동의(yes)와 나눠 delegate로 쓴다(11/02 결정을 바꿈, 80종).
ANSWER_VALUES['delegate'] = ['none']
SPEC['maum_2', None] = [(n, d, (k + ['delegate'] if n == 'type' and isinstance(k, list) and 'delegate' not in k else k)) for n, d, k in SPEC['maum_2', None]]
# R8: 알람 바꾸기의 적용 범위. once=그 회차만(그날만·이번만), always=앞으로 계속(앞으로·계속·매번), none=말하지 않음.
#     날짜가 있는데 범위를 말하지 않으면 none으로 두고 보드가 바꾸기 전에 묻는다(10/17 "날짜가 있으면 once"를 바꿈).
for _cmd in ('change_time', 'change_type', 'change_level'):
    replace_field(('maum_1', _cmd), 'scope', 'once=only that occurrence; always=from now on; none=not stated (the board asks when a date is given)', ['once', 'always', 'none'])
# R10: 기간 끄기의 시작일. 배경 일의 날짜("내일 출장이라")만 있고 끄는 기간과 이어지지 않으면 시작일을 짐작하지 않고 ask(보드가 "언제부터 꺼 둘까요?")
replace_field(('maum_1', 'skip'), 'start', 'first day of a stated multi-day span; none=from now; ask=a span is requested but its first day is unclear', 'skip_start')
TYPE_HELP['skip_start'] = 'alarm_date or ask'
# R3: 저장값 초기화가 저장값을 말한 것인지(saved), 침대 이동과 갈리지 않는지(unclear). unclear면 보드가 바꾸기 전에 묻는다
SPEC['maum_0', 'reset_default'] = [SPEC['maum_0', 'reset_default'][0],
    ('object', 'saved=the saved preset values; unclear=could also mean moving the bed', ['saved', 'unclear']),
    SPEC['maum_0', 'reset_default'][1]]
# R6: 방향을 말하지 않은 조절은 방향을 짐작하지 않는다(context_up을 쓰지 않음, direction=none으로 두고 보드가 묻는다)
replace_field(('maum_0', 'adjust'), 'direction', 'up/down/same=continue the last direction/none=not stated', ['up', 'down', 'same', 'none'])
RULES['maum_2'] += (" 2026-11-04: delegate=the user hands the choice to the bed (알아서 해, 네가 정해, 아무거나); it is not consent to a pending"
    " proposal. Bare durations (오분만, 십 분 더, 한 시간만) without sleep or alarm words are duration replies, not new alarms.")
RULES['maum_1'] += (" 2026-11-04: scope once=그날만/이번만, always=앞으로/계속, none=not stated; a date alone does not decide scope."
    " A background event date (내일 출장이라) not tied to the silenced span uses start=ask.")
RULES['maum_0'] += (" 2026-11-04: reset_default object=saved when the saved values are meant, unclear when it could mean moving the bed."
    " saved needs words naming the stored values (저장/기억/기록) or a delete/reset action (지워/삭제/초기화/리셋); 기본/처음/원래/공장/설정/값 alone"
    " only name the state to return to, and regret about a change (괜히 바꿨나 봐) may be about moving the bed, so one named posture without those words is unclear."
    " All postures (purpose=all) are saved."
    " Adjust without a stated direction keeps direction=none; never infer up.")
# 2026-11-06 결정: 문장에 나온 날짜·요일은 이유를 말하는 부분에 있어도 그날의 알람·예약을 가리키면 칸에 넣는다(말한 값은 옮긴다).
# 일정 낱말(수업·공연 등)의 뜻으로 명령·값을 바꾸지 않는다. 실제 알람과 맞지 않으면 보드가 묻는다. R10(끄는 기간의 시작일)은 별개라 그대로 둔다.
RULES['maum_1'] += (" 2026-11-06: A date or weekday spoken anywhere in the utterance, including a reason clause (수요일 수업이 취소돼서 여섯 시 반 알람 지워),"
    " fills the target filter when it names the day of the alarm or occurrence (target_days=wed). Do not change the command or values by the meaning of the event noun."
    " The start of a silenced span (R10 start=ask) is a separate decision and is unchanged.")
RULES['maum_0'] += (" 2026-11-06: change_reserve that only changes the clock of an existing reservation inherits that reservation's spoken date"
    " (오늘 열 시 예약을 열한 시로 → date=today); an explicitly spoken new date replaces it (오늘 예약을 내일 열한 시로 → date=tomorrow).")
# 11/04 결정표 반영 규격의 판 이름(REVISION_STATUS.md와 같음). 79종 판(skip-merged-79-2026-11-03)으로 만든 묶음·설정은 이 규격과 맞지 않아 학습 코드가 멈춘다
REVISION = 'decisions-80-2026-11-04'
FUNC_DESC = build_descriptions(SPEC, ANSWER_VALUES, TYPE_HELP)
# 2026-11-09 결정: 새벽 = 0시~5시, 아침 = 6시~11시. 시각 없이 알람을 고를 때(target=none/all) "새벽 알람"은 dawn, "아침 알람"은 morning.
# 시각을 말하면("아침 일곱 시 알람") 지금처럼 am/pm. "오전"은 am(0시~11시) 그대로. 보드는 dawn=0~5시, morning=6~11시 알람만 고른다.
TARGET_AMPM_VALUES = ['am', 'pm', 'dawn', 'morning', 'none']
for _key, _fs in list(SPEC.items()):
    if any(n == 'target_ampm' for n, _, _ in _fs):
        replace_field(_key, 'target_ampm', 'existing alarm part of day: am/pm; dawn=00-05h and morning=06-11h only when no target clock is given; none', TARGET_AMPM_VALUES)
RULES['maum_1'] += (" 2026-11-09: 새벽 알람 (no clock) is target_ampm=dawn (00:00-05:59), 아침 알람 (no clock) is target_ampm=morning (06:00-11:59);"
    " 오전 알람 stays am. With a target clock use am/pm (아침 일곱 시 알람 → target=07:00,target_ampm=am).")
# 2026-11-09 결정: 저장값 되돌리기는 침대 이동과 상관없는 말이다. object(saved/unclear) 칸을 빼고 어디로 되돌릴지(to)를 둔다.
# to=factory 처음 값(기본값·공장값·출고값), to=previous 바로 전에 저장돼 있던 값(이전 값·직전 값·아까 저장한 값·바꾸기 전 값). 보드는 늘 한 번 묻는다.
SPEC['maum_0', 'reset_default'] = [f for f in SPEC['maum_0', 'reset_default'] if f[0] != 'object']
SPEC['maum_0', 'reset_default'].insert(1, ('to', 'factory=initial values; previous=the values saved just before the last change', ['factory', 'previous']))
RULES['maum_0'] += (" 2026-11-09: reset_default never means moving the bed; the object field is removed. to=factory for 처음/기본/공장/출고 values,"
    " to=previous for 이전 값/직전 값/아까 저장한 값/전에 저장된 값/바꾸기 전 값/지난번 값. 직전 자세로 돌려 (bed angles) stays undo.")
REVISION = 'decisions-80-2026-11-09'
FUNC_DESC = build_descriptions(SPEC, ANSWER_VALUES, TYPE_HELP)
# ── 2026-11-10 결정(14차, 설계 DESIGN_round14_fix.md 0장·0-2장) ─────────────────────────────
# R3: 각도를 숫자로 말하면(amount_type=target) 방향은 항상 none. R4: small(5도)·large(20도, 새 값)·none(10도).
# R7: tell_alarms에 알람 종류 칸. Q12: 숫자 두 개 각도 = set_angles. Q13: tell_angles에 자세 칸.
TYPE_HELP['angle'] = 'integer 0..90,max,small,large,none'
TYPE_HELP['set_angle'] = 'integer 0..90'
SPEC['maum_4', 'tell_alarms'] = SPEC['maum_4', 'tell_alarms'] + [('target_type', 'alarm type asked about; none if not the subject', list(_skip['target_type'][1]))]
SPEC['maum_4', 'tell_angles'] = [SPEC['maum_4', 'tell_angles'][0],
    ('purpose', 'saved posture whose angles are asked (read/tv/rest/sleep); none for the current bed angles', PURPOSE + ['none'])]
SPEC['maum_0', 'set_angles'] = [
    ('purpose', 'none: move the bed to these angles; read/tv/rest/sleep: change only that saved posture, the bed does not move', PURPOSE + ['none']),
    ('head', 'head angle', 'set_angle'), ('leg', 'leg angle', 'set_angle'),
    ('confirm', 'yes: numbers only, ask first; no: explicit request (해 줘, 바꿔 줘)', ['yes', 'no'])]
RULES['maum_0'] += (" 2026-11-10 (supersedes earlier direction/amount rules): Numeric target angles use direction=none; 0 and max are target."
    " Amount: 좀/조금/살짝/아주 조금만/쪼금/덜/좀 더 and spellings (쫌, 쬐끔, 살살) = small (5 degrees); 많이/확/아주 많이/꽤 많이/팍팍/상당히 많이/매우 많이 = large (20 degrees, delta);"
    " no amount word = none (10 degrees, up and down). An amount word counts when it modifies the movement or a bed part (머리, 다리, 등, 발: the bed sections),"
    " also in a current-state complaint (머리가 좀 높아 = down,small). It does not count when it modifies the body or discomfort (허리가 조금 아픈데 올려 줘 = none)."
    " The first clause decides. 덜 세워/덜 올라갔으면 = down,small. 너무 alone is not an amount."
    " Bed part words: 머리/등/등쪽/등판/등받이/헤드 = head; 다리/발/발쪽/발판/다리쪽/다리판 = leg."
    " Two spoken angles = set_angles: use the last two angles; a part word on an angle assigns it (다리 삼십 머리 이십 = head 20, leg 30), otherwise the first is head and the second leg;"
    " units 도 are optional; bare numbers use confirm=yes, 해 줘/바꿔 줘 use no; a posture name (독서 이십 삼십) sets that saved posture's purpose and the bed does not move."
    " One angle stays adjust. A current-action command with an unrelated time or number in a reason clause (열한 시에 택배가 와서 그런데 독서 자세로 해 줘) executes now; reserve only when the time is the time of that action."
    " 할래/하자 with a bed action (잠 자세 할래) is a request (no); an activity alone (책 좀 보자) stays a proposal (yes).")
RULES['maum_1'] += (" 2026-11-10: Values inside reasons, complaints or results fill no field unless they name the target itself, the day it happens (2026-11-06) or the wanted side."
    " Another event's clock or type never fills a field. A weekday with a one-time event (토요일 결혼식이라 일곱 시에 깨워) is that date once; weekday alone, 매주 or 마다 is weekly."
    " 지금부터 이틀 지나면 깨워 is date +2 with time asked, not an elapsed-time error. While a math alarm question is asked, 꺼/그만 울려 is off (the board answers that the problem must be solved).")
RULES['maum_4'] += (" 2026-11-10: tell_alarms target_type is the alarm type asked about (덧셈 알람 몇 시였지 = question); a type word only inside a reason is none."
    " tell_angles purpose names a saved posture (독서 각도 몇 도야 = read, 자는 각도 = sleep); a named part keeps part (독서 자세 다리는 몇 도야 = leg,read; 2026-11-10 Q19); asking never moves the bed (독서 각도 알려 줘 is tell_angles, not call).")
REVISION = 'decisions-81-2026-11-10'
FUNC_DESC = build_descriptions(SPEC, ANSWER_VALUES, TYPE_HELP)
# ── 2026-11-10 14차 결과 뒤 결정(15차, 설계 0-4절 Q15-Q23·Q24-Q26) ─────────────────────────────
# Q25: 반복 칸에서 once를 뺀다(반복 안 함 = none, 보드는 none과 once를 똑같이 한 번 울림)
replace_field(('maum_1', 'set'), 'repeat', 'weekly=repeat every week; none=rings once (not repeated)', ['weekly', 'none'])
RULES['maum_0'] += (" 2026-11-10 (supersedes 잘래/졸려=both flat): Sleep intent alone (잘래, 졸려, 잠 온다, 이제 자자) is call sleep, confirm=yes;"
    " a later sleep (더 놀다 잘 거야) is reserve sleep. An activity plus a posture name (드라마 보자 티비 자세) is call, confirm=no."
    " A two-angle reply to the bed's angle question (몇 도로 맞출까요 → 머리 삼십 다리 십이요) is set_angles, confirm=no.")
RULES['maum_1'] += (" 2026-11-10: 알람 취소해 = delete. change_level names the addition alarm with target_type=question when 덧셈/계산/문제 is said (the board picks addition alarms either way). repeat once is removed: a one-time alarm is repeat=none.")
REVISION = 'decisions-82-2026-11-10'
FUNC_DESC = build_descriptions(SPEC, ANSWER_VALUES, TYPE_HELP)
# ── 2026-11-11 보드 첫 대화 시험 뒤 결정(17차) ─────────────────────────────
# tell_listening: 듣고 있는지·켜져 있는지 묻는 말(보드: "네, 듣고 있어요. 편하게 말씀해 주세요." 뒤 8초 듣기).
# reserve_angles: 시각 + 두 각도 예약. reserve_adjust: 시각 + 한 부위 조절 예약(지금 조절과 같은 칸).
# change_reserve_purpose: 걸린 예약의 자세만 바꾸기(target=지금 예약된 자세, purpose=새 자세).
# set_angles: 자세 이름이 있으면 숫자 하나만 말해도 set_angles, 말하지 않은 쪽은 none(보드가 두 각도를 묻는다).
TYPE_HELP['set_angle_none'] = 'integer 0..90,none'
_time4 = [f for f in SPEC['maum_0', 'reserve'] if f[0] in ('date', 'ampm', 'time', 'time_type')]
_adj = [f for f in SPEC['maum_0', 'adjust'] if f[0] in ('part', 'direction', 'amount', 'amount_type')]
_conf = [f for f in SPEC['maum_0', 'reserve'] if f[0] == 'confirm']
SPEC['maum_0', 'set_angles'] = [SPEC['maum_0', 'set_angles'][0],
    ('head', 'head angle; none only with a preset name when the head angle is not said', 'set_angle_none'),
    ('leg', 'leg angle; none only with a preset name when the leg angle is not said', 'set_angle_none'), SPEC['maum_0', 'set_angles'][3]]
SPEC['maum_0', 'reserve_angles'] = _time4 + [('head', 'head angle at that time', 'set_angle'), ('leg', 'leg angle at that time', 'set_angle')] + _conf
SPEC['maum_0', 'reserve_adjust'] = _time4 + _adj + _conf
SPEC['maum_0', 'change_reserve_purpose'] = [('target', 'preset of the existing reservation as said; none if not said', ['read', 'tv', 'rest', 'sleep', 'flat', 'none']),
    ('purpose', 'new preset for the reservation', ['read', 'tv', 'rest', 'sleep', 'flat'])] + _conf
SPEC['maum_4', 'tell_listening'] = []
RULES['maum_0'] += (" 2026-11-11: A future time with two angles (삼십 분 뒤에 이십 삼십 해 줘, 열한 시에 머리 삼십 다리 이십으로) is reserve_angles, never set_angles now."
    " A future time with one part movement (한 시간 뒤에 머리 삼십 도 올려 줘, 한 시간 뒤에 다리 올려 줘) is reserve_adjust with the same part/direction/amount rules as adjust."
    " Changing only the posture of the existing reservation (휴식 자세 예약 독서 자세로 바꿔 줘) is change_reserve_purpose: target=the reserved preset as said, purpose=the new preset."
    " Two angles written together without a space (사십삼십 해 줘 = head 40, leg 30) follow the same rule as spaced angles; part words listed first in order (다리 머리 이십 삼십) assign the numbers in that order."
    " 상판/윗판 = head; 하판/아랫판 = leg."
    " Saving a preset with numbers (잠 자세를 머리 이십 다리 사십으로 저장해) is set_angles with that purpose; with one number the unsaid angle is none (독서 자세 삼십으로 저장해 = head 30, leg none).")
RULES['maum_4'] += (" 2026-11-11: Asking whether the bed hears or works (들려, 듣고 있어, 내 말 들리니, 켜져 있어, 작동해) is tell_listening."
    " Asking whether something else is heard (알람 들리니, 오리 들려) or a figurative hearing question is maum_3 unclear; a complaint about alarm volume stays app_only.")
REVISION = 'decisions-83-2026-11-11'
FUNC_DESC = build_descriptions(SPEC, ANSWER_VALUES, TYPE_HELP)
# ── 2026-11-12 17차 개발 오답의 애매한 정답 점검 뒤 결정(18차) ───────────────────
# tell_name: 침대 이름·정체를 묻는 말(보드: "저는 잘자요 침대예요". 이름은 보드 설정값이라 병원용은 "사과 침대"처럼 바뀐다. 모델은 이름을 내지 않는다).
# set_volume: 침대가 말하는 소리 크기를 말로 바꾸기. 알람 소리 크기는 지금처럼 app_only.
# 11/12 결정: 보드 말소리는 10단계. 칸 수(두 칸 올려)와 단계(삼 단계로 해)로도 말할 수 있어야 한다.
#   volume=up/down/max/min/set, step=칸 수(up/down: 1..9, 많이=large, 말 안 하면 none=한 칸) 또는 단계(set: 1..10). max/min은 step=none.
SPEC['maum_4', 'tell_name'] = []
_VSTEP = [str(i) for i in range(1, 11)] + ['large', 'none']
SPEC['maum_0', 'set_volume'] = [('volume', "the bed's speaking volume: up=louder, down=quieter, max=loudest, min=quietest, set=go to a level", ['up', 'down', 'max', 'min', 'set']),
                                ('step', "up/down: number of steps 1..9, large=a lot, none=not said (one step); set: the level 1..10; max/min: none", _VSTEP)]
RULES['maum_4'] += (" 2026-11-12: Asking the bed's own name or who it is (너 이름이 뭐야, 넌 누구야, 누구세요, 뭐라고 불러야 해) is tell_name; the board says the configured name, the model never outputs a name."
    " Asking what it can do (뭐 할 수 있어, 넌 뭐 하는 애야) stays tell_capabilities; the user's own name (내 이름이 뭐야), comments on the name (이름 예쁘네, 이름 누가 지었어) are General_Conversation; renaming the bed (이름 바꿔 줘) is maum_3 out_of_scope.")
RULES['maum_0'] += (" 2026-11-12: Changing how loud the bed speaks (목소리 키워 줘, 소리 줄여, 볼륨 최대로, 너무 시끄러워 작게 말해, 안 들려 크게 말해 줘) is set_volume with volume and step; no confirm field. The bed has 10 levels."
    " up/down: step is the spoken number of steps (한 칸 올려=1, 두 칸 낮춰=2, 세 단계 올려=3, up to 9); no number, 좀/쫌/조금/살짝/좀 더/조금 더, or a complaint alone (목소리 너무 커=down, 안 들려=up) is step=none (the board moves one step); 많이/훨씬/엄청/확/팍/왕창, 좀 많이/쫌 많이, 크게 크게/작게 작게 is step=large."
    " A level named with 로/으로 (삼 단계로 해, 볼륨 칠로 맞춰, 팔 단계로 올려 줘) is volume=set, step=that level 1..10, whatever verb follows; N 단계 올려 without 로 is N steps."
    " max/min (소리 최대로, 제일 작게 말해) use step=none; ten or more steps (열 칸 올려, 스무 칸 내려) are max/min."
    " A level outside 1..10 (영 단계, 십이 단계로, 볼륨 오십으로), a percent, half or double (반으로, 칠십 퍼센트, 두 배로) is maum_3 out_of_scope."
    " A sentence naming the alarm sound (알람, 벨소리, 모닝콜 소리 키워 줘) stays maum_3 app_only; explicitly asking to do it in the app stays app_only; other devices (티비 소리 줄여) are out_of_scope; volume without a direction (볼륨 부탁해) is maum_3 unclear; muting (음소거, 말하지 마) and changing the voice itself (남자 목소리로) are out_of_scope.")
REVISION = 'decisions-84-2026-11-12'
FUNC_DESC = build_descriptions(SPEC, ANSWER_VALUES, TYPE_HELP)
# ── 2026-11-13~14 결정(20차와 다음 차수, 규칙표 RULE_TABLE_1111.md 11절 11-1~11-13) ───────────────────
# 칸과 허용 값은 그대로이고 정답 기준만 바뀐다. 동작 91종 그대로.
RULES['maum_0'] += (" 2026-11-13: Saying one will sleep later, including 골아떨어질게 and 기절할게, is reserve purpose=sleep, confirm=yes, not flat."
    " A posture reservation on a day 24 hours or more away (다음 주 수요일, 하루하고도 세 시간 뒤) is maum_3 reservation_time_exceeded."
    " Moving a reservation 'booked N later, make it M later' (삼십 분 뒤로 잡은 예약 한 시간 뒤로) is change_reserve time=M, time_type=relative; never subtract, the board recomputes. Only an amount to shift (삼십 분 더 미뤄) stays time=amount, later/earlier."
    " 2026-11-14: Lowering both parts without a degree word (머리랑 다리 낮춰) is adjust part=both, direction=down, amount=none, amount_type=none (10 degrees)."
    " If 다, 둘 다, 전부, 싹, 몽땅 or 모두 follows both parts (머리랑 다리 둘 다 내려, 머리랑 다리 전부 낮춰) it is part=both, direction=none, amount=0, amount_type=target.")
RULES['maum_1'] += (" 2026-11-13: An alarm word (알람, 울리다, 깨우다, 모닝콜) is required for maum_1 when nothing else names the alarm; without it, 이번만 건너뛰어, 마지막 거 지워, 삼십 분 미뤄 줘 are maum_2 request."
    " 삼십 분 일찍 울리게 해 줘 has the alarm word 울리다 and is change_time earlier."
    " A weekday attached right before 알람 (목요일 새벽 알람 건너뛰고 싶어) is target_days; a separated weekday (이번 목요일엔 알람 건너뛰어) is date."
    " Not needing the alarm for one day or one time (내일은 알람 없었으면) is skip, confirm=yes, not delete."
    " 영영, 아예 or 더는 with not ringing or not needing (영영 안 울렸으면, 더는 안 울려도 될 것 같아) is delete; off only for 당분간, 한동안, 요즘 or 꺼 둬.")
RULES['maum_2'] += (" 2026-11-13: After any board question, 별로야 or 그건 별로네 is no; an unprompted 이 자세 별로야 stays bad. 2026-11-14: If 별로 comes with a discomfort word (불편해, 뻐근해, 배겨, 아파, 안 편해), bad wins even after a board question."
    " After a yes/no change question, 그대로요 or 원래 거 유지해 주세요 is no, not reference keep. The board does not ask whether to also change alarm type, level or time."
    " 2026-11-14: Order words win over a spoken number: 맨 위, 최상단, 맨 앞 = index_1; 맨 아래, 최하단, 맨 끝, 마지막 = last (맨 아래 네 번째 거 = last)."
    " Counting from a place (맨 위에서 다섯 번째, 맨 앞에서 세 번째) keeps the number.")
RULES['General_Conversation'] += (" 2026-11-13: Saying one will fall asleep on one's own (알아서 잘게, 스스로 잘게, 혼자 잘게, 내 힘으로 잘게, 혼자 힘으로 잘게, 자연스럽게 잘게) is General_Conversation even with 좀 더 있다 or 이따. 그냥 is not special (그냥 잘게 = call sleep, confirm=yes)."
    " 2026-11-14: A request buried between two or more unrelated chunks of talk stays General_Conversation (8-5).")
RULES['maum_0'] += (" 2026-11-14 (20차 최종 시험 뒤): While the bed is moving, a new request is still that request (call, adjust, bad, cancel_reserve, reserve and so on); cancel_target_move is only for explicitly cancelling the move in progress."
    " While moving, going back to the immediately previous angle (직전 각도로 되돌려) or 그거 취소해 is cancel_target_move; naming another destination (마지막에 불렀던 자세, 공장 기본) is undo."
    " Lead-in words such as 이번에는, 오늘은, 이제 are not scope or date.")
RULES['maum_1'] += (" 2026-11-14: Talking about waking (늦잠 자도 돼, 안 일어나도 돼, 일찍 안 깨도 돼) counts as naming the alarm (내일 늦잠 자도 되는 날이야 = skip, date=tomorrow, yes)."
    " Scope once is only for explicit 이번만, 오늘만, 이번 한 번만; a lead-in 이번에는 is scope=none.")
RULES['maum_2'] += " 2026-11-14: An alarm word plus a date means the alarms ringing that day even with 그거 or 아까 그거 (아까 그거 이번 금요일은 안 울려도 되니까 넘겨 = maum_1 skip, target=none, date=fri; weekly Friday alarms are included). Only 그거 without a date (아까 그거 이번만 넘겨) stays request skip."
REVISION = 'decisions-85-2026-11-14'
FUNC_DESC = build_descriptions(SPEC, ANSWER_VALUES, TYPE_HELP)
# ── 2026-11-14 결정(21차, 규칙표 RULE_TABLE_1111.md 11-17부터 11-23까지) ───────────────────
# 칸과 허용 값은 그대로이고 정답 기준과 입력 꼴만 바뀐다. 동작 91종 그대로.
# B4: 입력에 [앞 대답] 칸을 더한다: "[상태] … [앞 질문] … [앞 대답] … [말] …"(비면 없음). 출력 꼴은 그대로라 check.py는 바뀌지 않는다.
RULES['maum_2'] += (" 2026-11-14 (B1, B2): After a board yes/no question, a whole utterance of one syllable 음, 엉, 으, 응, 어, 웅 or 허 is type=yes,value=none."
    " Only the whole utterance: 음 글쎄 stays wait; a following refusal, value or new command keeps that content (음 아니야 = no)."
    " Without a previous question, after a value question or after an either-or question it is not yes."
    " After a yes/no proposal 그대로요, 원래 거 유지해 주세요 is no (11-3), while 이대로 확정해 줘 accepts the proposal (yes); 그대로 둬 without a question or while moving stays reference keep.")
RULES['maum_1'] += (" 2026-11-14 (B3): When [앞 대답] says an alarm was just set (…알람으로 맞췄어요) and the user corrects it (사십 분이 아니라 사 분), it is change_time of that alarm:"
    " target=the just-set clock, target_ampm and ampm from [앞 대답], time=the new clock, time_type=absolute, scope=none; never a second set."
    " If [앞 질문] is still confirming the clock (오전 아홉 시 사십 분인가요?), 사 분 is a time reply (am_09:04); after a duration question it is duration."
    " 2026-11-14: 울리다, 깨우다, 일어나다, 늦잠 and 깨다 are alarm words: 그거 이십 분만 늦게 울리게 해 줘 is change_time target=none, time=00:20, later, not request; only with no alarm word is it maum_2 request."
    " 2026-11-14 (B5, supersedes 'only when that kind is the target'): When the utterance names the current kind of the alarm being changed, target_type is always filled, even inside a complaint"
    " (밤 열 시 알람이 덧셈이라 번거롭네 일반으로 = change_type target=10:00, target_ampm=pm, target_type=question, type=basic; never 22:00 with pm)."
    " A new kind is type; another alarm's kind or an unrelated addition (숙제) fills nothing.")
RULES['maum_2'] += (" 2026-11-14 (B4): [앞 대답] is the board's last reply actually spoken to the user, not a question (that is [앞 질문]) and not a wake-word reply (띠링, 네 사과 침대예요), which is skipped."
    " Follow-ups (그럼 모레에 맞춰, 그거 말고 여덟 시로) carry over only values present in [앞 대답] (이미 내일 오전 아홉 시 사 분 알람이 맞춰져 있어요 + 그럼 모레에 맞춰 = set date=+2, am, 09:04)."
    " If [앞 대답] leaves two or more possible targets, ask: maum_2 request or target=none. An unrelated new command ignores [앞 대답]."
    " The board keeps the 2026-11-11 rule of not listening after a non-question reply; follow-ups come after the wake word, and [앞 대답] skips the wake-word exchange.")
REVISION = 'decisions-88-2026-11-15'
FUNC_DESC = build_descriptions(SPEC, ANSWER_VALUES, TYPE_HELP)
# ── 2026-11-23 결정(23차): 숫자 두 개 + 올려·내려에서 "로" 없음 = 각각 그만큼 더(amount_type=up/down), "로" 붙음 = 그 각도로(target) ─────
# 11/17 보드 시험: "머리 십 도 다리 십 도 올려"를 10도·10도로 맞춰 버림(뜻은 각각 10도 더). 숫자 하나일 때(adjust amount_type)와 같은 기준을 두 각도에도 쓴다.
_sa = SPEC['maum_0', 'set_angles']
SPEC['maum_0', 'set_angles'] = _sa[:3] + [('amount_type', 'target: set the bed (or the named preset) to these angles (로/으로, 맞춰, 해 줘, 바꿔 줘, bare numbers); up/down: raise or lower each part by that many degrees (올려·세워·높여 = up, 내려·눕혀·낮춰 = down, without 로)', ['target', 'up', 'down'])] + _sa[3:]
RULES['maum_0'] += (" 2026-11-23: set_angles amount_type: two angles with 올려/내려 (or 세워/눕혀/낮춰/높여) and no 로/으로 on the angles mean each part moves by that amount (머리 십 도 다리 십 도 올려 = head 10, leg 10, up; 머리 오 도 다리 오 도 내려 = 5, 5, down);"
    " with 로/으로, 맞춰, 해 줘, 바꿔 줘 or bare numbers it is the target angles (머리 삼십 도 다리 이십 도로 올려 = 30, 20, target). A preset name (독서 이십 삼십) is always target."
    " The rule for one angle (adjust amount_type) is unchanged.")
RULES['maum_2'] += (" 2026-11-23: With no board question and no content in [앞 대답] (right after the wake word), a bare dismissal (됐어, 아 됐어, 됐다, 관둬, 그냥 둬, 두자, 아니야, 아니다, 괜찮아, 괜찮아 됐어 and polite forms 됐어요, 아니에요, 괜찮아요, 그냥 두세요) is type=cancel."
    " After a yes/no question 아니야 stays no and 됐어 stays cancel; while moving, 됐어/그만 stays the stop rule.")
RULES['maum_1'] += (" 2026-11-23: Naming a new kind together with a level (두 자리 덧셈 알람으로 바꿔 줘, 한 자리 문제 알람으로 해 줘) is change_type type=question (the board sets the level from 한/두 자리);"
    " a level alone for an existing addition alarm (알람 문제 두 자리로 내) stays change_level.")
REVISION = 'decisions-89-2026-11-23'
FUNC_DESC = build_descriptions(SPEC, ANSWER_VALUES, TYPE_HELP)
# ── 2026-11-23 오후 결정(23차 둘째): 간격 알람 종류, 유지·아니요·취소 통일, 높이·불편 구분, 요청·바람 우선순위, 허리 = 머리 ─────
# 11/23 바로잡음: 기본 알람(basic)이 10초 울리고 5초 쉬는 알람(쉬는 동안 말로 끔). 쉬지 않고 계속 울리는 알람은 새 종류 continuous(버튼 있는 침대만, 버튼 없는 침대는 보드가 거절).
for _k, _fs in list(SPEC.items()):
    SPEC[_k] = [(f[0], f[1], [v for v in f[2] if v != 'none'] + ['continuous', 'none']) if len(f) > 2 and isinstance(f[2], list) and 'leave_bed' in f[2] and 'continuous' not in f[2] else f for f in _fs]
RULES['maum_1'] += (" 2026-11-23 (2): basic is the default alarm that rings 10 s and pauses 5 s (turned off by voice in the pause): 텀 있는 알람, 오 초 쉬는 알람, 약간·좀 쉬는 알람, 중간중간만 울리는 알람, 쉬었다 울리는 알람, 말로·대화로 끄는 알람 are basic."
    " type=continuous is the alarm that rings without pause until the bed button is pressed: 텀 없는 알람, 계속 울리는 알람, 쉬지 않고 울리는 알람, 노래가 계속 나오는 알람, 소리 계속 나는 알람, 끊기지 않는 알람, 버튼으로 끄는 알람. The board allows it only on a bed with a button and refuses it otherwise."
    " Naming an easy/hard addition alarm (쉬운 덧셈 알람으로 = one, 어려운 문제 알람으로 = two) is change_type type=question; the board sets the level and, if the alarm is already an addition alarm, only the level changes."
    " An alarm time without a date means today (date=none); the board refuses a time already past today instead of moving it to tomorrow.")
RULES['maum_2'] += (" 2026-11-23 (2): reference keep only stops a moving bed. After a yes/no question a decline (그대로 둬, 괜찮아요, 아니야 됐어) is no, except while the bed is moving, where 그대로 둬 stops it (keep)."
    " Every other declining or leave-as-is utterance that changes nothing (그대로 둘게 or 안 바꿀래 after a value question such as 몇 시로 바꿀까요, 됐어 after an information reply, 그냥 불러 봤어, 괜찮아요 고마워요, bare 아니요 with no question) is type=cancel."
    " Body-feeling words (불편해, 쑤셔, 결려, 뻐근해, 아파, 힘들어) about any body part are bad when no request or wish is said.")
RULES['maum_0'] += (" 2026-11-23 (2): 허리 (허리 쪽, 허리 판, 허리 받침) is another word for the head section (part=head), like 등판 and 상판; 허리 펴 / 허리 평평하게 flattens the bed (both, 0, target)."
    " A height remark about a section (높아, 낮아, 꺼져 있어, 너무 서 있어) is adjust in the opposite direction with confirm=yes; an unknown section (좌판, 가운데, 중간, 엉덩이, 궁둥이, 골반, 복숭아뼈) is part=none so the board asks which part."
    " Priority inside one utterance: request (해 줘, ~할래, ~하면 돼) > wish (싶어) > discomfort (bad); within the same level the action right before the final verb wins (허리 펴고 자고 싶어 = call sleep yes; 자고 싶은데 허리 펴 줘 = both 0 target no; 잘래 허리 피고 싶어 = call sleep no).")
REVISION = 'decisions-91-2026-11-23'
FUNC_DESC = build_descriptions(SPEC, ANSWER_VALUES, TYPE_HELP)
# ── 2026-11-23 밤 결정(24차): 자세 예약 명령 셋(reserve·change_reserve·change_reserve_purpose)을 reserve 하나로 합침 ─────
# 예약은 하나만 걸린다. 모델은 말한 값만 적고, 보드가 예약이 있으면 말한 값만 바꾸고(앞당겨·늦춰는 있던 시각에서) 없으면 새로 만들며 빠진 값은 되묻는다.
_r = {f[0]: f for f in SPEC['maum_0', 'reserve']}
SPEC['maum_0', 'reserve'] = [
    ('purpose', 'preset said for the reservation (the new one when changing); none if not said', ['read', 'tv', 'rest', 'sleep', 'flat', 'none']),
    _r['date'], _r['ampm'],
    ('time', 'as heard HH:MM, none; relative = from now; earlier/later = how much to move the existing reservation', 'time'),
    ('time_type', 'absolute, relative (from now), earlier/later (move the existing reservation), none', ['absolute', 'relative', 'earlier', 'later', 'none']),
    _r['confirm']]
SPEC.pop(('maum_0', 'change_reserve'), None)
SPEC.pop(('maum_0', 'change_reserve_purpose'), None)
RULES['maum_0'] += (" 2026-11-23 (24차): Posture reservation is one command, reserve. Only one reservation exists: the board creates it when none exists and otherwise changes only the said values."
    " Write only what is said: 티비 자세 예약을 오후 열 시로 해 줘 = reserve tv, pm, 10:00, absolute; 예약 삼십 분 늦춰 = reserve none, 00:30, later; 예약 십 분 앞당겨 = earlier;"
    " 휴식 자세 예약 독서 자세로 바꿔 줘 = reserve read (the old preset is not written); 예약 토요일로 옮겨 = reserve date=sat, time none. Request = confirm no, wish = confirm yes. Every earlier rule that says change_reserve or change_reserve_purpose now means reserve with only the said values."
    " A future movement said as '~하는 건 N분 뒤였으면' (양쪽을 싹 올리는 건 십육 분 뒤였으면) is the matching reservation command (reserve_adjust both max target, 00:16 relative, yes), whatever the bed is doing now.")
RULES['maum_0'] += (" 2026-11-23 (24차): A height word (높·낮·꺼져·떠 있·서 있) about a bed section or body part asks to move that part the opposite way (adjust confirm=yes) whether it is stated, asked (높은 건가) or guessed (높은 것 같아, 떠 있는 듯);"
    " with a feeling word as well (이상한데 높은 건가) the height word decides; with another request (높은 것 같은데 멈춰, 몇 도야) the request decides; feeling words alone (이상해, 묘해, 불편해, 별로야) are maum_2 bad."
    " Height of something that is not a bed section (베개가 높아, 열이 높아, 혈압이 낮네) is never adjust. A loud-voice complaint (너무 커서 귀가 울려, 쩌렁쩌렁해) is set_volume down at once."
    " When small (좀·조금·살짝·쫌) and large (많이·훨씬·엄청·확·팍·왕창) both modify the movement amount, large wins (다리 좀 더 높게 해 줘 많이 = large); 많이 inside a reason (오늘 많이 걸었거든) is not an amount.")
RULES['maum_1'] += (" 2026-11-23 (24차): '울릴 시각은, 일어날 시간은, 눈 뜰 시간은 N시로 해' names no existing alarm, so it is a new alarm (set); 'N시 알람은 M시로 해' names one, so it is change_time."
    " 아침 알람, 아침에 울리는 알람, 아침에 깨울 때 내는 문제 select target_ampm=morning."
    " A weekday alone (금요일 알람, 금요일 하루 울릴 알람) is days=that weekday; 이번 주·다음 주 + weekday is date.")
RULES['maum_4'] += (" 2026-11-23 (24차): 부르면 대답해, 이 소리 들려, 내 말 들려 = tell_listening; 뭐라고 불러야 대답해, 이름이 뭐야 = tell_name; 뭐 할 수 있어, 도움말 = tell_capabilities."
    " Asking why the bed just did something (왜 방금 그렇게 했니, 조금 전 동작은 왜 한 거예요) is tell_reason; wondering about oneself (내가 왜 이렇게 된 건지 궁금해) is General_Conversation.")
REVISION = 'decisions-92-2026-11-23'
FUNC_DESC = build_descriptions(SPEC, ANSWER_VALUES, TYPE_HELP)
# ── 2026-11-24 결정(24차 경계 12·13) ─────────────────────────────
# 12: set_angles 방향 칸을 머리·다리 따로(head_type·leg_type). "머리 올리고 다리 내려" = 한 번에. 숫자 없으면 none(보드 기본 10도), 양 말은 adjust와 같게(small 5도·large 20도).
# 13: 한 말에 종류가 다른 일이 둘이면 maum_3 reason=one_at_a_time(보드: "한 번에 한 가지 일만 말씀해 주세요"). 의도 88.
TYPE_HELP['set_angle_move'] = 'integer 0..90,max,small,large,none'
_sa = {f[0]: f for f in SPEC['maum_0', 'set_angles']}
_mv = ('target: to this angle (로/으로, 맞춰, 해 줘, bare number, 다/끝까지); up: raise by this amount (올려·세워·높여·더해); down: lower by this amount (내려·눕혀·낮춰·빼)', ['target', 'up', 'down'])
SPEC['maum_0', 'set_angles'] = [_sa['purpose'],
    ('head', 'head angle or amount; none = not said (with up/down: the board moves 10 degrees; with target: only with a preset name)', 'set_angle_move'),
    ('leg', 'leg angle or amount; none = not said (with up/down: the board moves 10 degrees; with target: only with a preset name)', 'set_angle_move'),
    ('head_type', 'head ' + _mv[0], _mv[1]), ('leg_type', 'leg ' + _mv[0], _mv[1]), _sa['confirm']]
_m3 = SPEC['maum_3', None][0]
SPEC['maum_3', None] = [(_m3[0], _m3[1] + ', one_at_a_time(종류가 다른 일 둘 이상을 한 번에 말함)', [v for v in _m3[2]] + ['one_at_a_time'])]
RULES['maum_0'] += (" 2026-11-24 (24차): set_angles has a direction per part (head_type, leg_type: target/up/down) instead of one amount_type."
    " Different directions in one utterance move both at once: 머리 올리고 다리 내려 = head none up, leg none down (the board moves 10 degrees each); 머리 십 도 올리고 다리 오 도 내려 = 10 up, 5 down;"
    " 머리 좀 올리고 다리 많이 내려 = small up, large down; 머리 삼십 도로 하고 다리는 올려 = 30 target, none up; 머리 끝까지 올리고 다리 다 내려 = max target, 0 target."
    " Two angles with one shared verb keep the 11-23 rule on both parts (머리 십 도 다리 십 도 올려 = 10 up, 10 up; 머리 삼십 도 다리 이십 도로 = target, target)."
    " The same direction on both parts without different amounts or numbers stays adjust part=both (머리랑 다리 올려, 머리 올리고 다리도 올려).")
RULES['maum_3'] += (" 2026-11-24 (24차): One utterance asking for two or more jobs of different kinds is reason=one_at_a_time, whether each is a request, a wish, a complaint or verbless."
    " Kinds: bed movement (call, adjust, set_angles, undo, stop), alarm (set, off, delay, skip, type, time and other alarm commands), posture reservation (reserve, cancel_reserve, reserve_adjust, reserve_angles, reserve_undo),"
    " posture saving (set_default, reset_default), speaking volume (set_volume). 알람 끄고 휴식 자세였으면, 머리 올리고 알람 일곱 시에 맞춰 줘, 소리 줄이고 다리 내려 = one_at_a_time."
    " Two jobs of the same kind follow the priority rule (request > wish > discomfort, then the action right before the final verb); head and leg in different directions are one set_angles."
    " A reason, a past fact or a time that only explains the job is not a second job (알람 끄고 나서 자려고 하니까 잠 자세로 해 줘 = call sleep)."
    " A question (maum_4) also counts as one job: 지금 몇 도야 그리고 머리 올려 줘, 예약 뭐 있는지 알려 주고 평평하게 해 줘 = one_at_a_time; a height remark with a question (높은 것 같은데 몇 도야) stays the question.")
RULES['maum_0'] += (" 2026-11-24 (24차): If one part is a request and the other only a wish (발 쪽 십칠 도 높여 주세요 등판 내리고 싶어), the priority rule keeps only the request (adjust leg 17 up, no); set_angles with two directions is only for two requests or two wishes.")
RULES['maum_1'] += (" 2026-11-24 (24차): While the alarm is ringing only delay and off are accepted: an utterance with delay or off is that alarm command even with another kind of job (십사 분 뒤에 다시 깨워 줄래 그래도 책 보는 자세면 좋겠는걸 = delay_active 00:14), never one_at_a_time.")
RULES['maum_2'] += (" 2026-11-24 (24차): While the bed is moving, a stop word (멈춰, 그만, 스톱) wins over another kind of job in the same utterance (일단 멈추고 알람 꺼 줘 = reference keep), never one_at_a_time.")
REVISION = 'decisions-93-2026-11-24'
FUNC_DESC = build_descriptions(SPEC, ANSWER_VALUES, TYPE_HELP)
