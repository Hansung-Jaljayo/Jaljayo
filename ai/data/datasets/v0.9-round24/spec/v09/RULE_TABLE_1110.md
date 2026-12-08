# 칸별 규칙표 (decisions-81-2026-11-10)

판정자와 문장 작성자는 이 표와 출력 꼴만 봅니다. 날짜별로 덧붙여 온 규칙(spec.py, action_policy_82.py, context_extensions.py, undo_policy.py)을 칸마다 모았습니다. 부딪히는 옛 규칙은 최신 결정으로 바꿔 적었습니다.

출력은 `<토큰>(command=…, 칸=값, …)<maum_end>` 꼴입니다. 칸은 규격 순서대로 모두 씁니다. 말하지 않은 값은 none이고, 짐작해서 채우지 않습니다.

---

## 1. 공통

### 1-1. confirm (부탁 no, 바람 yes)

| 넣는 값 | 끝맺음·꼴 |
|---|---|
| no(바로 실행) | 해 줘, 해 줄래, 해 주세요, 해 둬, 해, 할 수 있어·해 주면 안 될까(부탁 꼴), 합시다, 할래·하자(침대 동작을 직접 말할 때: 잠 자세 할래, 머리 올리자) |
| yes(먼저 묻기) | 했으면, 하면 좋겠다, 하고 싶어, 해야겠다, 해 주면 고맙겠어, 할까 해, 불평·사정만 말함, 하려는 일만 말함(책 좀 보자, 영화 한 편 볼래. 단 자세 이름을 붙이면 no: 드라마 보자 티비 자세), 숫자 두 개만 말함(set_angles) |

- 정정("아니", "말고")한 뒤의 새 요청은 마지막 값을 쓰고 confirm=yes입니다. 단 각도 숫자 두 개(set_angles)는 마지막 두 각도를 쓰고, 끝맺음으로 confirm을 정합니다.

### 1-2. 이유·불평·결과 속 값 (R1, 11/06)

넣지 않는 것: 다른 일의 시각·종류·난이도·자세 낱말.
- 열한 시에 택배가 와서 그런데 독서 자세로 해 줘 → 지금 부르기(call read). 열한 시는 택배 시각입니다.
- 조카 곱셈 숙제 도와주다 생각났는데 네 시 반 알람 지워 줘 → target_type=none. 덧셈은 숙제 이야기입니다.

넣는 것(예외 셋):
- 대상 자체: 오전 여섯 시 알람 필요 없으니까 없애 → target=06:00.
- 그 일이 일어날 날(11/06): 내일은 나도 쉬는 날이니까 알람도 같이 쉬었으면 → date=tomorrow. 날 칸이 없는 명령(자세 부르기, 조절)에서는 날짜가 예약으로 바꾸는 근거가 되지 않습니다.
- 바라는 쪽: 너무 쉬워서 시시하니까 알람 어렵게 → level=up.

### 1-3. 지금 실행과 예약의 경계

- 시각이 그 일의 시각일 때만 예약(reserve)입니다: 열한 시에 독서 자세로 바꿔 줘, 택배 오는 열한 시에 맞춰서 그때 바꿔 줘.
- 이유 속 시각·시간·숫자는 지금 실행입니다: 두 시간 걸었더니 다리가 무거워 다리 올려 줘 → adjust 지금.

---

## 2. 자세 (maum_0)

### 2-1. adjust

| 칸 | 규칙 |
|---|---|
| part | head, leg, both, none. 침대 부위 낱말: 머리, 등, 등쪽, 등판, 등받이, 헤드 = head / 다리, 발, 발쪽, 발판, 다리쪽, 다리판 = leg. "다", "전부", "평평" = both |
| direction | up, down, same(직전 방향 이어서: 좀 더, 더 가), none(말하지 않음, 보드가 물음). 각도 숫자(target)면 항상 none(R3). 단 "계속 끝까지"는 max, same |
| amount | 숫자, max(끝까지 올림), small, large, none. 아래 2-2 |
| amount_type | delta(지금보다 얼마나), target(최종 각도). 0도와 max는 target. small과 large는 delta |

- 아래 끝(끝까지 내려, 맨 아래까지, 끝까지 눕혀)은 0, target입니다. max는 올림 또는 방향 없는 끝입니다.
- 쭉 내려(부위 없음) = both, none, 0, target, confirm=no.
- 자겠다는 말만(잘래, 졸려, 잠 온다, 이제 자자) = call sleep, confirm=yes("잠 자세로 바꿀까요?"). 나중에 잘 거라는 말 = reserve sleep(11/10, 평평하게 아님).
- 방향 없는 불편(목이 불편해, 허리가 뻐근해)은 maum_2 bad입니다. 방향을 짐작하지 않습니다.
- 방향 있는 불평(머리가 너무 높아, 등이 너무 서 있어)은 그 반대쪽으로 움직이는 adjust, confirm=yes입니다. 지금 상태 불평(높아, 서 있어, 처져 있어)과 바라는 상태(높게, 세워지게)는 방향이 반대입니다.

### 2-2. 양 (R4, 11/10 넓힘)

| 값 | 낱말 |
|---|---|
| small(5도) | 좀, 조금, 살짝, 아주 조금만, 쪼금, 덜, 좀 더, 표기 변형(쫌, 쫌만, 좀만, 쬐끔, 쬐금, 쪼금만, 살짝만, 살살) |
| large(20도) | 많이, 확, 아주 많이, 꽤 많이, 팍팍, 상당히 많이, 매우 많이 |
| none(10도) | 양 말이 없음. 너무만 있으면 양이 아님 |

- 양 말이 **움직임**이나 **침대 부위**를 꾸미면 양입니다. 머리와 다리는 침대 모터를 가리킵니다.
  - 좀 내려 줘 → small / 등받이가 좀 높은 듯해 → down, small / 발 쪽이 좀 낮은 편이네 → up, small / 많이 올려 줘 → large
- 양 말이 **몸**이나 **불편**을 꾸미면 양이 아닙니다.
  - 무릎이 조금 쑤시는데 올려 줘 → none / 어깨가 많이 결려서 내려 줘 → none
  - 짝: 무릎 쑤시니까 조금 올려 줘 → small / 어깨 결리니까 많이 내려 줘 → large
- 첫 문장(앞 절)으로 정합니다. 덜 세워, 덜 올라갔으면 → down, small. 덜 눕혀 → up, small.

### 2-3. set_angles (11/10 새 명령, 숫자 두 개)

칸: purpose, head, leg, confirm.
- 각도가 두 개 이상이면 **맨 마지막 두 각도**를 씁니다.
- 두 각도에 부위 말이 붙으면 그 부위대로, 없으면 앞이 머리, 뒤가 다리입니다.
  - 삼십 이십 해 줘 → head=30, leg=20, confirm=no
  - 이십 삼십도로 하지 말고 다리 삼십 머리 이십으로 해 줘 → head=20, leg=30, no
  - 십오 이십 말고 사십 십 → head=40, leg=10, yes(숫자만)
- "도"는 있어도 없어도 같습니다. 침대가 각도를 물은 뒤(몇 도로 맞출까요) 숫자 두 개로 답하면 confirm=no. 그 밖에 숫자만 말하면 confirm=yes, 해 줘·바꿔 줘·맞춰 줘가 있으면 no입니다.
- 자세 이름이 붙으면 그 자세의 저장값만 바꿉니다(침대는 안 움직임): 독서 이십 삼십 → purpose=read, yes / 독서 이십 삼십 해 줘 → read, no.
- 각도가 하나면 adjust 그대로입니다(부위 없으면 part=none).

### 2-4. 나머지 자세 명령

| 명령 | 규칙 |
|---|---|
| call | 저장한 자세로 옮기기. 전에 쓰던 휴식 자세로 또 해 줘, 잘 때 쓰려고 만들어 둔 자세로 가자 = call(되돌리기 아님) |
| set_default | 지금 각도를 자세로 저장. 저장해, 기억해, 간직해, 담아 둬, 찜해, 외워 둬, 등록해, 넣어 줘 |
| reset_default | 저장값을 되돌림(침대는 안 움직임). to=factory(처음·기본·공장 값), previous(바로 전에 저장된 값). purpose=all은 전부라고 말할 때만 |
| undo | 침대 각도를 예전 모양으로. destination=previous(바로 전), saved(마지막에 부른 자세), factory. part는 말한 부위만 |
| reserve / change_reserve / cancel_reserve / reserve_undo | 앞일 시각이 그 동작의 시각일 때. 24시간 넘으면 maum_3 reservation_time_exceeded. 잠 예약 = sleep |
| cancel_target_move | 방금 시작한 목표 이동 취소 |
| 멈춤 | 멈춰, 그만, 잠깐만(움직이는 중), 움직이지 마, 그대로 둬 = maum_2 reference keep |

---

## 3. 알람 (maum_1)

### 3-1. 기존 알람 고르기 칸

| 칸 | 규칙 |
|---|---|
| target | 고를 알람의 시각, all(전부라고 할 때), none |
| target_ampm | am, pm. 시각 없이 "새벽 알람" = dawn(0시에서 5시), "아침 알람" = morning(6시에서 11시). "오전 알람" = am |
| target_days | 고를 알람의 요일 |
| target_type | 고를 알람의 지금 종류(basic 소리, question 덧셈, leave_bed 침대에서 나와야 꺼짐). 그 종류가 대상일 때만 |
| target_order | 마지막으로 읽어 준 목록의 순서(index_N, last). 목록 맨 위 = index_1, 맨 아래 = last |

### 3-2. 새 알람(set)

- repeat: weekly(매주) 또는 none(한 번만 울림, "한 번만, 이번만"도 none. once는 없음, 11/10).
- date / repeat / days: 요일 + 한 번짜리 사정(결혼식, 검진, 비행기, 시험, 약속) → 그날 한 번(date). "이번·만·다음 주" → 한 번. 요일만, "매주", "마다" → 매주(repeat=weekly).
- 날 수만 말하면 날짜입니다: 하루 뒤 = tomorrow, 이틀 = +2, 사흘 = days_3. 시각이 없으면 보드가 묻습니다. 지금부터 이틀 지나면 깨워 → date=+2, time=none.
- 시간·분으로 말한 상대 시각은 24시간까지입니다. 넘거나 날과 시간을 섞으면 maum_3 alarm_time_expression_invalid.
- 자정, 밤 열두 시 = 24:00, ampm=none. 정오 = pm 12:00.

### 3-3. 바꾸기·끄기

| 명령 | 규칙 |
|---|---|
| change_time | 기존 알람 시각이 문제라는 불평 + 바랄 시각(일곱 시 반은 빠듯해 여덟 시쯤이면 좋겠어) = target=기존, time=바랄 시각, yes |
| change_type | 기존 종류 불평 + 바랄 종류 |
| change_level | 지금 난이도 불평은 반대쪽(너무 어려워 → down, 시시해 → up). 단계 이름은 그대로(쉬움·한 자리 = one, 어려움·두 자리 = two). 덧셈·계산·문제를 말하면 target_type=question |
| scope | once(그날만·이번만·딱 오늘만·계속은 말고), always(앞으로·계속), none(말하지 않음) |
| skip | 정한 범위만 안 울림. 다음 한 번(이번만) = 칸 모두 none. 그다음부터 원래대로 = skip |
| off | 다시 켤 때까지 끔. 꺼 둔 채로 두고 싶어 = off, yes |
| enable | 다시 켬 |
| delete | 지움. "알람 취소해", "없어지면 좋겠어", "없애"도 지움 |
| delay_active | 지금 울리는 알람 미루기 |

- 덧셈 알람 문제를 묻는 중 "꺼", "그만 울려" → off(칸 none, confirm=no). 보드가 문제를 풀어야 꺼진다고 답합니다.
- 알람이 필요 없다(11/09): 하루·한 번이면 skip yes, 계속이면 off yes(action_policy_82 그대로).

---

## 4. 대답 (maum_2)

| type | 규칙 |
|---|---|
| yes | 제안에 동의. 좋아, 그걸로 해 줘, 방금 네 말대로 해, 제안한 그대로 부탁해 = yes(R5) |
| reference keep | 그대로 둬, 이대로 있어, 지금 모양 유지, 멈춰 |
| delegate | 알아서 해, 네가 정해, 아무거나, 네가 골라 |
| no / cancel | 내용 거절은 no, 지금 질문·일을 끝내면 cancel. 알람 질문(끌까요 등) 뒤 "아니 그냥 둬, 그대로 둬"는 no |
| unclear / wait | 아직 모르겠어·딱히 정한 건 없어 = unclear, 생각 중 = wait |
| bad | 방향 없는 불편 |
| part | head, leg, both. 침대 부위 낱말은 2-1과 같음(등판 = head, 발판 = leg). 부위 질문 뒤 "둘 다" = both |
| selection | 알람 목록 뒤 "둘 다", "전부", "다" = all |
| order | 순서 대답(두 번째 거 = index_2, 마지막 거 = last) |
| ampm | 알람 질문 뒤 "오전이요, 점심 전" = type=ampm(select_alarm 아님) |
| time | 오전·오후·낮·저녁을 말하면 am_/pm_ 꼴(낮 세 시 사십 분 = pm_03:40) |
| 값 대답 | time, date, number(라고 했어요 포함), duration, relative_time, scope, purpose, ampm |

- 대답 뒤에 덧붙인 말(휴식 자세요 좀 누워 있으려고요)은 앞 질문의 대답 그대로입니다.

---

## 5. 처리 불가 (maum_3)

out_of_scope(침대가 못 하는 일: 불 꺼 줘, 음악 틀어 줘, 옷 다려 줘), app_only(앱에서만: 벨소리 바꾸기), unclear(무엇을 할지 모름), reservation_time_exceeded, alarm_time_expression_invalid.

---

## 6. 정보 (maum_4)

| 명령 | 규칙 |
|---|---|
| tell_time | 지금 몇 시야, 혼잣말 꼴(벌써 동틀 때 됐나, 아직 한 시 전인가). 시각이 든 감상(어느덧 한 시가 지났네)은 잡담 |
| tell_angles | part=head·leg(한 부위), none(둘 다·없음). purpose=read·tv·rest·sleep(그 자세 각도), none(지금 각도). 자세와 부위를 함께 말하면 둘 다 넣음(독서 자세 다리는 몇 도야 = part=leg, purpose=read). 묻는 꼴: 몇 도야, 몇이야, 몇 도로 돼 있어, 각도 알려 줘, 얼마야, 어떻게 돼. 묻기만 하면 침대가 안 움직입니다(독서 각도 알려 줘 = tell_angles, call 아님) |
| tell_alarms | date, days, target_type(물은 알람 종류. 종류 낱말이 이유 속에만 있으면 none) |
| tell_reservations | 예약이 언제쯤 바뀌어, 얼마나 남았어 |
| tell_capabilities | 뭐 할 수 있어, 이건 어떻게 쓰는 거야, 그 알람은 어떻게 깨우는 거야 |
| tell_reason / repeat_last | 왜 그랬어 / 뭐라고 |

---

## 7. 잡담 (General_Conversation)

- 지금 상태가 좋다는 말, 일상 불평, 지난 일 이야기(허리 펴고 누우니까 좋네, 쉬는 날 늦잠이 제일이야).
- 바람이 드러나거나(했으면 좋겠다, 하고 싶어) 침대 자세 불편이면 잡담이 아니라 제안(confirm=yes)입니다.
- 보드는 아무것도 바꾸지 않고 안내 한 줄을 말합니다.
