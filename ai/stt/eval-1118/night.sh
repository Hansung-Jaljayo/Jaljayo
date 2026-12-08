#!/bin/bash
# 11/18 밤 받아쓰기: 붙여 읽기 합성 → 세 조건 변형 → ft1 측정 → ft2 묶음 → ft1에서 이어 학습 → 내보내기 → ft1·ft2 비교
caffeinate -i -s -w $$ &
A=~/aihub/work/asr1118; P=~/aihub/ft/.venv/bin/python; T=~/aihub/tts/.venv/bin/python
log(){ echo "$(date +%H:%M) $*"; }
log 붙여 읽기 합성 시작; cd ~/aihub/work/confuse2 && $T synth.py > synth.log 2>&1; grep -E "^끝|실패" synth.log | tail -2
cd $A || exit 1
log 변형 만들기; $P variants.py 2>&1 | grep -v -i warn | tail -1 || exit 1
log ft1 측정; $P eval_all.py ~/aihub/ft/exp/ft1/onnx ft1 > eval_ft1.txt 2>&1; head -8 eval_ft1.txt
log ft2 묶음; $P build_ft2.py || exit 1
log ft2 학습; cd ~/aihub/ft && INIT=exp/ft1/best.pt BS=4 ACC=2 LR=2e-5 EVAL=500 .venv/bin/python code/svtrain.py $A/ft2_train.jsonl ~/aihub/data/valid_small.jsonl exp/ft2 1500 > $A/train_ft2.log 2>&1 || { log 학습 실패; tail -5 $A/train_ft2.log; exit 1; }
grep "검증 손실" $A/train_ft2.log | tail -4
log 내보내기; .venv/bin/python -I code/export_sv.py exp/ft2/best.pt exp/ft2/onnx > $A/export_ft2.log 2>&1 || { log 내보내기 실패; tail -3 $A/export_ft2.log; exit 1; }
log 비교; .venv/bin/python -I code/evalsv.py exp/ft2/onnx ft2 2>&1 | grep "^ft2"
cd $A && $P eval_all.py ~/aihub/ft/exp/ft1/onnx ft1 test > cmp_ft1_test.txt 2>&1; $P eval_all.py ~/aihub/ft/exp/ft2/onnx ft2 test > cmp_ft2_test.txt 2>&1
head -8 cmp_ft1_test.txt; head -8 cmp_ft2_test.txt
log 끝
