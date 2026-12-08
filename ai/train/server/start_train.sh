#!/bin/bash
# 학습 시작: 접속이 끊겨도 계속 돌게 백그라운드로 돌리고, 20초 뒤 살아 있는지와 첫 기록을 보여 준다
# 실행(서버에서): bash ~/jaljayo/ai/train/server/start_train.sh <이름> <설정 파일> [--resume | --pause_after_epoch N]
# 예: start_train.sh measure-1 measure.yaml   (측정 실행)
#     start_train.sh v04-1 train.yaml         (본학습)
#     start_train.sh v04-1 train.yaml --pause_after_epoch 1 (첫 반복 뒤 멈춰 점검)
#     start_train.sh v04-1 train.yaml --resume (멈춘 뒤 이어 가기, 또는 학습 프로그램만 죽었을 때)
set -euo pipefail
cd ~/jaljayo
NAME=${1:?이름을 주세요. 예: v04-1}
CONFIG=${2:?설정 파일을 주세요. 예: train.yaml}
OPT=${3:-}
N=${4:-}
[[ "$NAME" =~ ^[A-Za-z0-9._-]+$ ]] || { echo "이름은 영문·숫자·.-_만 됩니다"; exit 1; }
case "$OPT" in
    "") EXTRA=() ;;
    --resume) EXTRA=(--resume) ;;
    --pause_after_epoch) [[ "$N" =~ ^[1-8]$ ]] || { echo "--pause_after_epoch 뒤에 1~8"; exit 1; }; EXTRA=(--pause_after_epoch "$N") ;;
    *) echo "세 번째 칸은 --resume 또는 --pause_after_epoch N만 됩니다"; exit 1 ;;
esac
[ -f "ai/train/$CONFIG" ] || { echo "설정 파일이 없습니다: ai/train/$CONFIG"; exit 1; }
mkdir -p ai/train/runs
LOG="ai/train/runs/$NAME.log"
nohup python3 ai/train/train.py --config "ai/train/$CONFIG" --out "ai/train/runs/$NAME" "${EXTRA[@]}" >> "$LOG" 2>&1 &
PID=$!
sleep 20
tail -n 15 "$LOG"
if kill -0 "$PID" 2>/dev/null; then echo "학습이 돌고 있습니다(PID $PID). 기록: ~/jaljayo/$LOG"; else echo "학습이 20초 안에 멈췄습니다. 위 기록을 보세요"; exit 1; fi
