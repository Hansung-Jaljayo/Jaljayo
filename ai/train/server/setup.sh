#!/bin/bash
# 서버 준비: 파이썬·GPU·PyTorch 확인, 학습 도구 설치, 학습에 쓰는 부품이 실제로 불러지는지 확인
# 하나라도 기대와 다르면 그 자리에서 멈춥니다
# 실행(서버에서): bash ~/jaljayo/ai/train/server/setup.sh
set -euo pipefail
cd ~/jaljayo
echo "파이썬: $(command -v python3)"
python3 - <<'PY'
import sys, torch
print('venv' if sys.prefix != sys.base_prefix else '시스템 파이썬', sys.version.split()[0])
print('torch', torch.__version__, 'CUDA', torch.version.cuda)
if not torch.cuda.is_available(): sys.exit('GPU를 못 찾았습니다. 멈춥니다')
if not torch.__version__.startswith('2.8'): sys.exit('템플릿 이름(torch 2.8)과 실제 torch 버전이 다릅니다. 멈춥니다')
print('GPU', torch.cuda.get_device_name(0), round(torch.cuda.get_device_properties(0).total_memory / 1e9), 'GB')
PY
# torch는 템플릿에 깔린 것을 그대로 쓴다(다시 설치하지 않음)
PKG="transformers==4.47.1 accelerate==1.1.1 safetensors pyyaml"
if ! python3 -m pip install -q $PKG 2> /tmp/pip_err.txt; then
    if grep -q externally-managed-environment /tmp/pip_err.txt; then
        echo "시스템 파이썬 보호(PEP 668) 때문에 막혀서 우회 옵션으로 다시 설치합니다"
        python3 -m pip install -q --break-system-packages $PKG
    else
        cat /tmp/pip_err.txt; echo "설치 실패. 멈춥니다"; exit 1
    fi
fi
# 충돌 검사: 우리 학습에 쓰는 패키지가 걸리면 멈추고, 템플릿에 원래 있던 다른 패키지 충돌은 보여 주기만 한다
if ! python3 -m pip check > /tmp/pip_check.txt 2>&1; then
    cat /tmp/pip_check.txt
    if grep -i -E "^(torch|transformers|accelerate|tokenizers|huggingface-hub|safetensors|numpy|pyyaml) " /tmp/pip_check.txt; then
        echo "학습에 쓰는 패키지에 충돌이 있습니다. 멈춥니다"; exit 1
    fi
    echo "(위 충돌은 학습에 쓰지 않는 패키지라 넘어감)"
fi
python3 - <<'PY'
import sys; sys.path.insert(0, 'ai/train')
import torch, transformers, accelerate, common, train
from transformers import Trainer, LlamaForCausalLM
x = torch.ones(1024, 1024, device='cuda', dtype=torch.float16)
m = (x @ x).float().mean().item()  # 칸마다 1024가 나와야 한다
if m != 1024: sys.exit(f'GPU 계산 결과가 이상합니다({m}). 멈춥니다')
print('GPU 계산 OK', m)
print('transformers', transformers.__version__, 'accelerate', accelerate.__version__, '학습 코드 불러오기 OK')
PY
df -h ~ | tail -1
echo "준비 끝"
