"""Training-only summaries. Full rules, schema and labels remain unchanged."""
DESCRIPTION_REVISION = 'compact-93-2026-11-24'
# 11/02 결정: 함수 설명은 특강2 11쪽의 목적대로 토큰·명령·파라미터 코드의 뜻과 허용 값만 적는다.
# 어떤 한국어 표현을 어떤 정답으로 고르는지(맡김·아침·먼저 묻기 같은 경계 규칙)는 넣지 않고 학습 문장의 정답으로만 가르친다.
# 전체 규칙·검수 기준은 spec.py RULES와 설계서에 그대로 있다.
COMMON = 'Output fields in the listed order. none=not stated or undecided; never guess a value. End with <maum_end>. '
CONFIRM = 'confirm=yes: a wish or suggestion, ask before acting; confirm=no: a direct request (the bed still asks for missing values or required confirmation). '
RULE_SUMMARIES = {
'maum_0': COMMON + CONFIRM + '''Posture commands. call=move to a preset; adjust=move head/leg; set_default=save current angles as a preset; reset_default=return saved preset values (no movement; to: factory=initial values, previous=the values saved just before the last change); undo=return to an earlier shape; cancel_target_move=cancel the last target move; reserve=set the single posture reservation (the board creates it when none exists, otherwise changes only the said values; earlier/later move the existing one); cancel_reserve=cancel the single reservation; set_angles=set head and leg angles together (purpose none moves the bed, a preset name changes only that preset; head_type/leg_type per part: target=to that angle, up/down=raise or lower that part by that amount (none=10 degrees, small=5, large=20); 머리 올리고 다리 내려 = up and down at once); reserve_undo=schedule a return; reserve_angles=schedule head and leg angles; reserve_adjust=schedule a head/leg movement;. set_volume=change how loud the bed speaks, 10 levels (volume up/down with step=number of steps 1..9, large=a lot, none=not said; volume=set with step=level 1..10 when a level is named with 로; max/min=limit with step=none).
part: head/leg/both/none. direction: up/down/same=continue the last direction/none=not stated. amount: degrees, small=5 degrees, large=20 degrees, none=10 degrees, max=upper limit, 0=flat; amount_type: target=final angle, delta=change from now.
purpose: read/tv/rest/sleep=preset names, flat=lie flat, all=every preset, none. destination: previous=shape before the last move, saved=last called preset, factory=initial values. target_angle/target_purpose: the move to cancel.
date/ampm/time: when. time_type: absolute=clock time, relative=from now, earlier/later=shift the existing time, keep=keep the existing clock, none=missing.''',
'maum_1': COMMON + CONFIRM + '''Alarm commands. set=new alarm; change_time/change_type/change_level=change clock/kind/difficulty; skip=do not ring for a limited time, then ring again as usual (date=one day or this_weekend; start=first day (none=from now, ask=first day unclear), until=last day, period=number of days; all none=the next occurrence); off=off until turned on again; delete=remove (state: enabled=only alarms that are on, any=any alarm); enable=turn on again (create=no); delay_active=snooze the alarm that is ringing now.
target/target_ampm/target_days/target_type/target_order: which existing alarm (its clock, am/pm, dawn=00-05h/morning=06-11h without a clock, weekdays, current kind, list order); target=all means every alarm. ampm/time: the new clock and its am/pm. type: new kind; basic=sound, question=addition problem, leave_bed=must leave the bed, continuous=rings without pause (button beds only); basic rings 10 s and pauses 5 s.
time_type: absolute=clock time, relative=from now, earlier/later=shift the existing time, none=missing. date: today/tomorrow/+2/weekday/next_weekday/this_weekend/days_N. repeat/days: weekly days of a new alarm. scope: once=only that occurrence, always=from now on, none=not stated. level: one/two digits or up/down; context=required when the alarm must come from context.''',
'maum_2': COMMON + '''Replies and references. type with value: yes=agree, delegate=leave the choice to the bed, no=deny, cancel=end the current question, wait=still thinking, unclear=undecided or not understood, bad=discomfort without direction, reference keep=keep the current shape, part=head/leg/both, purpose=preset name, time=HH:MM with am_/pm_ only when stated, date, duration=HH:MM or days_N, relative_time=HH:MM from now, number=0..999, scope=once/always, selection=all, order=index_N/last, ampm=am/pm.
select_alarm: choose an existing alarm by its clock, am/pm, days, date, kind or order. request: an operation on the thing just mentioned (delay/advance/delete/skip/cancel) with its date and amount.''',
'maum_3': COMMON + '''Cannot process. unclear=the requested action is unknown; out_of_scope=understood but not supported; app_only=only in the phone app; reservation_time_exceeded=posture schedule beyond 24 hours; alarm_time_expression_invalid=alarm time beyond 24 hours or mixing days with hours/minutes. one_at_a_time=two or more jobs of different kinds in one utterance (bed movement / alarm / posture reservation / posture saving / speaking volume / a question); the board says to say one job at a time.''',
'maum_4': COMMON + '''Questions; no setting change. tell_time=current time; repeat_last=repeat the last speech; tell_alarms=list alarms (date, days, target_type=kind filters); tell_reason=reason for the last action; tell_capabilities=supported features; tell_reservations=posture reservation; tell_angles=angles (part; purpose=a saved preset's angles, none=current bed angles); tell_listening=asks whether the bed hears or works; tell_name=asks the bed's name or who it is.''',
'General_Conversation': 'No supported task, query or reply.'
}
TIME_RULE = ''

def build_descriptions(spec, answer_values, type_help):
 result={}
 for token,summary in RULE_SUMMARIES.items():
  lines=[summary]
  definitions={}
  for (t,command),fields in spec.items():
   if t!=token:continue
   lines.append(('command='+command if command else 'No command')+': '+','.join(n for n,d,k in fields))
   for n,d,k in fields:
    values='/'.join(k) if isinstance(k,list) else type_help[k]
    definitions.setdefault(n,set()).add(values)
  lines+= [n+'='+ '; '.join(sorted(v)) for n,v in definitions.items()]
  if token=='maum_2':lines.append('Answer values: '+str(answer_values))
  result[token]='\n'.join(lines)
 return result
