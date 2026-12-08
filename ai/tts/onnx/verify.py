# 확인: (1) 쉼 규칙이 pause.py 원본과 같은지 (2) torch_ref 가 pause.py 실행 결과와 같은지
#       (3) 같은 잡음으로 파이토치 vs ONNX 비교 (4) 0_변환확인 파일 만들기
import os, re, subprocess, json
import numpy as np, soundfile as sf, torch
from common import HERE, VITS, CKPT, SR, load_net, torch_ref, build
from pipeline_onnx import sessions, synth

S = ['네, 사과 침대예요.', '머리를 삼십 도로 맞췄어요.', '내일 아침 일곱 시, 기본 알람으로 맞췄어요.',
     '시계가 맞지 않아 알람이 멈춰 있어요. 스마트폰 잘자요 앱을 켜서 연결하면 다시 울려요.', '머리나 다리를 말씀해 주세요.']
res = {}

# (1) pause.py 의 build 를 원본 소스 그대로 실행해 비교
src = open(os.path.join(VITS, 'pause.py'), encoding='utf-8').read().split('\nhps =')[0]
ns = {}; exec(compile(src, 'pause.py', 'exec'), ns)
same = all(ns['build'](s, 'comma')[0] == build(s)[0] and
           {k: v for k, (_, v) in ns['build'](s, 'comma')[1].items()} == build(s)[1] for s in S)
res['쉼규칙_pause.py와_같음'] = same
res['쉼표시'] = [ns['build'](s, 'comma')[2] for s in S]

net = load_net()
# (2) pause.py 를 실제로 돌린 결과와 torch_ref(seed 0) 비교 — 문장 4
tmp = os.path.join(HERE, '_pause_py_s4.wav')
subprocess.run([os.sys.executable, 'pause.py', CKPT, tmp, 'comma', S[3]], cwd=VITS, check=True, capture_output=True)
a_p, _ = sf.read(tmp); os.remove(tmp)
a_r = torch_ref(net, S[3])[0]
res['pause.py실행_vs_torch_ref'] = dict(len=[len(a_p), len(a_r)],
    maxabs=float(np.abs(a_p - np.clip(a_r, -1, 1)).max()) if len(a_p) == len(a_r) else None)

# (3) 같은 잡음 ONNX vs 파이토치
f, b = sessions(4)
def cmp(x, y):
    if len(x) != len(y): return dict(len=[len(x), len(y)], 비고='길이 다름')
    return dict(len=len(x), maxabs=float(np.abs(x - y).max()), corr=float(np.corrcoef(x, y)[0, 1]),
                snr_db=float(10 * np.log10((x ** 2).sum() / max(((x - y) ** 2).sum(), 1e-20))))
res['비교'] = {}
for i in (0, 2, 3):
    for tag, nsc, nsw in (('설정1(0.667,0.8)', 0.667, 0.8), ('잡음0(0,0)', 0.0, 0.0)):
        at, nw, nz, Fr = torch_ref(net, S[i], nsc, nsw, seed=0)
        ao = synth(f, b, S[i], nsc, nsw, noise_w=nw.numpy(), noise_z=nz.numpy())
        res['비교'][f'{i+1}_{tag}'] = cmp(at, ao)
        if i == 3 and tag.startswith('설정1'): c_t, c_o = at, ao

# (4) 0_변환확인: 파이토치(pause.py 경로, 설정1, seed 0) → 0.8초 → ONNX(같은 잡음)
gap = np.zeros(int(0.8 * SR), np.float32)
sf.write(os.path.join(HERE, '0_변환확인_파이토치→ONNX.wav'), np.concatenate([c_t, gap, c_o]), SR)
json.dump(res, open(os.path.join(HERE, 'verify_result.json'), 'w'), ensure_ascii=False, indent=1)
print(json.dumps(res, ensure_ascii=False, indent=1))
