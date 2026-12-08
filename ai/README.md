# 온디바이스 AI

사용자 말을 받아 `<maum_0>(command=call, purpose=read)<maum_end>` 같은 명령 출력을 내는 모델을 만듭니다. 기본 모델은 Llama-3.2-1B-Instruct이고, 학습한 모델을 보드(QCS6490)용으로 변환해 보드 앱에서 실행합니다.

## 순서

1. **데이터 준비** (`data/`): 문장과 정답을 만들고 학습용, 개발용, 평가용으로 나눕니다.
2. **학습** (`train/`): GPU에서 학습합니다.
3. **평가** (`train/evaluate.py`): 에폭마다 검증 세트로 채점해 체크포인트를 고르고, 고른 것만 최종 시험지로 채점합니다.
4. **변환**: 양자화는 마음AI에 요청해 보드 NPU용 묶음을 받고, 보드에서 같은 시험지로 다시 채점해 검증합니다.

## 폴더

| 폴더 | 내용 |
| --- | --- |
| `spec/` | 출력 규격(`spec.py`: 명령, 칸, 허용 값, 학습 문장 뒤에 붙는 함수 설명)과 규격 검사기(`check.py`) |
| `data/` | 학습 데이터와 최종 시험지. 자세한 내용은 `data/README.md` |
| `train/` | 학습·채점 코드(`train.py`, `evaluate.py`)와 학습마다 쓴 설정(`train-v24-ans.yaml`이 최종 모델) |
| `stt/` | 받아쓰기(SenseVoice) 다시 학습, 숫자 다시 받아쓰기, 에코 제거 비교 코드 |
| `tts/` | 목소리(VITS) 학습용 문장·녹음 만들기, 보드용 변환, 시험 코드 |
| `experiments/` | 초기 실험별 데이터 버전, 설정, 점수 기록 |
| `licenses/` | 쓴 모델·코드의 라이선스 원문 |

최종 모델: 24번째 학습(`train/train-v24-ans.yaml`, 데이터 `data/datasets/v0.9-round24/`), 8에폭 중 4에폭. 최종 시험지(`data/datasets/final-exam-1098/`) 1,098문장 중 1,070문장(97.45%), 마음AI 양자화 모델을 보드 NPU에서 돌려 1,068문장(97.27%)을 맞혔습니다. 모델 파일은 저장소에 올리지 않습니다.

출력 규격의 뜻과 근거는 `docs/system-design.md`, 앱이 출력을 처리하는 규칙은 `docs/interfaces/`에 있습니다.

## Built with Llama

**Built with Llama.** 대화 모델은 Meta의 Llama 3.2 1B Instruct를 바탕으로 학습했습니다.

- Llama 3.2 is licensed under the Llama 3.2 Community License, Copyright © Meta Platforms, Inc. All Rights Reserved.
- 라이선스 전문: `ai/licenses/Llama-3.2_LICENSE.txt`, 사용 정책: `ai/licenses/Llama-3.2_USE_POLICY.md`
- 학습한 모델을 배포할 때는 라이선스에 따라 모델 이름을 "Llama"로 시작합니다. 이 저장소에는 모델 파일을 올리지 않습니다.
- 대화 틀 `ai/train/templates/octopusv2.jinja`는 Octopus-v2(Nexa AI) 프롬프트 형식을 따른 것이고, 지시 문장은 마음AI 특강 판을 그대로 씁니다.

