"""User-confirmed time-expression and contextual target contract; no device execution."""
REVISION = 'level-unified-clock-filter-2026-10-25'
ERRORS = {
 'reservation_time_exceeded': ('자세 예약 시간 초과', '자세 예약은 지금부터 24시간 이내로만 설정할 수 있어요.'),
 'alarm_time_expression_invalid': ('알람 시간 표현 제한', '시간으로는 이십사 시간 이내로 설정할 수 있어요. 그보다 뒤는 날짜나 요일로 말씀해 주세요.'),
}
TARGET_COMMANDS = ('change_time','change_type','change_level','skip','disable','enable','delete','off')
def apply(SPEC, ANSWER_VALUES, RULES):
 def append(key,name,desc,kind):SPEC[key].append((name,desc,kind))
 def replace(key,name,desc,kind):SPEC[key]=[(n,desc,kind) if n==name else (n,d,k) for n,d,k in SPEC[key]]
 for key in SPEC:
  for n,d,k in list(SPEC[key]):
   if k in ('date','skip_date'):
    # Expanded dates only in alarm domain and date replies. Posture limit unchanged.
    if key[0]=='maum_1' or key in [('maum_2','select_alarm'),('maum_2','request')]:
     replace(key,n,'calendar-relative date: today,tomorrow,+2,days_N (N>=3), weekday,next_weekday,none; this_weekend for skip only','alarm_skip_date' if k=='skip_date' else 'alarm_date')
 for c in ('undo','reserve_undo','cancel_target_move'):
  append(('maum_0',c),'part','head/leg/both if explicit; none restores both parts of the selected destination',['head','leg','both','none'])
 for c in TARGET_COMMANDS:
  append(('maum_1',c),'target_type','type of existing alarm to find; not destination type',['basic','leave_bed','question','none'])
  append(('maum_1',c),'target_order','position in last announced alarm list, index_N or last; none if omitted','order')
 append(('maum_2','select_alarm'),'target_type','existing alarm type',['basic','leave_bed','question','none'])
 append(('maum_2','select_alarm'),'target_order','index_N,last,none','order')
 append(('maum_2','request'),'target_order','index_N,last,none; referent resolved by board','order')
 ANSWER_VALUES.pop('level', None)
 ANSWER_VALUES['order']='answer_order'
 replace(('maum_2',None),'type',', '.join(ANSWER_VALUES),list(ANSWER_VALUES))
 append(('maum_1','change_level'),'context','alarm: alarm/problem domain explicit; required: bare difficulty request, requires live compatible context',['alarm','required'])
 replace(('maum_0','change_reserve'),'time_type','absolute/relative/earlier/later/keep/none; keep only for explicit preservation of existing clock',['absolute','relative','earlier','later','keep','none'])
 for n,d,k in list(SPEC['maum_3',None]):
  if n=='reason':replace(('maum_3',None),n,d,list(k)+list(ERRORS))
 RULES['maum_0'] += ' Latest policy: undo/reserve_undo/cancel_target_move preserve explicit part; restore only that part, never change the other part. part=none restores both parts of the selected destination. Scheduled undo snapshots the requested part when accepted. Numeric angle adjustment scheduling is not added by this revision. Explicit posture scheduling over 24 hours uses reservation_time_exceeded before parsing unsupported goal details; absolute timestamps are checked against now by the board, and rejected without mutation if over 24 hours. Mixed day/hour posture duration within 24 hours is normalized to HH:MM; over 24 hours is rejected. change_reserve time_type=keep,time=none,ampm=none preserves the existing clock while replacing the date when explicitly requested, including 날짜만 바꿔/날짜만 옮겨; ordinary missing clock without preservation still asks. Board checks final timestamp <=24 hours, maintains original reservation on failure.'
 RULES['maum_1'] += ' Latest policy overrides older date limitations: day-only offsets for alarm dates are allowed: 하루 뒤=tomorrow, 이틀/이 일 뒤=+2, 사흘/삼 일 뒤=days_3, 나흘=days_4, 닷새=days_5. Missing clock asks for it, never guesses current clock. Hour/minute relative expressions allow >0 and <=24:00 only; 25 hours/30 hours and mixed day+hour/minute expressions (even zero-day plus hours) use alarm_time_expression_invalid, never clamp or modulo. Day-only offsets are dates, not elapsed HH:MM. Duration of disabling alarms remains a separate existing period contract. Keep existing alarms on errors. target_type filters existing alarms; type remains new/destination alarm type. Explicit all applies to all matching filters only; absent all with multiple matches asks which one. For existing-alarm type/order selectors with no match, report no matching alarm and never create a new alarm, even under the general enable/create rule. target_order selects an identity from last valid announced alarm list; never re-sort a fresh list to resolve it. Missing, stale, out-of-range or contradictory selection asks which alarm without action. change_level context=required when no alarm/problem domain is explicit: bind only to active addition alarm or live difficulty question, otherwise unsupported without asking which alarm. context=alarm may ask which alarm when unresolved. Difficulty has exactly one-digit and two-digit levels: up from one goes to two, up from two announces maximum with no change; do not replace 14+13 by 86+45 as a level increase. Down at one announces minimum. While a question is active, change future problem generation, not the answer of the currently spoken problem.'
 RULES['maum_2'] += ' Latest policy: date answers accept day-only offsets (tomorrow,+2,days_N for N>=3); never classify days_3 as relative_time. Order-only reply uses type=order,value=index_N or last. Resolve against a valid announced list; without a valid referent ask which alarm. Bare difficulty imperatives use maum_1 change_level context=required; all difficulty answers, including 한 자리로, 두 자리로, 더 어렵게, 더 쉽게, use maum_1 change_level. level=one/two/up/down is preserved; no explicit alarm/problem domain or target means context=required and all target/date/scope fields none. Explicit alarm/problem domain or alarm selectors mean context=alarm. No compatible context means unsupported, no change. Never emit maum_2 type=level. Reject mixed day/hour alarm scheduling rather than normalize. This does not forbid day durations such as 사흘 동안 끄기.'
 RULES['maum_3'] += ' Latest dedicated reasons: reservation_time_exceeded for an explicit posture elapsed delay >24h; alarm_time_expression_invalid for alarm elapsed delay >24h or mixed day+hour/minute scheduling. These do not mean all future alarm dates are limited to 24h. Day-only alarm dates are supported. Preserve settings on rejection.'

 # 2026-10-25: confirmed schema changes, not dataset migration or device implementation.
 SPEC['maum_4','tell_alarms'] = [
  ('date','requested occurrence date; none if omitted; this_weekend means this Saturday and Sunday','alarm_skip_date'),
  ('days','requested recurring weekday filter; none if omitted','days')]
 RULES['maum_4'] += ' tell_alarms preserves explicit date and weekday filters. 내일 알람 알려 줘: date=tomorrow,days=none; 수요일 알람: date=none,days=wed; 이번 주 금요일: date=fri,days=none; 이번 주말: date=this_weekend,days=none; 매주 주말: date=none,days=weekend. No filters means list all alarms. Apply both filters if both explicit; no matches means report none, never fall back to all. Do not mutate alarms.'
 RULES['maum_0'] += ' 날짜만 바꿔 explicitly preserves the old clock: change_reserve time_type=keep,time=none,ampm=none with the requested date. A date request without 만 or other preservation cue retains time_type=none and asks for clock. Validate resulting actual timestamp within 24 hours on board.'
 for token in ('maum_0','maum_1'):
  RULES[token] += ' For future scheduling, 오늘 자정 means the end of today: date=today,time=24:00,ampm=none,time_type=absolute. It is not today am 12:00. The board resolves today 24:00 to next day 00:00 without adding another day. Explicit 오늘 새벽 영 시/오늘 오전 열두 시 retain the start-of-day meaning. Relative 24-hour durations retain their relative meaning.'
