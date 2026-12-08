#!/bin/bash
# 합성이 끝나면: 학습 묶음 → 학습(맥 MPS) → onnx 내보내기 → 평가
set -x
while pgrep -f synth_all.py >/dev/null; do sleep 60; done
cd ~/aihub/work && ~/aihub/tts/.venv/bin/python -I build_train.py || exit 1
cd ~/aihub/ft && cat ~/aihub/data/real_valid.jsonl ~/aihub/data/synth_valid.jsonl | awk 'NR%2==1' > ~/aihub/data/valid_small.jsonl
BS=16 LR=3e-5 EVAL=500 .venv/bin/python code/svtrain.py ~/aihub/data/train.jsonl ~/aihub/data/valid_small.jsonl exp/ft1 3000 || exit 1
.venv/bin/python -I code/export_sv.py exp/ft1/best.pt exp/ft1/onnx || exit 1
.venv/bin/python -I code/evalsv.py exp/ft1/onnx ft1
.venv/bin/python -I code/evalsv.py $HOME/Jaljayo/board-app/app/src/main/assets/models/asr board_now
echo 끝
