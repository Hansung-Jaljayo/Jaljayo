import os
exec(open('gap.py').read().split("for t in [")[0])
A=os.path.expanduser('~/aihub/board_asr_before_1116/')
r=so.OfflineRecognizer.from_sense_voice(A+'model.int8.onnx',A+'tokens.txt',num_threads=4,language='ko',use_itn=False)
def asr(w,sr):
    s=r.create_stream(); s.accept_waveform(sr,w); r.decode_stream(s); return s.result.text, list(zip(s.result.tokens,[round(x*1000) for x in s.result.timestamps]))
for t in ['포도 침대예요.','사과 침대예요.','딸기 침대예요.','네.']:
    w,sr=gen(t); print(t, len(w)*1000//sr,'ms', asr(w,sr))
