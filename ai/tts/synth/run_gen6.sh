#!/bin/bash
# 서버에서: 목소리 자료 다시 만들기(멈추면 이어서). 3=메모리 부족→묶음 반, 4=다시 할 문장 남음
cd /workspace/tts/gen6; DIV=1
for k in $(seq 1 12); do
  DIV=$DIV python3 gen_r6.py; c=$?
  [ $c -eq 0 ] && { echo 생성끝; exit 0; }
  [ $c -eq 3 ] && DIV=$((DIV*2))
done
