import os
exec(open('gap.py').read().split("for t in [")[0])
A=os.path.expanduser('~/aihub/board_asr_before_1116/')
r=so.OfflineRecognizer.from_sense_voice(A+'model.int8.onnx',A+'tokens.txt',num_threads=4,language='ko',use_itn=False)
for t in ['네, 사과 침대예요','네, 딸기 침대예요','네, 복숭아 침대예요','머리 올릴까요, 내릴까요?']:
    w,sr=gen(t); s=r.create_stream(); s.accept_waveform(sr,w); r.decode_stream(s)
    hop=sr//100; e=np.array([np.sqrt(np.mean(w[i*hop:(i+1)*hop]**2)) for i in range(len(w)//hop)]); th=0.03*e.max()
    print(t, list(zip(s.result.tokens,[round(x*1000) for x in s.result.timestamps])), '첫 소리',int(np.where(e>th)[0][0])*10,'끝',int(np.where(e>th)[0][-1])*10)
