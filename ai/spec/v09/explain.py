"""v0.7 Korean interpretation, not execution."""
from .check import parse
from . import legacy_explain as old
from .spec import render
from .context_extensions import ERRORS

def _explain(out):
    err=parse(out)
    if err:raise ValueError(err)
    tok,f=old.fields(out); c=f.get('command')
    if tok=='maum_2' and f.get('type')=='yes':return '긍정·만족 통합 · 유효 확인 질문 우선 동의 · 질문 없이 조절 중/직후면 정지·유지 · 그 외 무응답·무동작 · 저장 제안 및 예약 변경 없음'
    if tok=='maum_3' and f['reason'] in ERRORS:return ERRORS[f['reason']][1]+' · 설정 변경 없음'
    if c in ('tell_reason','tell_capabilities','tell_reservations','tell_angles'):
        return {'tell_reason':'확인한 이유만 안내 · 모르면 모른다고 안내','tell_capabilities':'지원 기능 안내','tell_reservations':'현재 자세 예약 안내 · 없으면 없다고 안내','tell_angles':'현재 각도 안내 · 부위='+f.get('part','none')}[c]
    if tok=='General_Conversation':return '할 일 없는 말 · 무응답·무동작'
    if c=='change_reserve' and f['time_type']=='keep':return '기존 예약 시각 유지 · 날짜만 '+f['date']+'로 변경 · 보드가 24시간 이내인지 확인'
    if c=='tell_alarms':return '알람 안내 · 날짜='+f['date']+' · 반복 요일='+f['days']+' · 조건에 맞는 알람만 안내, 없으면 없다고 안내 · 조건 둘 다 none이면 전체 안내'
    if c=='change_level':return '난이도 변경 · '+f['level']+' · '+('유효 맥락 없으면 처리 불가' if f['context']=='required' else '대상 미정이면 어떤 알람인지 질문')+' · 한 자리와 두 자리 두 단계만 사용 · 최고/최저이면 안내 후 유지'
    if tok=='maum_2' and f.get('type')=='order':return '목록 순번 대답 · '+f['value']+' · 유효한 안내 목록에서만 대상 확정'
    if tok=='maum_2' and f.get('type')=='date' and f['value'].startswith('days_'):return f['value'][5:]+'일 뒤 날짜 대답 · 시각은 별도'
    if tok=='maum_2' and f.get('type')=='duration' and f['value'].startswith('days_'):return f['value'][5:]+'일 동안의 기간 대답'
    if c=='reset_default':return '저장 자세 기본 각도 복원 · '+('어떤 자세를 기본 각도로 되돌릴까요?' if f['purpose']=='none' else '저장 자세 전체(read/tv/rest/sleep)' if f['purpose']=='all' else f['purpose'])+' · 현재 침대 각도 유지 · 제품 기본값 사용'
    if c in ('undo','reserve_undo'):return ('되돌리기 예약' if c=='reserve_undo' else '되돌리기')+' · 갈 곳='+{'previous':'직전 조절 전','saved':'마지막 불러온 저장 자세(없으면 평평)','factory':'공장 초기 자세'}[f['destination']]
    if c=='cancel_target_move':return '목표 각도 이동 취소 · 최근 목표 이동 전 각도로 복귀 · 중간 조절 허용 · 말한 각도·자세가 최근 목표와 다르거나 이력이 없으면 처리 불가'
    if c=='reserve_undo':return '이전 각도로 되돌리기 예약 · 예약 전에 복귀 각도 확정·보관 · 대상 불명확하면 질문 · 평평한 자세로 추측 금지'
    if c=='change_reserve' and f['time']=='none' and f['date']!='none':return '예약 변경 · '+f['date']+' '+f['ampm']+' 보존 · 몇 시로 옮길까요? · 응답 전 변경 없음'
    if c=='halt':return '현재 이동 정지 또는 정지 상태 유지 · 대기 제안 종료 · 미래 예약 유지 · 예약 취소 확인 없음'
    if c=='delay_active':return '진행 중 덧셈·침대 이탈 알람 회차만 미루기 · '+('시간 생략: 기본 5분' if f['time']=='none' else old.length(f['time']))+' · 보드가 활성 회차와 최대 30분 확인; 없으면 처리 불가'
    if c=='request' and f['operation']=='cancel':return '대상 참조 취소 요청 · 유효한 제안을 가리키면 그 제안 종료 · 대상 불명확하면 무엇을 취소할까요? · 답변 전 변경 없음 · 예약을 지정하면 예약만 취소'
    if c=='request':return '문맥 대상 요청 · '+{'delay':'늦추기','advance':'앞당기기','delete':'삭제','skip':'한 번 건너뛰기'}[f['operation']]+' · 대상 없으면 먼저 질문'+(' · 전체' if f['target']=='all' else '')+(' · '+old.length(f['time']) if f['time']!='none' else '')+(' · '+f['date'] if f['date']!='none' else '')
    if c=='select_alarm':return '대답 · 알람 대상 선택 · '+old.target(f)+(' · '+old.date(f['date']) if f['date']!='none' else '')
    if tok=='maum_2':
        ty,v=f['type'],f['value']
        if ty=='purpose':return '목적 자세 선택 · '+v+' · 앞 질문에 따라 저장·이동 연결 · 질문 없으면 바꿀지 확인'
        if ty=='unclear':return '값을 정하지 못함 · 천천히 생각하셔도 돼요. 정하시면 말씀해 주세요. · 임의 실행 없이 응답 마감까지 대기'
        if ty=='cancel':return '현재 맥락 종료 · 제안 대기면 해당 제안 종료, 작업 중이면 해당 작업 중단 · 맥락 없으면 무응답·무동작 · 무관한 작업·저장 설정 유지'
        if ty=='no':return '단독 부정 · 질문 대기면 종료 · 그 외 무응답·무동작 · 실행 취소 없음'
        if ty in ('duration','relative_time'):return '대답 · '+('지금부터 ' if ty=='relative_time' else '기간 ')+old.length(v)
        if ty=='selection':return '대답 · 질문에서 가리킨 대상 전체'
        if ty=='yes':return '앞 제안 수락 · 실행 제안이면 실행, 값 제안이면 값 선택 후 필수 확인 계속 · 유효한 단일 제안 없으면 확인, 임의 실행 금지'
        if ty=='reference':return '현재 상태 유지 · 제안 종료 · 움직이는 중이면 정지 · 상황 없으면 무응답 · 저장 제안 없음'
        if ty=='wait':return '망설임 · 기존 응답 마감까지 대기 · 실행·마감 연장 없음'
    if c=='adjust' and f['amount_type']=='target' and f['amount'].isdigit():return '자세 조절 · '+old.PART.get(f['part'],'부위 생략')+' · 목표 '+f['amount']+'도 · 말한 방향과 무관하게 숫자 목표 적용'
    if c=='adjust' and f['direction']=='same':return '자세 조절 · '+old.PART.get(f['part'],'부위 생략')+' · 직전 방향 이어가기 · '+('해당 방향의 끝' if f['amount']=='max' else '기존 목표에서 5도 더' if f['amount']=='small' else '기존 목표에서 10도 더' if f['amount']=='none' else '기존 목표에서 '+f['amount']+'도 더')+' · 유효 맥락 없으면 '+('방향 질문' if f['amount']=='max' else '처리 불가, 무동작')
    if c=='adjust' and f['direction']=='context_up':return '자세 조절 · '+old.PART.get(f['part'],'부위 생략')+' · 기본 5도 올림, 유효한 같은 부위 내림 맥락이면 5도 내림'
    if c=='skip':
        when=('이번 토요일·일요일' if f['date']=='this_weekend' else old.date(f['date'])+' 하루' if f['date']!='none' else
              (old.date(f['start'])+'부터' if f['start']!='none' else '지금부터')+' '+(old.date(f['until'])+'까지' if f['until']!='none' else f['period']+'일 동안' if f['period']!='none' else '(기간 질문)') if f['start']!='none' or f['until']!='none' or f['period']!='none' else '다음 한 번')
        return '알람 건너뛰기 · '+when+' 울리지 않고 그 뒤 원래 일정대로 · '+old.target(f)+(' · 먼저 동의 확인' if f['confirm']=='yes' else '')
    if c=='skip' and f['date']=='this_weekend':return '이번 토요일·일요일 회차만 건너뛰기 · '+old.target(f)+(' · 먼저 동의 확인' if f['confirm']=='yes' else '')
    if c=='delete':return '알람 자체 삭제 · '+old.target(f)+(' · '+old.date(f['date']) if f['date']!='none' else '')+(' · 켜진 알람만' if f['state']=='enabled' else '')
    if any(v.startswith('days_') for v in f.values()):return '명령 '+str(c)+' · '+', '.join(k+'='+v for k,v in f.items() if k!='command')+' · 날짜 오프셋은 날짜로 해석, 시각 미정이면 질문'
    result=old.explain(out)
    result=result.replace('질문 알람 답변 중','버튼으로 소리를 멈춘 덧셈·침대 이탈 알람 진행 중')
    if c=='disable' and f['start']=='none':result+=' · 시작일 생략: 지금부터 끔'
    if c=='enable' and f['target']=='none' and f['target_days']!='none':result+=' · 시각부터 질문, 반복 조건까지 일치할 때만 기존 알람 재사용'
    if f.get('date')=='today' and f.get('time')=='24:00' and f.get('time_type')=='absolute':result+=' · 오늘이 끝나는 자정(내일 00:00)'
    return result


def explain(out):
    result = _explain(out)
    tok, f = old.fields(out)
    if f.get('part') and f.get('command') in ('undo','reserve_undo','cancel_target_move'):result+=' · 복귀 부위='+f['part']+' (none은 선택한 갈 곳의 양쪽)'
    if 'target_type' in f:result+=' · 대상 알람 종류='+f['target_type']
    if 'target_order' in f:result+=' · 안내 목록 순번='+f['target_order']
    if tok in ('maum_0','maum_1') and 'confirm' in f:
        if f.get('command')=='delay_active':return result+' · 진행 중 알람이면 확인 여부와 관계없이 즉시 미루기'
        result += (' · 먼저 실행 동의 확인(빠진 값 대답만으로 실행하지 않음)' if f['confirm'] == 'yes'
                   else ' · 명확한 요청(필수 값 확인 후 실행)')
    if f.get('date')=='today' and f.get('time')=='24:00' and f.get('time_type')=='absolute':result+=' · 오늘이 끝나는 자정(내일 00:00)'
    return result
