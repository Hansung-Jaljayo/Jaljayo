# 설정 1→2→3 듣기 파일(ONNX 경로, comma 쉼, 설정마다 같은 numpy 씨앗 0)
import os, numpy as np, soundfile as sf
from common import HERE, SR
from pipeline_onnx import sessions, synth
from bench import S
NAMES = ['1_사과침대', '2_삼십도로맞춤', '3_알람맞춤', '4_시계안내', '5_머리나다리']
SET = [(0.667, 0.8), (0.333, 0.8), (0.333, 0.4)]
f, b = sessions(4); gap = np.zeros(int(0.8 * SR), np.float32)
for name, s in zip(NAMES, S):
    parts = [synth(f, b, s, ns, nsw, rng=np.random.default_rng(0)) for ns, nsw in SET]
    print(name, [round(len(p) / SR, 2) for p in parts])
    sf.write(os.path.join(HERE, f'{name}_설정1→2→3.wav'), np.concatenate([parts[0], gap, parts[1], gap, parts[2]]), SR)
