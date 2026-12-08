# ONNX 경로 기준 구현: 문장 → 토큰 → front.onnx → (numpy) 길이 고치기·늘리기 → back.onnx → 소리
# 가운데 numpy 단계(durations_with_pauses, expand)가 코틀린으로 옮길 부분.
# 쓰는 법: pipeline_onnx.py "문장" 출력.wav [noise_scale] [noise_scale_w] [seed]
import os, sys
import numpy as np
import onnxruntime as ort
from common import HERE, SR, FR, ids_and_pauses

def sessions(threads=1, back='vits_back.onnx'):
    o = ort.SessionOptions(); o.intra_op_num_threads = threads; o.inter_op_num_threads = 1
    f = ort.InferenceSession(os.path.join(HERE, 'vits_front.onnx'), o, providers=['CPUExecutionProvider'])
    b = ort.InferenceSession(os.path.join(HERE, back), o, providers=['CPUExecutionProvider'])
    return f, b

def durations_with_pauses(logw, x_mask, pauses):
    """logw [1,1,T] → 정수 프레임 수 [T]. pauses = {쉼표 토큰 위치(빈칸 끼운 뒤): 초}.
    pause.py comma 와 같음: 쉼표 토큰 = round(초*86.13) 프레임, 그 양옆 빈칸 토큰 = 1 프레임."""
    w = np.ceil(np.exp(logw[0, 0]) * x_mask[0, 0]).astype(np.int64)
    for j, sec in pauses.items():
        w[j] = int(round(sec * FR)); w[j - 1] = 1; w[j + 1] = 1
    return w

def expand(m_p, logs_p, w):
    """generate_path + matmul 과 같은 일: 토큰 i 의 [192] 벡터를 w[i] 번 반복. 반환 m, logs [1,192,F], y_mask [1,1,F]"""
    idx = np.repeat(np.arange(len(w)), w)          # 프레임마다 어느 토큰인지
    if len(idx) == 0: idx = np.zeros(1, np.int64)  # 원본의 clamp_min(1) 대응(빈 경우)
    F_ = len(idx)
    m = m_p[:, :, idx]; lg = logs_p[:, :, idx]
    if w.sum() == 0: m = np.zeros_like(m); lg = np.zeros_like(lg)
    return m.astype(np.float32), lg.astype(np.float32), np.ones((1, 1, F_), np.float32)

def synth(front, back, text, noise_scale=0.667, noise_scale_w=0.8, rng=None, noise_w=None, noise_z=None):
    ids, pauses = ids_and_pauses(text)
    T = len(ids); rng = rng or np.random.default_rng(0)
    x = np.array([ids], np.int64); xl = np.array([T], np.int64)
    if noise_w is None: noise_w = rng.standard_normal((1, 2, T)).astype(np.float32)
    m_p, logs_p, logw, x_mask = front.run(None, {'x': x, 'x_lengths': xl, 'noise_w': noise_w,
                                               'noise_scale_w': np.array([noise_scale_w], np.float32)})
    w = durations_with_pauses(logw, x_mask, pauses)
    m, lg, y_mask = expand(m_p, logs_p, w)
    if noise_z is None: noise_z = rng.standard_normal(m.shape).astype(np.float32)
    audio = back.run(None, {'m': m, 'logs': lg, 'y_mask': y_mask, 'noise': noise_z,
                            'noise_scale': np.array([noise_scale], np.float32)})[0]
    return audio[0, 0]

if __name__ == '__main__':
    import soundfile as sf
    a = sys.argv[1:]
    f, b = sessions(4)
    ns = float(a[2]) if len(a) > 2 else 0.667; nsw = float(a[3]) if len(a) > 3 else 0.8
    seed = int(a[4]) if len(a) > 4 else 0
    y = synth(f, b, a[0], ns, nsw, np.random.default_rng(seed))
    sf.write(a[1], y, SR); print(round(len(y) / SR, 2), '초')
