# 보드 목소리(TTS) 학습·내보내기 코드

보드가 하는 대답 문장을 정해진 목소리로 합성해 학습 자료를 만들고, VITS로 작은 목소리 모델을 학습해 ONNX로 내보낸 코드와 문장 목록입니다.

| 폴더 | 내용 |
| --- | --- |
| `sentences/` | 보드 대답 문장 목록. `sents_10k_1117.jsonl`(10,174문장), `sents_1118.jsonl`, `sents_r6.jsonl`, 보드 대답 빈도(`all_replies.tsv`), 들어 보기용 문장 |
| `synth/` | 학습용 소리 합성(`gen10k.py`, `gen1118.py`, `gen_r6.py`)과 받아쓰기로 확인, 잡음·리듬 시험 |
| `fix/` | 합성 결과 중 받아쓰기로 틀린 것을 다시 만드는 코드 |
| `vits-changes/` | VITS(github.com/jaywalnut310/vits, 커밋 2e561ba, MIT)에 우리가 바꾼 부분. `vits_text.patch`(한국어 글자 처리), 새로 만든 `infer_mac.py`, `pause.py`, `say.py`, 설정 `configs_jjy.json`, 학습 목록 `jjy_train.txt`, `jjy_val.txt` |
| `onnx/` | 학습한 VITS를 앞·뒤 두 개의 ONNX로 나눠 내보내고 확인·속도 측정하는 코드(`README.txt`에 결과) |
| `gap/` | 문장 사이 쉼(틈) 재기 |
| `bench/` | 보드 속도 측정용 문장과 코드 |

- 합성한 녹음, 체크포인트, ONNX 모델은 넣지 않았습니다(별도 전달).
- 서버 접속 정보가 들어 있던 실행 스크립트는 뺐습니다. 코드 안 경로(`/workspace/...`, `$HOME/aihub/...`)는 원래 작업 환경 기준입니다.
- 외부 모델·코드 라이선스 정리는 `ai/licenses/`에 있습니다.
