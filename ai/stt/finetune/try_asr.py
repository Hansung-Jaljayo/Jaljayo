# 맥 마이크로 말하면 지금 보드 받아쓰기(ft1)와 고친 받아쓰기(ft2)가 각각 어떻게 적는지 나란히 보여 준다
# 엔터로 녹음 시작, 다시 엔터로 녹음 끝. 자동으로 넘어가지 않는다
import subprocess, os, sys, termios, signal, numpy as np, soundfile as sf, sherpa_onnx as so
D = os.path.expanduser('~/aihub/ft/exp')
def load(n): return so.OfflineRecognizer.from_sense_voice(f'{D}/{n}/onnx/model.int8.onnx', f'{D}/{n}/onnx/tokens.txt', num_threads=4, language='ko', use_itn=False)
R = {'지금 보드(ft1)': load('ft1'), '고친 것(ft2)': load('ft2')}
O = os.path.expanduser('~/aihub/ft/try/rec'); os.makedirs(O, exist_ok=True); W = '/tmp/jjy_try.wav'
def ask(msg):
    termios.tcflush(sys.stdin, termios.TCIFLUSH)   # 녹음 중 눌린 키가 다음 입력으로 넘어가지 않게 비움
    return input(msg).strip().lower()
print('\n엔터 → 말하기 → 엔터 순서예요. 끝내려면 q 엔터.\n')
while True:
    if ask('▶ 엔터를 누르고 말하세요: ') == 'q': break
    p = subprocess.Popen(['rec', '-q', '-c', '1', '-b', '16', W], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    ask('   녹음 중... 말이 끝나면 엔터: ')
    p.send_signal(signal.SIGINT)
    try: p.wait(timeout=2)
    except subprocess.TimeoutExpired: p.kill(); p.wait()
    a, sr = sf.read(W, dtype='float32')
    if a.ndim > 1: a = a.mean(1)
    k = len(os.listdir(O)) + 1; sf.write(f'{O}/{k:03d}.wav', a, sr)
    for name, r in R.items():
        s = r.create_stream(); s.accept_waveform(sr, a); r.decode_stream(s)
        print(f'   {name:12s} → {s.result.text}')
    print(f'   ({len(a)/sr:.1f}초, {k:03d}.wav 저장)\n')
