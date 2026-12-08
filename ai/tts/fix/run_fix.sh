# 멈추지 않게: 메모리가 넘치면(코드 3) 묶음을 반으로 줄여 새로 띄운다. FIX_DONE이 생기면 끝
cd /workspace/t10k
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
BS=8
for k in $(seq 1 20); do
  BS=$BS python fix_loop_server.py >> fix_run.log 2>&1; c=$?
  [ -f FIX_DONE ] && break
  if [ $c -eq 3 ] && [ $BS -gt 1 ]; then BS=$((BS/2)); fi
  echo "새로 띄움 $k (코드 $c, 묶음 $BS)" >> fix_run.log; sleep 3
done
[ -f FIX_DONE ] || echo "실패" > FIX_DONE
