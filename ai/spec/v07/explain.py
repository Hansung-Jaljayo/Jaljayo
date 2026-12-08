"""v0.7 Korean interpretation, not execution."""
from .check import parse
from . import legacy_explain as old
from .spec import render

def _explain(out):
    err=parse(out)
    if err:raise ValueError(err)
    tok,f=old.fields(out); c=f.get('command')
    if c=='reset_default':return '저장 자세 기본 각도 복원 · '+('어떤 자세를 기본 각도로 되돌릴까요?' if f['purpose']=='none' else '저장 자세 전체(read/tv/rest/sleep)' if f['purpose']=='all' else f['purpose'])+' · 현재 침대 각도 유지 · 제품 기본값 사용'
    if c=='cancel_target_move':return '목표 각도 이동 취소 · 완료된 목표 이동 이후 추가 조절이 없을 때만 이동 직전 각도로 복귀 · 그 외 처리 불가, 무동작'
    if c=='halt':return '현재 이동 정지 또는 정지 상태 유지 · 미래 예약 유지 · 예약 취소 확인 없음'
    if c=='delay_active':return '진행 중 덧셈·침대 이탈 알람 회차만 미루기 · '+('시간 생략: 기본 5분' if f['time']=='none' else old.length(f['time']))+' · 보드가 활성 회차와 최대 30분 확인; 없으면 처리 불가'
    if c=='request' and f['operation']=='cancel':return '대상 참조 취소 요청 · 유효한 제안을 가리키면 그 제안 종료 · 대상 불명확하면 무엇을 취소할까요? · 답변 전 변경 없음 · 예약을 지정하면 예약만 취소'
    if c=='request':return '문맥 대상 요청 · '+{'delay':'늦추기','advance':'앞당기기','delete':'삭제','skip':'한 번 건너뛰기'}[f['operation']]+' · 대상 없으면 먼저 질문'+(' · 전체' if f['target']=='all' else '')+(' · '+old.length(f['time']) if f['time']!='none' else '')+(' · '+f['date'] if f['date']!='none' else '')
    if c=='select_alarm':return '대답 · 알람 대상 선택 · '+old.target(f)+(' · '+old.date(f['date']) if f['date']!='none' else '')
    if tok=='maum_2':
        ty,v=f['type'],f['value']
        if ty=='cancel':return '현재 맥락 종료 · 제안 대기면 해당 제안 종료, 작업 중이면 해당 작업 중단 · 맥락 없으면 무응답·무동작 · 무관한 작업·저장 설정 유지'
        if ty=='no':return '내용·값·선택지 정정 또는 부정 · 현재 질문에 연결, 전체 작업 중단 아님'
        if ty in ('duration','relative_time'):return '대답 · '+('지금부터 ' if ty=='relative_time' else '기간 ')+old.length(v)
        if ty=='selection':return '대답 · 질문에서 가리킨 대상 전체'
        if ty=='level':return '대답 · '+old.LEVEL[v]
        if ty=='reference':return '맥락 참조 · '+{'choose':'제안한 것으로 선택','keep':'가리킨 상태 유지·확정'}[v]+' · 유효한 단일 제안에만 연결, 없거나 여러 뜻이면 의도 질문 · 임의 저장·이동·정지 금지'
        if ty=='wait':return '망설임 · 기존 응답 마감까지 대기 · 실행·마감 연장 없음'
    if c=='adjust' and f['direction']=='context_up':return '자세 조절 · '+old.PART[f['part']]+' · 기본 5도 올림, 유효한 같은 부위 내림 맥락이면 5도 내림'
    if c=='skip' and f['date']=='this_weekend':return '이번 토요일·일요일 회차만 건너뛰기 · '+old.target(f)+(' · 먼저 동의 확인' if f['confirm']=='yes' else '')
    if c=='delete':return '알람 자체 삭제 · '+old.target(f)+(' · '+old.date(f['date']) if f['date']!='none' else '')+(' · 켜진 알람만' if f['state']=='enabled' else '')
    result=old.explain(out)
    result=result.replace('질문 알람 답변 중','버튼으로 소리를 멈춘 덧셈·침대 이탈 알람 진행 중')
    if c=='disable' and f['start']=='none':result+=' · 시작일 생략: 지금부터 끔'
    if c=='enable' and f['target']=='none' and f['target_days']!='none':result+=' · 시각부터 질문, 반복 조건까지 일치할 때만 기존 알람 재사용'
    return result


def explain(out):
    result = _explain(out)
    tok, f = old.fields(out)
    if tok == 'maum_0' and 'confirm' in f:
        result += (' · 먼저 실행 동의 확인(빠진 값 대답만으로 실행하지 않음)' if f['confirm'] == 'yes'
                   else ' · 명확한 요청(필수 값 확인 후 실행)')
    return result
