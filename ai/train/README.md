# 학습 코드

Llama-3.2-1B-Instruct에 잘자요 이름표 7개를 더해 v0.4 학습 데이터로 모델 전체를 학습하고 채점합니다.
마음AI 특강 S05의 Octopus v2 방식과 학습 설정을 따릅니다.

## 파일

| 파일 | 하는 일 |
|---|---|
| `prepare_model.py` | Llama에 이름표 7개(`<maum_0>`~`<maum_4>`, `<General_Conversation>`, `<maum_end>`)를 더해 저장 |
| `train.py` | 학습. 반복(epoch)마다 개발 1,000문장을 채점하고 제일 좋은 모델을 `best`에 남김 |
| `evaluate.py` | 저장한 모델로 개발 1,000문장이나 최종 평가 274문장 채점 |
| `common.py` | 위 셋이 같이 쓰는 것(문장 읽기, 답 만들기, 채점, 결과 파일) |
| `train.yaml` | 학습 설정(특강 S05 값) |
| `smoke.yaml` | 맥에서 코드가 도는지만 보는 설정 |
| `requirements.txt` | 설치할 것 |

학습 글은 `ai/data/scripts/build_train_text.py`가 만든 `ai/data/datasets/v0.4/train_text.jsonl`, `dev_text.jsonl`을 씁니다.

## 정한 것

- 학습 글: 질문 틀 + 문장 + ` Response:` 바로 뒤에 정답, 줄바꿈, `Function description:`, 그 이름표의 함수 설명. 맨 앞에는 Llama의 시작 표시(BOS)를 붙입니다.
- 손실은 정답과 함수 설명 부분에만 겁니다. 특강 자료에 이 내용이 없어 우리가 정했고 마음AI에 확인할 일입니다.
- 채점: 모델이 `<maum_end>`까지 만든 답이 정답 글자와 똑같으면 맞음. 기능(이름표)만 맞은 비율과 규격에 안 맞는 답 수도 따로 셉니다.
- 특강과 다른 것: deepspeed는 GPU 여러 장일 때 쓰는 것이라 뺐습니다. flash attention 대신 PyTorch 기본(sdpa)을 씁니다. 채점할 때 8bit로 줄이지 않습니다.

## 서버에서 돌리는 순서 (A100 80GB 1장 기준)

1. 맥에서 서버로 필요한 폴더만 보냅니다. 최종 평가 274문장(`v0.3-final`)은 보내지 않습니다.

```
rsync -av --exclude 'experiments/' --exclude 'v0.3-final/' --exclude 'v0.4-work/' --exclude 'train/models/' --exclude 'train/runs/' ai/ <서버>:~/jaljayo/ai/
```

2. 서버에서 설치합니다.

```
cd ~/jaljayo
pip install -r ai/train/requirements.txt
```

3. Hugging Face에 로그인합니다. Llama는 Hugging Face 사이트에서 사용 동의를 먼저 받아야 합니다.

```
huggingface-cli login
```

4. 시작 모델을 만듭니다.

```
python ai/train/prepare_model.py --src meta-llama/Llama-3.2-1B-Instruct --out ai/train/models/base
```

5. 학습합니다. 접속이 끊겨도 계속 돌도록 `nohup`으로 돌리고 기록은 `train.log`에 남깁니다.

```
nohup python ai/train/train.py --config ai/train/train.yaml --out ai/train/runs/v04-1 > ai/train/runs/v04-1.log 2>&1 &
tail -f ai/train/runs/v04-1.log
```

반복마다 `[개발 채점]` 줄이 찍힙니다. 끝나면 `ai/train/runs/v04-1/best/dev/report.md`에 기능별 점수와 틀린 문장이 있습니다.

6. `best` 폴더를 맥으로 받아 최종 평가 274문장을 맥에서 잽니다. 학습이 다 끝난 뒤 한 번만 잽니다.

```
rsync -av <서버>:~/jaljayo/ai/train/runs/v04-1/ ai/train/runs/v04-1/
python ai/train/evaluate.py --model ai/train/runs/v04-1/best --split final
```

## 맥에서 코드 시험

작은 무작위 모델로 학습 16문장, 개발 8문장만 돌려 오류가 없는지 봅니다. 점수는 의미 없습니다.

```
python ai/train/prepare_model.py --src ai/experiments/2026-09-29_lora_pilot/model/Llama-3.2-1B-Instruct-bf16 --out ai/train/models/tiny --tiny
python ai/train/train.py --config ai/train/smoke.yaml --out ai/train/runs/smoke
```

맥 GPU(MPS)에서는 sdpa의 기울기가 틀리게 나와서(2026-10-16 확인) `smoke.yaml`만 `eager`를 씁니다.
