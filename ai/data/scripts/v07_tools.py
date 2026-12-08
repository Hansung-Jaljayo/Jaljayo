"""Shared v0.7 data helpers; no evaluation files imported."""
import sys, re, json, hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'ai/spec'))
from v07.spec import SPEC, FUNC_DESC, VERSION, REVISION, output, render, CONFIRM_NEW_COMMANDS, CONFIRM_POSTURE_COMMANDS
from v07.check import parse
from v07.explain import explain

def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def split(out):
    m=re.fullmatch(r'<(\w+)>\((.*)\)<maum_end>',out)
    if not m:raise ValueError('Invalid envelope')
    return m[1],dict(p.split('=',1) for p in m[2].split(', ')) if m[2] else {}
def label(out):
    tok,f=split(out);return tok+(' '+f['command'] if 'command' in f else '')
def structural(out):
    """Only nonsemantic defaults. halt remains provisional until reviewed."""
    tok,f=split(out);c=f.pop('command',None)
    if c=='delete':f.setdefault('date','none');f.setdefault('state','any')
    if c=='halt':f.setdefault('mode','contextual')
    if tok=='maum_0' and c in CONFIRM_NEW_COMMANDS:f.setdefault('confirm','yes')  # provisional only; mandatory semantic review below
    return output(tok,c,**f)
def review_reasons(q,out):
    """Conservative candidates, not automatic relabels or proven errors."""
    tok,f=split(out); c=f.get('command'); reasons=[]
    if tok=='maum_0' and c in CONFIRM_POSTURE_COMMANDS:reasons.append('posture_explicit_request_vs_consent')
    if re.search(r'이걸로.*정|이대로.*고정|높이.*고정|자세.*굳',q):reasons.append('context_reference_not_implicit_storage')
    if c=='halt':reasons.append('stop_mode')
    if c=='delete' and re.search(r'오늘|내일|모레|이번|켜진|켜\s*놓은|켜\s*둔',q):reasons.append('delete_date_state')
    if c=='change_reserve' and re.search(r'지금|부터|뒤|후|이따',q):reasons.append('relative_vs_shift')
    if c=='adjust' and f.get('direction') in ('none','same') and f.get('amount')=='small':reasons.append('small_default_direction')
    if c=='disable' and re.search(r'오늘|내일',q):reasons.append('explicit_start_vs_background_date')
    if re.search(r'이번\s*주말|이번.*토요일.*일요일',q):reasons.append('two_occurrence_dates')
    if c=='change_time' and f.get('time_type') in ('later','earlier') and ('알람' not in q or re.search(r'울린|울리던|방금|아까',q)):reasons.append('domain_or_active_vs_scheduled')
    if c=='set' and (f.get('time_type')=='relative' or f.get('confirm')=='yes'):reasons.append('new_alarm_vs_active_context')
    if tok=='maum_2':
        if f.get('type')=='unclear' or re.search(r'전체|전부|자리|쉬운|어렵|뭐더라',q):reasons.append('answer_type_or_hesitation')
        if re.search(r'분|시간',q) and not re.search(r'시(?!간)|아침|저녁|밤|새벽',q):reasons.append('duration_reply')
        if f.get('type')=='time' and re.search(r'오늘|내일|모레|요일',q):reasons.append('composite_alarm_target')
    if tok in ('maum_3','General_Conversation') and re.search(r'음|어어|뭐더라|그 뭐|한 시간|분|자리|전체',q):reasons.append('answer_type_or_hesitation')
    if re.search(r'켜진|켜\s*놓은|켜\s*둔|울린|울리던',q):reasons.append('explicit_state_or_active')
    if c=='set_default' or (c=='call' and re.search(r'이대로|현재|지금.*각도|저장|기억|기본',q)):reasons.append('storage_vs_use_intent')
    if re.search(r'아까|방금|이대로|그만|거기까지',q):reasons.append('intent_vs_inferred_context')
    return sorted(set(reasons))
def dump(path,data):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
def text_row(out,q):
    return {'label':label(out),'prompt':'Below is the query from the users, please choose the correct function and generate the parameters to call the function. Query: '+q+' Response:', 'completion':out+'\nFunction description:\n'+FUNC_DESC[split(out)[0]]}
