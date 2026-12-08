# int8 back 이 얼마나 달라지는지 재기: 로그 멜 L1(dB). 기준선 = float 에서 소리 잡음(noise)만 다른 씨앗으로 바꿨을 때의 차이
import os, json, numpy as np, torch, soundfile as sf
from common import HERE, SR, VITS, ids_and_pauses
from pipeline_onnx import sessions, synth
from bench import S
import librosa
def mel(y):
    m = librosa.feature.melspectrogram(y=y, sr=SR, n_fft=1024, hop_length=256, n_mels=80)
    return 10 * np.log10(np.maximum(m, 1e-10))   # dB
f, b = sessions(4); _, bq = sessions(4, 'vits_back_int8.onnx'); rows = []
for i, s in enumerate(S):
    T = len(ids_and_pauses(s)[0]); nw = np.random.default_rng(0).standard_normal((1, 2, T)).astype(np.float32)
    a = synth(f, b, s, noise_w=nw, rng=np.random.default_rng(1))
    c = synth(f, bq, s, noise_w=nw, rng=np.random.default_rng(1))
    a2 = synth(f, b, s, noise_w=nw, rng=np.random.default_rng(2))
    rows.append(dict(문장=i + 1, int8_멜차_dB=round(float(np.abs(mel(a) - mel(c)).mean()), 2),
                     기준선_float잡음만다름_멜차_dB=round(float(np.abs(mel(a) - mel(a2)).mean()), 2),
                     최대진폭_float=round(float(np.abs(a).max()), 3), 최대진폭_int8=round(float(np.abs(c).max()), 3)))
    if i == 3: sf.write(os.path.join(HERE, '참고_int8비교_float→int8.wav'), np.concatenate([a, np.zeros(int(.8 * SR), np.float32), c]), SR)
json.dump(rows, open(os.path.join(HERE, 'int8_result.json'), 'w'), ensure_ascii=False, indent=1); print(rows)
