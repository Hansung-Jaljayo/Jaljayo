#!/bin/bash
# 시작 모델 받기: Hugging Face 토큰을 화면에 안 보이게 입력받아 이 명령 안에서만 쓰고 버린다(파일에 저장하지 않음)
# 실행(맥 터미널에서 직접): ssh -t runpod-jaljayo 'bash ~/jaljayo/ai/train/server/get_model.sh'
set -euo pipefail
cd ~/jaljayo
trap 'echo; echo "끝났습니다. 성공이든 실패든 이제 Hugging Face 설정(Access Tokens)에서 토큰을 지워 주세요."' EXIT
read -rsp "Hugging Face 토큰을 붙여 넣고 엔터(화면에 안 보임): " HF_TOKEN; echo
export HF_TOKEN
# 8차부터 Instruct판 + octopusv2 대화 틀(2026-11-03 결정)
python3 ai/train/prepare_model.py --src meta-llama/Llama-3.2-1B-Instruct --out ai/train/models/instruct
unset HF_TOKEN
echo "모델 준비 성공"
