# 학습 10,865개 전체에서 헷갈릴 수 있는 정답 짝을 칸별로 센다(문장 수 / 서로 다른 뼈대 수). 평가·개발은 읽지 않음
import json,re,collections,sys
T=[json.loads(l) for l in open('ai/data/datasets/v0.7-posture-reset-all-1021/train.jsonl')]
def f(o):
    m=re.match(r'<(\w+)>\((.*)\)<maum_end>',o); d=dict(p.split('=',1) for p in m[2].split(', ')) if m[2] else {}; d['_t']=m[1]; d['_c']=d.get('command',''); return d
NUM=r'(일|이|삼|사|오|육|칠|팔|구|십|백|한|두|세|네|다섯|여섯|일곱|여덟|아홉|열|스무|반|\d)+\s?'
def sk(q):
    q=re.sub(NUM+r'(도|분|시간|시|일|주|번째|번)','N',q); q=re.sub(r'머리랑 다리|머리하고 다리|머리|다리|침대|발|상체|종아리|등|위쪽|아래쪽','P',q)
    q=re.sub(r'독서|티비|휴식|잠|평평한|책|쉬는|tv','Q',q); q=re.sub(r'^(저기|좀|있잖아|야|음|아)\s','',q); return re.sub(r'\s|[요줘봐바]$','',q)
R=[(t['utterance'],f(t['output'])) for t in T]
def cnt(pred):
    xs=[q for q,d in R if pred(d,q)]; return len(xs), len({sk(q) for q in xs})
NONNUM=lambda d: d.get('amount') in ('none','small','max') or d.get('amount') is None
TIME=re.compile(r'(분|시간)\s?(뒤|후|있다)|이따|있다가|나중에|시에|자기 전|자고 나서|밤에|아침에')
groups=[]
def G(name, cells):  # cells: [(칸 이름, pred)]
    groups.append((name,[(c,)+cnt(p) for c,p in cells]))
PARTS=['head','leg','both','none']; DIRS=['up','down']
# 1 직접 vs 불편·제안(숫자 없는 조절)
for p in PARTS:
    for dr in DIRS:
        G(f'1 조절 직접 vs 불편·제안 · {p} {dr}', [('직접(no)', lambda d,q,p=p,dr=dr: d['_c']=='adjust' and d['part']==p and d['direction']==dr and d['confirm']=='no' and d['amount'] in ('none','small')),
                                            ('불편·제안(yes)', lambda d,q,p=p,dr=dr: d['_c']=='adjust' and d['part']==p and d['direction']==dr and d['confirm']=='yes')])
# 2 목표 vs 조절량(숫자 있는 조절)
for p in PARTS:
    for dr in DIRS:
        G(f'2 숫자 각도 목표 vs 조절량 · {p} {dr}', [('목표(target 숫자)', lambda d,q,p=p,dr=dr: d['_c']=='adjust' and d['part']==p and d['direction']==dr and d['amount_type']=='target' and d['amount'].isdigit() and d['amount']!='0'),
                                              ('조절량(delta 숫자)', lambda d,q,p=p,dr=dr: d['_c']=='adjust' and d['part']==p and d['direction']==dr and d['amount_type']=='delta' and d['amount'].isdigit())])
# 3 지금 실행 vs 시간 뒤 예약(목적별)
for pu in ['read','tv','rest','sleep','flat','none']:
    now = (lambda d,q,pu=pu: (d['_c']=='call' and d['purpose']==pu) or (pu=='flat' and d['_c']=='adjust' and d['amount']=='0'))
    G(f'3 지금 실행 vs 예약 · {pu}', [('지금(call/평평 조절)', now), ('예약(reserve)', lambda d,q,pu=pu: d['_c']=='reserve' and d['purpose']==pu)])
    G(f'4 부르기 vs 저장 vs 기본값 복원 · {pu}', [('부르기 call', lambda d,q,pu=pu: d['_c']=='call' and d['purpose']==pu),
                                               ('저장 set_default', lambda d,q,pu=pu: d['_c']=='set_default' and d['purpose']==pu),
                                               ('복원 reset_default', lambda d,q,pu=pu: d['_c']=='reset_default' and d['purpose']==pu)])
    G(f'5 동의 직접 vs 제안 · 부르기 {pu}', [('no', lambda d,q,pu=pu: d['_c']=='call' and d['purpose']==pu and d['confirm']=='no'), ('yes', lambda d,q,pu=pu: d['_c']=='call' and d['purpose']==pu and d['confirm']=='yes')])
    G(f'5 동의 직접 vs 제안 · 예약 {pu}', [('no', lambda d,q,pu=pu: d['_c']=='reserve' and d['purpose']==pu and d['confirm']=='no'), ('yes', lambda d,q,pu=pu: d['_c']=='reserve' and d['purpose']==pu and d['confirm']=='yes')])
G('6 되돌리기·취소·정지 갈래', [('undo no', lambda d,q: d['_c']=='undo' and d['confirm']=='no'), ('undo yes', lambda d,q: d['_c']=='undo' and d['confirm']=='yes'),
    ('cancel_target_move', lambda d,q: d['_c']=='cancel_target_move'), ('halt motion', lambda d,q: d['_c']=='halt' and d['mode']=='motion'),
    ('halt contextual', lambda d,q: d['_c']=='halt' and d['mode']=='contextual'), ('cancel_reserve', lambda d,q: d['_c']=='cancel_reserve'),
    ('현재 작업 중단 maum_2 cancel', lambda d,q: d['_t']=='maum_2' and d.get('type')=='cancel'), ('거절 maum_2 no', lambda d,q: d['_t']=='maum_2' and d.get('type')=='no')])
G('7 예약 새로 vs 바꾸기 vs 취소', [('reserve', lambda d,q: d['_c']=='reserve'), ('change_reserve', lambda d,q: d['_c']=='change_reserve'), ('cancel_reserve', lambda d,q: d['_c']=='cancel_reserve')])
G('7b 예약 바꾸기 시간 종류', [(tt, lambda d,q,tt=tt: d['_c']=='change_reserve' and d['time_type']==tt) for tt in ['absolute','relative','later','earlier','none']])
G('8 알람 새로 vs 시각 바꾸기 vs 울린 회차 미루기', [('set', lambda d,q: d['_t']=='maum_1' and d['_c']=='set'), ('change_time', lambda d,q: d['_c']=='change_time'), ('delay_active', lambda d,q: d['_c']=='delay_active')])
G('8b 알람 시각 종류', [('set absolute', lambda d,q: d['_c']=='set' and d.get('time_type')=='absolute'), ('set relative', lambda d,q: d['_c']=='set' and d.get('time_type')=='relative'),
    ('change_time later', lambda d,q: d['_c']=='change_time' and d.get('time_type')=='later'), ('change_time absolute', lambda d,q: d['_c']=='change_time' and d.get('time_type')=='absolute')])
G('9 알람 끄기 갈래', [(c, lambda d,q,c=c: d['_t']=='maum_1' and d['_c']==c) for c in ['off','disable','delete','skip','enable']])
G('10 알람 동의 직접 vs 제안', [('set no', lambda d,q: d['_c']=='set' and d.get('confirm')=='no'), ('set yes', lambda d,q: d['_c']=='set' and d.get('confirm')=='yes'),
    ('skip no', lambda d,q: d['_c']=='skip' and d.get('confirm')=='no'), ('skip yes', lambda d,q: d['_c']=='skip' and d.get('confirm')=='yes')])
G('11 대답 갈래', [(t, lambda d,q,t=t: d['_t']=='maum_2' and d.get('type')==t) for t in ['yes','no','cancel','reference','wait','unclear','good','bad']])
G('12 지원 밖·모름·일상 대화', [('unclear', lambda d,q: d['_t']=='maum_3' and d['reason']=='unclear'), ('out_of_scope', lambda d,q: d['_t']=='maum_3' and d['reason']=='out_of_scope'),
    ('app_only', lambda d,q: d['_t']=='maum_3' and d['reason']=='app_only'), ('일상 대화', lambda d,q: d['_t']=='General_Conversation')])
G('13 같은 낱말 다른 뜻(낱말이 든 문장 정답)', [])
json.dump([(n,[list(x) for x in c]) for n,c in groups], open(sys.argv[1],'w'), ensure_ascii=False)
for n,c in groups:
    if c: print(n, ' | '.join(f'{a} {b}({s})' for a,b,s in c))
