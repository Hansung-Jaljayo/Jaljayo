# 보드 통째 녹음으로 에코 제거(WebRTC AEC3) 실험
# 1) 보드가 말한 문장을 보드와 같은 설정으로 다시 만들어(기준 소리) 말 시작 위치에 놓는다
# 2) 마이크 소리에서 기준 소리를 뺀다
# 3) 보드 말 구간에서 남은 소리 크기·받아쓰기, 사람 말을 겹쳐 넣은 구간에서 사람 말이 살아나는지 본다
import numpy as np, soundfile as sf, sherpa_onnx as so, os, re, sys, json
from scipy.signal import resample_poly
from livekit import rtc
SR = 16000; C = os.path.expanduser('~/GoodNight/ai-training-v5/reports/next-step-1107/round22/board_archive_1115/cont/cont-1115-165326')
mic = np.fromfile(C + '.pcm', dtype='<i2').astype(np.float32) / 32768.0
ev = [l.rstrip('\n').split('\t') for l in open(C + '.events.tsv')][1:]
segs = []; last = ''
for s, w, t in ev:
    if t.startswith('들음'): last = t.split('→')[-1].strip()
    elif t == '보드 말 시작': st = int(s)
    elif t == '보드 말 끝': segs.append((st, int(s), last))
D = 'board-app/app/src/main/assets/models/tts_st'
tts = so.OfflineTts(so.OfflineTtsConfig(model=so.OfflineTtsModelConfig(supertonic=so.OfflineTtsSupertonicModelConfig(
    duration_predictor=f'{D}/duration_predictor.int8.onnx', text_encoder=f'{D}/text_encoder.int8.onnx', vector_estimator=f'{D}/vector_estimator.int8.onnx',
    vocoder=f'{D}/vocoder.int8.onnx', tts_json=f'{D}/tts.json', unicode_indexer=f'{D}/unicode_indexer.bin', voice_style=f'{D}/voice.bin'), num_threads=4)))
sys.path.insert(0, os.path.expanduser('~/aihub/ttsgap'))
def comma(w, sr, k):
    if k == 0: return w
    hop = sr // 100; n = len(w) // hop; e = np.array([np.sqrt(np.mean(w[i*hop:(i+1)*hop]**2)) for i in range(n)]); th = 0.03 * e.max()
    idx = np.where(e > th)[0]; runs = []; i = idx[0]
    while i <= idx[-1]:
        if e[i] <= th:
            j = i
            while j <= idx[-1] and e[j] <= th: j += 1
            runs.append((i, j)); i = j
        else: i += 1
    pick = sorted(sorted(runs, key=lambda r: -(r[1]-r[0]))[:k]); out = []; fr = 0
    for a, b in pick:
        a *= hop; b *= hop; mid = (a+b)//2; need = int(sr*(0.4 if k == 1 else 0.15)) - (b-a); out += [w[fr:mid], np.zeros(max(need, 0), np.float32)]; fr = mid
    out.append(w[fr:]); return np.concatenate(out)
def trim(w, head, tail, sr):
    th = 0.03 * np.abs(w).max(); keep = sr // 50; nz = np.where(np.abs(w) > th)[0]
    a = max(0, nz[0] - keep) if head else 0; b = min(len(w), nz[-1] + keep) if tail else len(w); return w[a:b]
def board_audio(text):
    parts = [p for p in re.split(r'(?<=[.?!])\s+', text.strip()) if p]; out = []
    for i, p in enumerate(parts):
        g = so.GenerationConfig(); g.sid = 2; g.speed = 1.05; g.num_steps = 8; g.extra = {'lang': 'ko', 'seed': '7'}
        a = tts.generate(p, g); w = comma(np.array(a.samples, np.float32), a.sample_rate, p.count(','))
        w = trim(w, i > 0, i < len(parts) - 1, a.sample_rate); out.append(w)
        out.append(np.zeros(a.sample_rate // 5 if i == len(parts) - 1 else int(a.sample_rate * 0.15), np.float32))
    return resample_poly(np.concatenate(out), SR, a.sample_rate).astype(np.float32)
far = np.zeros_like(mic)
for st, en, text in segs:
    r = board_audio(text); far[st:st + len(r)] += r[:len(far) - st]
    print(f'보드 말 {st/SR:7.2f}초 {len(r)/SR:.2f}초(기록 {(en-st)/SR:.2f}초): {text}')
asr = so.OfflineRecognizer.from_sense_voice('board-app/app/src/main/assets/models/asr/model.int8.onnx',
    'board-app/app/src/main/assets/models/asr/tokens.txt', num_threads=4, language='ko', use_itn=False)
def stt(a):
    s = asr.create_stream(); s.accept_waveform(SR, a); asr.decode_stream(s); return s.result.text.strip()
def aec(near, farx, delay=0):
    apm = rtc.AudioProcessingModule(echo_cancellation=True, noise_suppression=False, high_pass_filter=True)
    if delay: apm.set_stream_delay_ms(delay)
    out = np.zeros_like(near); F = SR // 100
    for i in range(0, len(near) - F, F):
        fr = rtc.AudioFrame.create(SR, 1, F); np.copyto(np.frombuffer(fr.data, dtype=np.int16), (np.clip(farx[i:i+F], -1, 1) * 32767).astype(np.int16))
        apm.process_reverse_stream(fr)
        nr = rtc.AudioFrame.create(SR, 1, F); np.copyto(np.frombuffer(nr.data, dtype=np.int16), (np.clip(near[i:i+F], -1, 1) * 32767).astype(np.int16))
        apm.process_stream(nr); out[i:i+F] = np.frombuffer(nr.data, dtype=np.int16) / 32768.0
    return out
def db(x): return 10 * np.log10(np.mean(x ** 2) + 1e-12)
# 사람 말 하나(겹침 실험용): "머리를 삼십도로 올려줘"가 들린 때(3337216) 앞 구간
u0 = 3337216; user = mic[u0 - int(2.6 * SR): u0 - int(0.45 * SR)].copy()
print('겹쳐 넣을 사람 말 받아쓰기:', stt(user))
results = {}
for name, near in [('그대로', mic)]:
    pass
mix = mic.copy(); spots = []
for st, en, text in segs:   # 보드 말 가운데쯤에 사람 말을 겹쳐 넣는다(같은 마이크로 들어온 소리라 실제와 가깝다)
    p = st + (en - st) // 3; mix[p:p + len(user)] += user; spots.append(p)
for delay in [0]:
    out_clean = aec(mic, far, delay); out_mix = aec(mix, far, delay)
    print(f'\n== 지연 힌트 {delay}ms')
    for (st, en, text), p in zip(segs, spots):
        a, b = st, en
        print(f'{st/SR:7.2f}초 | 보드 말만: 마이크 {db(mic[a:b]):6.1f}dB → 제거 후 {db(out_clean[a:b]):6.1f}dB | 받아쓰기 "{stt(mic[a:b])}" → "{stt(out_clean[a:b])}"')
        q = slice(p - SR // 4, p + len(user) + SR // 4)
        print(f'          | 사람 말 겹침: 제거 전 "{stt(mix[q])}" → 제거 후 "{stt(out_mix[q])}"')
sf.write(os.path.expanduser('~/aihub/aec/out_clean.wav'), out_clean, SR); sf.write(os.path.expanduser('~/aihub/aec/mic.wav'), mic, SR)
sf.write(os.path.expanduser('~/aihub/aec/out_mix.wav'), out_mix, SR); sf.write(os.path.expanduser('~/aihub/aec/far.wav'), far, SR)
