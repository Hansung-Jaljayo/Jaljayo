#!/bin/bash
# 이어 하기 시험(1~2분): 작은 무작위 모델로 1번째 반복 저장 직후 강제 종료 → --resume → 2번째 반복까지 끝나는지 확인
# 한 반복은 2걸음(16문장 ÷ 4 ÷ 2)이라 강제 종료 때 저장본은 2걸음, 끝나면 4걸음이어야 한다
# 이어 한 쪽에서 1번째 반복 채점이 다시 나오면 첫 반복을 다시 돈 것이므로 실패
# fp16 설정이면 fp16 보정값(GradScaler)이 저장되고 같은 값으로 되돌아오는지도 본다
# get_model.sh 다음에 돌립니다(글자 사전을 models/base에서 빌려 씀)
# 실행(서버에서): bash ~/jaljayo/ai/train/server/resume_test.sh
set -euo pipefail
cd ~/jaljayo
CONFIG=ai/train/resume_test.yaml
OUT=ai/train/runs/resume-test
TINY=ai/train/models/resume-test-tiny   # 이 시험 전용 폴더. 이 두 폴더만 만들고, 통과하면 지운다
# 시험 폴더가 이미 있으면 다른 시험이 돌고 있거나 지난 시험이 실패해 남은 것이므로 멈춘다
for d in "$OUT" "$TINY"; do
    [ ! -e "$d" ] || { echo "시험 폴더가 이미 있습니다: $d (다른 시험이 돌고 있지 않으면 지우고 다시: rm -rf $OUT $TINY)"; exit 1; }
done
python3 ai/train/prepare_model.py --src ai/train/models/base --out "$TINY" --tiny
set +e
python3 ai/train/train.py --config "$CONFIG" --out "$OUT" --crash_after_epoch 1 2>&1 | tee /tmp/resume_stage1.log
CODE=${PIPESTATUS[0]}
set -e
[ "$CODE" = 3 ] || { echo "1단계가 예상과 다르게 끝났습니다(코드 $CODE)"; exit 1; }
[ -d "$OUT/checkpoint-2" ] || { echo "1단계 저장본(checkpoint-2)이 없습니다"; exit 1; }
# 이어 한 뒤 모델이 실제로 바뀌었는지 비교하려고 1단계 모델을 따로 둔다(checkpoint-2는 다음 저장 때 지워짐)
cp "$OUT/checkpoint-2/model.safetensors" "$OUT/stage1_model.safetensors"
echo "--- 1단계 끝(일부러 강제 종료). 이제 이어 하기"
python3 ai/train/train.py --config "$CONFIG" --out "$OUT" --resume 2>&1 | tee /tmp/resume_stage2.log
python3 - "$CONFIG" <<'PY'
import json, os, re, sys, yaml
out = 'ai/train/runs/resume-test'
log = open('/tmp/resume_stage2.log').read()
log1 = open('/tmp/resume_stage1.log').read()
fp16 = yaml.safe_load(open(sys.argv[1]))['precision'] == 'fp16'
ep = [x['epoch'] for x in json.load(open(f'{out}/scores.json'))]
final = json.load(open(f'{out}/checkpoint-4/trainer_state.json'))['global_step'] if os.path.exists(f'{out}/checkpoint-4') else None
checks = {
    '채점한 반복이 1, 2': ep == [1, 2],
    '마지막 저장본이 4걸음': final == 4,
    '이어 한 쪽에서 1번째 반복을 다시 채점하지 않음': '1번째 반복' not in log,
    '이어 한 쪽에서 2번째 반복 채점함': '2번째 반복' in log,
    'best 모델과 점수 있음': os.path.exists(f'{out}/best/model.safetensors') and os.path.exists(f'{out}/best/score.json'),
}
if fp16:  # fp16 보정값: 1단계 마지막 저장 값과 2단계에서 되돌린 값이 같아야 한다
    saved = re.findall(r'\[저장\] fp16 보정값 scale=(\S+)', log1)
    loaded = re.findall(r'\[이어 하기\] fp16 보정값 되돌림 scale=(\S+)', log)
    checks['fp16 보정값이 저장되고 같은 값으로 되돌아옴'] = bool(saved) and loaded == saved[-1:]
    checks['마지막 저장본에도 fp16 보정값 있음'] = os.path.exists(f'{out}/checkpoint-4/scaler.pt')
    checks['되돌린 보정값 전체가 저장값과 같음'] = '(전체 상태 일치)' in log
else:
    print('(CPU 시험이라 fp16 보정값 검사는 건너뜀. 서버에서 확인)')
# fp16은 숫자가 넘치면 그 걸음을 건너뛸 수 있으므로, 이어 한 뒤 모델 숫자가 실제로 바뀌었는지 본다
from safetensors.torch import load_file
a, b = load_file(f'{out}/stage1_model.safetensors'), load_file(f'{out}/checkpoint-4/model.safetensors')
checks['이어 한 뒤 모델이 실제로 바뀜'] = a.keys() == b.keys() and any(not a[k].equal(b[k]) for k in a)
for k, v in checks.items(): print('OK ' if v else '실패', k)
sys.exit(0 if all(checks.values()) else '이어 하기 시험 실패')
PY
echo "이어 하기 시험 통과"
rm -rf "$OUT" "$TINY"
