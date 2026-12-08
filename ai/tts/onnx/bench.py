# 속도 재기(맥 CPU, onnxruntime) + back 모델 int8 동적 양자화 시험
import os, time, json
import numpy as np
from common import HERE, SR
from pipeline_onnx import sessions, synth

S = ['네, 사과 침대예요.', '머리를 삼십 도로 맞췄어요.', '내일 아침 일곱 시, 기본 알람으로 맞췄어요.',
     '시계가 맞지 않아 알람이 멈춰 있어요. 스마트폰 잘자요 앱을 켜서 연결하면 다시 울려요.', '머리나 다리를 말씀해 주세요.']
REP = 3

def run(back_name, threads):
    f, b = sessions(threads, back_name)
    synth(f, b, S[0])  # 예열
    rows = []
    for i, s in enumerate(S):
        ts = []
        for r in range(REP):
            t0 = time.perf_counter(); y = synth(f, b, s, rng=np.random.default_rng(0)); ts.append(time.perf_counter() - t0)
        sec = float(np.median(ts)); dur = len(y) / SR
        rows.append(dict(문장=i + 1, 걸린초=round(sec, 3), 소리초=round(dur, 2), RTF=round(sec / dur, 3)))
    return rows

def spec_db(y):
    import torch
    S_ = torch.stft(torch.from_numpy(y), 1024, 256, window=torch.hann_window(1024), return_complex=True).abs()
    return 20 * torch.log10(S_.clamp_min(1e-5)).numpy()

if __name__ == '__main__':
    from onnxruntime.quantization import quantize_dynamic, QuantType
    q = os.path.join(HERE, 'vits_back_int8.onnx')
    quantize_dynamic(os.path.join(HERE, 'vits_back.onnx'), q, weight_type=QuantType.QInt8)
    out = {'크기MB': {n: round(os.path.getsize(os.path.join(HERE, n)) / 1e6, 1)
                     for n in ('vits_front.onnx', 'vits_back.onnx', 'vits_back_int8.onnx')}}
    for name in ('vits_back.onnx', 'vits_back_int8.onnx'):
        for th in (1, 4):
            out[f'{name}_스레드{th}'] = run(name, th)
    # int8 vs float: 같은 잡음, 같은 길이 → 파형/스펙트럼 차이
    f, b = sessions(4); _, bq = sessions(4, 'vits_back_int8.onnx'); d = []
    for s in S:
        a = synth(f, b, s); c = synth(f, bq, s)
        d.append(dict(corr=round(float(np.corrcoef(a, c)[0, 1]), 4),
                      snr_db=round(float(10 * np.log10((a ** 2).sum() / ((a - c) ** 2).sum())), 1),
                      스펙트럼_평균차_dB=round(float(np.abs(spec_db(a) - spec_db(c)).mean()), 2)))
    out['int8_vs_float'] = d
    json.dump(out, open(os.path.join(HERE, 'bench_result.json'), 'w'), ensure_ascii=False, indent=1)
    print(json.dumps(out, ensure_ascii=False))
