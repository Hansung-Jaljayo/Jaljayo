"""v0.7: 2026-10-19 decisions. Same seven custom tokens; no board implementation."""
from copy import deepcopy
from . import legacy_spec as old
VERSION = 'v0.8'
REVISION = 'action-response-81-2026-10-26d'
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
RULES['maum_2'] += " Explicit duration reply uses duration: HH:MM for hours/minutes, days_N for an explicit number of days (weeks convert to days). From-now reply relative_time keeps HH:MM. No clock AM/PM on durations. Explicit all selection uses selection=all. Difficulty selections use maum_1 change_level, including short replies. Unfinished hesitation without a request/value uses wait; it is not yes or unclear. Composite alarm-target replies use select_alarm. A context-referential change request for an unnamed prior thing uses request; established alarm-delay intent still uses change_time. Do not relabel solely because the alarm noun is absent; preserve operation, explicit all, skip date and shift duration, never infer alarm/posture. For request skip the board asks confirmation before skipping; no action until domain and target are resolved."
RULES['maum_0'] += " Consent is separate from intent and missing slots: every posture call/adjust/undo/reserve/change_reserve/set_default/cancel_reserve has confirm=yes/no. Direct movement/angle/posture/reservation/storage/cancellation requests use no; indirect wishes, activities, sleepiness, complaints or inferred preferences use yes. Bare activity nouns (book/TV/rest) are not explicit movement requests: propose with yes; explicit posture/mode calls are direct, but merely naming a posture inside a wish or preference does not make it direct; judge the whole request. Short numerical angle requests and imperatives are direct only when the whole utterance is a request; wishes/preferences remain confirm=yes even with numbers or max. Direction inferred via context_up always requires confirm=yes; unresolved direct requests ask for direction rather than guessing. Explicit action wins over background intent (sleepy plus lower head = direct head lowering). For yes, resolve required slots then ask about the concrete action; slot answers are not consent. No movement, reservation change, stored-purpose change or undo-history mutation before consent. Stop immediately for reference keep without consent. Preserve the intended posture/angle mapping; unclear utterances remain unclear, not guessed proposals. Future activity/sleep intent requires consent before scheduling, not a second consent at execution time."
RULES['maum_2'] += " Accepting a prior proposal, including 그걸로 해 줘/그거 좋겠다, uses type=yes,value=none. The board binds yes to the live unambiguous question: consent executes a proposed action, a proposed slot value fills that slot and continues required checks. Missing, stale, or ambiguous proposal means clarify, never execute by guessing. Explicit values and ordinal replies keep their own types. Keeping current configuration uses reference=keep, including 이대로 둬; explicit movement stop/prohibition also uses reference keep. reference keep never offers storage."
# Current-work interruption is semantic, not an exact phrase allowlist.
RULES['maum_2'] += " Ending or declining the current proposal/activity uses type=cancel,value=none. Do not split refusal versus interruption by wording or hidden state. Standalone content rejection uses type=no; board closes the pending question silently. Explicit corrected requests retain their action with confirm=yes. The board binds cancel to the current interaction: dismiss a pending proposal, otherwise stop its active work/guidance; For current-interaction termination (type=cancel), no live context means silent no-op. An underspecified cancellation request for a referent instead uses command=request, operation=cancel, target=none, date=none, time=none; if no unambiguous live referent exists, ask what to cancel without changing anything. If it refers to a pending proposal, dismiss only that proposal. Never infer deletion or skipping from cancellation alone. Never stop unrelated concurrent work or erase saved settings/future reservations. Explicit movement stops and named reservation cancellation/deletion keep their commands. Same utterance, same model output; execution context belongs to the board."

RULES['maum_0'] += " Resetting/deleting saved posture settings means reset_default, not saving current angles or moving the bed. Explicit all/every saved posture uses purpose=all; plural alone does not imply all. All restores every purpose to product defaults without moving the bed; direct all requests do not ask which purpose or repeat consent, while confirm=yes requires consent. Preserve an explicitly named purpose; otherwise purpose=none and ask which preset to restore to product defaults, regardless of history. Direct reset requests use confirm=no; proposals yes. Cancelling a target-posture setup uses cancel_target_move, not general undo or reservation cancellation. Emit this intent independently of hidden history. Board retains the latest explicit target move identity and its pre-move angles; intervening adjustments do not invalidate it. A new target move replaces it. Missing history or an explicitly mismatched target means unsupported without movement. Preserve spoken target_angle and target_purpose for matching, never infer them from hidden history."

RULES['maum_0'] += " Reservation cancellation changes only the selected future reservation, even while the bed is moving; do not halt current motion. Reference keep stops/holds current motion and dismisses a pending proposal, never a future reservation. Already stationary means keep still, not unsupported. Explicit replacement requests after rejection words keep the replacement action with confirm=yes."

# Decisions confirmed on 2026-10-24. No new output tokens or reasons.
RULES['maum_0'] += " Numeric target angles override the spoken direction for execution, including up+target zero and same+numeric target. Preserve the stated direction in output. Zero delta is invalid. max means the end in the stated/context-resolved direction: down+max is valid. Directionless maximum requests such as 머리 최대로 use same. Direct continuation requests (좀 더, 더 가) use same,confirm=no; wishes use same,confirm=yes. small is a five-degree delta; a bare 더 keeps amount=none and the board uses ten degrees. During movement continuation is based on the previous commanded target, not an intermediate measured angle. No valid unambiguous adjustment history means unsupported and no movement. Directional complaints (too reclined/sagged versus too raised) imply up versus down,small,delta,confirm=yes; preserve named part, otherwise none. Discomfort without a directional clue uses maum_2 bad. Numeric/max wishes still require confirm=yes; direct 야 최대한 uses same,confirm=no. Halt stops/holds current movement and dismisses a pending proposal, never cancels a future reservation."
RULES['maum_1'] += " Explicit 매주 without weekday uses repeat=weekly,days=none; the board asks for the weekday. Interpret time expressions conditionally: 밤 열두 시 is am 12:00, not pm."
RULES['maum_2'] += " Standalone 이십일 or 이십일이요 is number,value=21. Explicit calendar-date context such as 이십일까지 꺼 is out_of_scope because numeric calendar dates are unsupported. Preserve request operation=cancel,target=all when explicitly stated; the board resolves the referent without guessing. Lack of a direction in discomfort alone means bad, not guessed adjustment."

# Team response decisions, 2026-10-24.
RULES['maum_2'] += " 모르겠어 without a concrete request/value uses type=unclear,value=none: no value is chosen. Board says 천천히 생각하셔도 돼요. 정하시면 말씀해 주세요. and waits until the current response deadline. Named posture selection/correction without an explicit action, e.g. 독서 말고 휴식 자세로, uses type=purpose,value=rest; do not guess call versus storage. Explicit movement or storage verbs retain their commands. The board binds purpose to the live compatible question; without one ask whether to move, never move automatically. Silence is not a model utterance: after the configured response timeout close only the current conversation."
RULES['maum_0'] += " A reservation change specifying a new date/day period but no clock, without 날짜만 or another explicit clock-preservation cue, preserves date and ampm with time=none,time_type=none; ask for the missing clock before changing anything. A scheduled return uses reserve_undo with destination and timing; resolve and snapshot the selected destination when accepting the reservation, not at execution. Never silently substitute flat except the specified saved-without-history fallback."

RULES['maum_0'] += " Bare 잠 예약 refers to sleeping activity (flat); explicit 잠 자세/수면 자세 reservation refers to sleep preset. 쭉 내려 without a named part means both,down,0,target,confirm=no; preserve named part when present."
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
# 2026-10-26 7차 결정. 학습 자료는 expressions/round7_decisions_1026.py·round7_additions_1026.py로 맞춘다.
replace_field(('maum_1','disable'),'start','start date as spoken: today/tomorrow/+2/days_N up to 60/weekday/next_weekday; 주말부터=sat, 다음 주부터=next_mon; none if not said','alarm_date')
RULES['maum_0'] += " 2026-10-26: Stopping, holding still, movement prohibition and keeping the current shape (멈춰, 움직이지 마, 그대로 둬, 여기서 더 바꾸지 마) all use maum_2 reference keep; halt is removed from SPEC; old datasets retain their own frozen schema. 덜 (덜 올라갔으면, 덜 세워) is small,delta. A downward limit (끝까지 내려, 맨 아래까지, 끝까지 눕혀) is always 0,target; max is only for up or unspecified direction. An activity while resting picks that activity's preset (책 보면서 쉬고 싶어=read, 영상/티비 보면서=tv); plain resting or other activities=rest. There is only one posture reservation: 하나만/두 개/여러 개/다/전부/모두 취소 and dated cancellations all cancel it with purpose=none. A spoken posture name is kept as purpose (티비 자세 예약 취소=tv); the board cancels only when it matches the reservation, otherwise it says which posture is reserved."
RULES['maum_1'] += " 2026-10-26: Disable is used only when a start, a number of days or an end date is stated; 잠깐/당분간/한동안/며칠/일단/나중에 켤게 without them is off. Disable start accepts alarm dates (today, tomorrow, +2, days_N up to 60, weekday, next_weekday); 주말부터=sat, 다음 주부터=next_mon, 주말까지/이번 주까지=until sun; weeks convert to days; months and years are out_of_scope. Enable never creates an alarm (create=no): 켜 targets an existing alarm. Any 덧셈/계산/문제 wording in change_level fills target_type=question; a named existing kind (소리/덧셈/침대에서 나와야) fills target_type in every alarm command. A deadline (내일 아홉 시까지 가야 해, 일곱 시까지는 깨야 돼) is not the alarm clock: keep the spoken date, time none, confirm=yes. Time-of-day words that describe an event or background (아침 회의, 새벽 배송, 저녁 먹고) are not am/pm."
RULES['maum_2'] += " 2026-10-26: 그대로/이대로/현재대로 replies are reference keep even after 응; 말한 그대로/그거 그대로 refer to the proposal and stay yes."
RULES['maum_3'] += " 2026-10-26: Changing the alarm ringtone is app_only."
RULES["maum_2"] += " Positive approval/comfort including 좋아, 좋아아, 딱 좋아, 이 정도가 좋아 is yes,none; good is removed. The board resolves live confirmation versus recent adjustment satisfaction. Never propose saving from positivity. Bare posture names including repetitions and polite endings use purpose; activity wishes retain call yes. Bare 아니라니까/아니라고 reject content (no); explicit ending keeps cancel."

# Round7: halt has been migrated in both development and evaluation.
SPEC.pop(('maum_0', 'halt'), None)

# Definitions come directly from schema. Device timers and spoken responses stay in docs.
TYPE_HELP = {'time':'HH:MM 00:00..23:59 or 24:00, none','date':'today,tomorrow,+2,mon..sun,next_mon..next_sun,none','skip_date':'date or this_weekend','days':'none,daily,weekdays,weekend or ordered unique mon..sun joined by +','angle':'integer 0..90,max,small,none','target_angle':'integer 0..90 or none','target':'HH:MM,all,none','period':'integer 1..60 or none','answer':'value depends on type'}
TYPE_HELP.update({'alarm_date':'today,tomorrow,+2,days_N (N>=3),weekday,next_weekday,none','alarm_skip_date':'alarm_date or this_weekend','order':'index_N (N>=1),last,none'})
FUNC_DESC = {}
for tok in RULES:
    lines=[RULES[tok], 'Use exactly these ordered fields. Missing values are none unless explicitly specified. Numeric time retains spoken hour; am/pm hours 1..12. Bare midnight=am 12:00; 오늘 자정 as a scheduled future clock=today,24:00,ampm=none (end of today). Noon=pm 12:00.']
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
RULES['maum_2'] += " select_alarm requires an explicit existing-reference marker, order/all, or composite date/day-period filters without a clock. Polite endings alone never turn set into select_alarm. Hidden previous questions do not change model gold; the board routes shorthand set values to pending target selection. Explicit new requests remain new requests."
