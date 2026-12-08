# 현재 판: time-target-context-2026-10-24

현재 규격은 `spec.py`, `context_extensions.py`, `check.py`, `explain.py`, `actions.py`이며 의도는 72종입니다. `docs/time-target-context-1024.md`를 참조합니다. 이전 형식의 학습·개발·평가는 마이그레이션과 의미 검수 전 최신 검사기로 채점하지 않습니다. 아래 내용은 과거 기록입니다.

---

최신 보완: `docs/context-reference-handoff-1019.md`. revision은 `context-reference-2026-10-19`이며 이전 자세 동의 규칙도 유지합니다.

# 최신 상태 — 자세 실행 동의 규칙 반영

revision: `posture-consent-2026-10-19`. 이전 학습 수정안은 재검토 전 합칠 수 없습니다. 새 지침: `docs/posture-consent-handoff-1019.md`. 검토 후보 3,531개는 오류 개수가 아니며, 기존 의미 수정도 유지하면서 확인 여부를 판단합니다. 이번 추가분 173개 중 25개도 확인 필드 검토 대상입니다. 기존 학습·개발·평가 정답은 아직 바꾸지 않았습니다.

# v0.7 명시적 선택 규격

기존 v0.6 파일은 보존합니다. ai/spec을 Python 검색 경로에 넣고 v07.spec / v07.check / v07.explain을 가져옵니다. legacy_*.py는 이 판을 만들 때 보존한 v0.6 기준이며, 향후 구판 수정에 따라 새 규격이 조용히 바뀌지 않게 분리했습니다. 새 이름표는 없습니다.

규격 구현은 완료했지만 학습 자료의 의미 검토와 보드 실행기는 별도입니다. 기존 학습/채점 기본 경로는 v0.6을 사용합니다. v0.7 모델을 실제 학습·채점·보드 적용할 때 버전을 명시적으로 연결해야 합니다.

검증: python3 ai/data/scripts/test_v07.py
정답 모양 생성: python3 ai/data/scripts/build_answers_v07.py
학습 검토 목록: python3 ai/data/scripts/build_v07.py

기술 계약: docs/voice-change-design-1019.md
학습 담당 전달: docs/voice-change-handoff-1019.md


## 2026-10-25 정답 규격 변경 — 1단계만 완료

현행 판: level-unified-clock-filter-2026-10-25.
- maum_2 type=level 삭제. 한 자리로/두 자리로/더 어렵게/더 쉽게 모두 maum_1 change_level, level=one/two/up/down으로 통합. 명시 알람/문제/대상 없는 말은 context=required, 유효 맥락 없으면 처리 불가. 알람 영역이나 대상이 명시되면 context=alarm, 대상 미정이면 확인한다.
- 날짜만 변경한다는 요청도 기존 시각 유지(time_type=keep). 단순 날짜 지정과 구별하며 실제 24시간 제한은 보드가 확인한다.
- tell_alarms의 정답 항목은 date, days 순서. 날짜와 반복 요일을 보존하고 모두 none이면 전체 안내. 이번 주말은 date=this_weekend. 두 조건을 명시하면 교집합, 일치 없음이면 없다고 안내한다.
- 앞으로 예약하는 오늘 자정은 date=today,time=24:00,ampm=none,time_type=absolute. 오늘 끝/내일 00:00이며 24시간 뒤라는 상대 시간과 다르다.

검사: scripts/test_schema_1025.py 6개 통과. 코드 형식과 설명/규칙의 일관성 검사이며 자연어 모델·보드 실행 검증은 아니다.
이번 요청 범위는 정답 규격이다. 의도 목록/설계서/대응표/자료 생성기/학습·개발·평가 개별 정답은 아직 이전 판이며 후속 갱신이 필요하다. 새 규격으로 기존 자료를 그대로 채점하면 안 된다.
