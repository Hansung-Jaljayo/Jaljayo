"""Exclusive action grouping for v5; never rewrites gold outputs."""
from .spec import SPEC, ANSWER_VALUES
from .check import parse
from .context_extensions import ERRORS
LABELS = {"call":"저장 자세 부르기","adjust":"각도 조절","undo":"일반 되돌리기","set_default":"현재 각도 저장","reset_default":"저장값 초기화","reserve":"자세 예약","change_reserve":"자세 예약 변경","cancel_reserve":"자세 예약 취소","cancel_target_move":"목표 이동 취소","set":"새 알람 설정","change_time":"알람 시각 변경","change_type":"알람 종류 변경","change_level":"덧셈 난이도 변경","skip":"알람 건너뛰기","enable":"알람 켜기","delete":"알람 삭제","off":"알람 끄기","delay_active":"지금 울린 알람 미루기","select_alarm":"기존 알람 대상 대답","tell_time":"현재 시각 안내","repeat_last":"직전 안내 반복","tell_alarms":"알람 안내"}
ANSWER_LABELS = {'yes':'동의','no':'내용 부정과 정정','bad':'불편','cancel':'현재 요청 종료','unclear':'값을 정할 수 없는 대답','ampm':'오전 오후 대답','part':'부위 대답','scope':'한 번 계속 대답','date':'날짜 대답','time':'시각 대답','number':'숫자 대답','duration':'기간 대답','relative_time':'지금부터 시점 대답','selection':'전체 선택','wait':'망설임','reference':'맥락 대답'}
LABELS["reserve_undo"] = "되돌리기 예약"
LABELS["set_angles"] = "머리 다리 각도 함께 정하기"  # 2026-11-10 Q12
LABELS.update(reserve_angles="각도 예약", reserve_adjust="조절 예약", change_reserve_purpose="예약 자세 바꾸기", tell_listening="듣고 있는지 묻기")  # 2026-11-11 17차
LABELS.update(tell_name="이름 묻기", set_volume="말소리 크기 바꾸기")  # 2026-11-12 18차
LABELS.update(tell_reason="이유 묻기",tell_capabilities="할 수 있는 일 묻기",tell_reservations="자세 예약 묻기",tell_angles="지금 각도 묻기")
ANSWER_LABELS["purpose"] = "목적 자세 선택과 정정"
ANSWER_LABELS["order"] = "목록 순번 대답"
ANSWER_LABELS["delegate"] = "고르기 맡김"  # 2026-11-04 R4
def definitions():
    rows=[]
    for (tok,cmd),fields in SPEC.items():
        base={"token":tok,"command":cmd}
        variants=[({},LABELS.get(cmd,cmd or tok))]
        if tok=="maum_2" and cmd is None:
            variants=[]
            for typ in ANSWER_VALUES:
                for val in (ANSWER_VALUES[typ] if typ=="reference" else [None]):
                    variants.append(({"type":typ,**({"value":val} if val else {})},ANSWER_LABELS[typ]+({"choose":" 선택","keep":" 유지"}.get(val,""))))
        elif tok=="maum_2" and cmd=="request":
            variants=[({"operation":v},"대상 없는 "+l) for v,l in [("delay","미루기"),("advance","당기기"),("delete","삭제"),("skip","건너뛰기"),("cancel","취소")]]
        elif tok=="maum_3":variants=[({"reason":v},l) for v,l in [("out_of_scope","지원 밖 요청"),("app_only","앱 전용 요청"),("unclear","의도 불명확"),("one_at_a_time","한 번에 한 가지만")]+[(v,label) for v,(label,_) in ERRORS.items()]]
        elif tok=="General_Conversation":variants=[({},"일반 대화")]
        elif cmd=="adjust":variants=[({"amount_type":v},"각도 조절 "+l) for v,l in [("target","목표 각도"),("delta","추가 조절량"),("none","조절량 생략")]]
        for match,label in variants:
            for confirm in (["no","yes"] if any(n=="confirm" for n,_,_ in fields) else [None]):
                m={**base,**match,**({"confirm":confirm} if confirm else {})}
                rows.append({"id":"/".join(str(v) for v in m.values()),"label":label+({"no":" 직접 요청","yes":" 먼저 묻기"}.get(confirm,"")),"match":m,"minimum_train":None,"allocation_policy":"표현 최소 횟수 → 경계 짝 → 의도당 난이도 가중치 1:2:3","dev_initial":10,"eval_initial":10,"fields":[{"name":n,"description":d,"values":k} for n,d,k in fields]})
    return rows
ACTIONS=definitions()
def classify(out):
    err=parse(out)
    if err:raise ValueError(err)
    tok,body=out[1:].split(">(",1);body=body.split(")",1)[0]
    f=dict(x.split("=",1) for x in body.split(", ") if x)
    row={"token":tok,"command":f.pop("command",None),**f}
    matches=[a for a in ACTIONS if all(row.get(k)==v for k,v in a["match"].items())]
    if len(matches)!=1:raise ValueError((row,matches))
    return matches[0]["id"]
