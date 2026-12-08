#!/bin/bash
# 학습(메모리 줄인 설정) → onnx 내보내기 → 평가
cd ~/aihub/ft
BS=4 ACC=2 LR=3e-5 EVAL=500 .venv/bin/python code/svtrain.py ~/aihub/data/train.jsonl ~/aihub/data/valid_small.jsonl exp/ft1 3000 || exit 1
.venv/bin/python -I code/export_sv.py exp/ft1/best.pt exp/ft1/onnx || exit 1
.venv/bin/python -I code/evalsv.py exp/ft1/onnx ft1
.venv/bin/python -I code/evalsv.py $HOME/Jaljayo/board-app/app/src/main/assets/models/asr board_now
echo 끝
