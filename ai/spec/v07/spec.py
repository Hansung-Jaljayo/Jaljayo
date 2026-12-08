"""v0.7: 2026-10-19 decisions. Same seven custom tokens; no board implementation."""
from copy import deepcopy
from . import legacy_spec as old
VERSION = 'v0.7'
REVISION = 'stop-cancel-2026-10-21'
END = old.END
SPEC = deepcopy(old.SPEC)
ANSWER_VALUES = deepcopy(old.ANSWER_VALUES)
render = old.render
PURPOSE = old.PURPOSE
RESERVE_TARGET = old.RESERVE_TARGET

def replace_field(key, name, desc, kind):
    SPEC[key] = [(n, desc, kind) if n == name else (n,d,k) for n,d,k in SPEC[key]]

# Existing outputs are unchanged except halt and delete (explicit migration required).
SPEC['maum_0','halt'] = [('mode','motion: stop movement or hold still; contextual: deprecated compatibility alias of motion, never cancel reservations',['motion','contextual'])]
replace_field(('maum_0','adjust'),'direction','up/down/same/none; context_up only for part + small with no direction', ['up','down','same','none','context_up'])
replace_field(('maum_0','change_reserve'),'date','new date for absolute only; none for relative/earlier/later', 'date')
replace_field(('maum_0','change_reserve'),'time_type','absolute/relative/earlier/later/none; relative is from now', ['absolute','relative','earlier','later','none'])
replace_field(('maum_1','skip'),'date','date or this_weekend (only the two dates of this week)', 'skip_date')
SPEC['maum_1','delete'] += [('date','date selecting alarms to delete','date'),('state','enabled: only enabled; any: no state filter',['enabled','any'])]
SPEC['maum_1','delay_active'] = [('time','duration as spoken, none if omitted; board enforces 30-minute limit','time')]
ANSWER_VALUES.update({'duration':'answer_duration','relative_time':'answer_duration','selection':['all'],'level':['one','two','up','down'],'wait':['none'],'reference':['choose','keep']})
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
RULES = deepcopy(old.RULES)
# Remove superseded directives from the live description; preserve the historical source.
RULES['maum_2'] = RULES['maum_2'].replace("'싫어'=no.", "Declining the current proposal ends it (cancel); rejecting/correcting a value uses no.")
RULES['maum_0'] += " Explicitly movement-targeted stopping uses halt mode=motion; untargeted current-work interruption uses maum_2 cancel. Explicit movement prohibition or holding still also uses halt mode=motion, whether already stationary or moving. contextual is a deprecated read-only compatibility alias, never a new training target. Neither mode cancels or asks to cancel future reservations. Explicit current-angle storage updates saved angles, not movement; mere use intent is not storage. Part+small without direction uses context_up; explicit direction/numeric angle wins. Relative change_reserve is from now, not a shift of the old reservation."
RULES['maum_1'] = RULES['maum_1'].replace('no snooze command or 30-minute output clamp','no duration output clamp; delay_active is separate from changing a scheduled alarm')
RULES['maum_1'] += " Explicit current-ringing-occurrence postponement uses delay_active; preserve duration even above 30 minutes so the board can reject it. Do not infer an active alarm. Dated delete preserves date; enabled-only delete uses state=enabled, otherwise any. This-weekend-only skip uses date=this_weekend, not recurring off. Disable missing start remains none; a background event date is not a start instruction. Type-only new alarm intent uses set with missing time, not automatic type change. Voice timbre/gender change is unsupported; volume is app_only."
RULES['maum_2'] += " Explicit duration reply uses duration, from-now reply relative_time; keep HH:MM, no clock AM/PM. Explicit all selection uses selection=all. Difficulty reply uses level. Unfinished hesitation without a request/value uses wait; it is not yes or unclear. Composite alarm-target replies use select_alarm. A context-referential change request for an unnamed prior thing uses request; established alarm-delay intent still uses change_time. Do not relabel solely because the alarm noun is absent; preserve operation, explicit all, skip date and shift duration, never infer alarm/posture. For request skip the board asks confirmation before skipping; no action until domain and target are resolved."
RULES['maum_0'] += " Consent is separate from intent and missing slots: every posture call/adjust/undo/reserve/change_reserve/set_default/cancel_reserve has confirm=yes/no. Direct movement/angle/posture/reservation/storage/cancellation requests use no; indirect wishes, activities, sleepiness, complaints or inferred preferences use yes. Bare activity nouns (book/TV/rest) are not explicit movement requests: propose with yes; explicit posture/mode calls are direct, but merely naming a posture inside a wish or preference does not make it direct; judge the whole request. Numerical angle targets and imperative up/down/flat/undo/stop are direct requests even if short. Direction inferred via context_up always requires confirm=yes; unresolved direct requests ask for direction rather than guessing. Explicit action wins over background intent (sleepy plus lower head = direct head lowering). For yes, resolve required slots then ask about the concrete action; slot answers are not consent. No movement, reservation change, stored-purpose change or undo-history mutation before consent. Stop immediately for halt without consent. Preserve the intended posture/angle mapping; unclear utterances remain unclear, not guessed proposals. Future activity/sleep intent requires consent before scheduling, not a second consent at execution time."
RULES['maum_2'] += " Context-dependent choice without a named action uses reference=choose; keeping/fixing the current unnamed configuration without explicit storage or stopping uses reference=keep. Neither is automatically storage, movement, stopping or unconditional yes. The board may apply it only to a live compatible unambiguous proposal; otherwise clarify the intended action. A vague reference cannot select among multiple alternatives. Explicit save/stop commands retain their own commands."
# Current-work interruption is semantic, not an exact phrase allowlist.
RULES['maum_2'] += " Ending or declining the current proposal/activity uses type=cancel,value=none. Do not split refusal versus interruption by wording or hidden state. Correction of misunderstood content or rejection of a value/alternative remains type=no, not global cancellation. The board binds cancel to the current interaction: dismiss a pending proposal, otherwise stop its active work/guidance; For current-interaction termination (type=cancel), no live context means silent no-op. An underspecified cancellation request for a referent instead uses command=request, operation=cancel, target=none, date=none, time=none; if no unambiguous live referent exists, ask what to cancel without changing anything. If it refers to a pending proposal, dismiss only that proposal. Never infer deletion or skipping from cancellation alone. Never stop unrelated concurrent work or erase saved settings/future reservations. Explicit movement stops and named reservation cancellation/deletion keep their commands. Same utterance, same model output; execution context belongs to the board."

RULES['maum_0'] += " Resetting/deleting saved posture settings means reset_default, not saving current angles or moving the bed. Explicit all/every saved posture uses purpose=all; plural alone does not imply all. All restores every purpose to product defaults without moving the bed; direct all requests do not ask which purpose or repeat consent, while confirm=yes requires consent. Preserve an explicitly named purpose; otherwise purpose=none and ask which preset to restore to product defaults, regardless of history. Direct reset requests use confirm=no; proposals yes. Cancelling a target-posture setup uses cancel_target_move, not general undo or reservation cancellation. Emit this intent independently of hidden history. Board execution requires a completed explicit numeric-target move or saved-posture call with no intervening adjustment; restore its pre-move angles. Relative-only adjustment, later adjustment or missing history means unsupported with no movement. Ordinary explicit undo retains its existing semantics."

RULES['maum_0'] += " Reservation cancellation changes only the selected future reservation, even while the bed is moving; do not halt current motion. Halt changes only current motion, never a future reservation. Already stationary means keep still, not unsupported. Explicit replacement instructions take precedence over introductory rejection words; do not discard the replacement action."

# Definitions come directly from schema. Device timers and spoken responses stay in docs.
TYPE_HELP = {'time':'HH:MM 00:00..23:59 or 24:00, none','date':'today,tomorrow,+2,mon..sun,next_mon..next_sun,none','skip_date':'date or this_weekend','days':'none,daily,weekdays,weekend or ordered unique mon..sun joined by +','angle':'integer 0..90,max,small,none','target':'HH:MM,all,none','period':'integer 1..60 or none','answer':'value depends on type'}
FUNC_DESC = {}
for tok in RULES:
    lines=[RULES[tok], 'Use exactly these ordered fields. Missing values are none unless explicitly specified. Numeric time retains spoken hour; am/pm hours 1..12. Midnight=am 12:00, noon=pm 12:00.']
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
