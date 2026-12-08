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
