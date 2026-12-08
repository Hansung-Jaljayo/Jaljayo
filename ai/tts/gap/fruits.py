import os
exec(open('gap.py').read().split("for t in [")[0])
A=os.path.expanduser('~/aihub/board_asr_before_1116/')
r=so.OfflineRecognizer.from_sense_voice(A+'model.int8.onnx',A+'tokens.txt',num_threads=4,language='ko',use_itn=False)
def asr(w,sr):
    s=r.create_stream(); s.accept_waveform(sr,w); r.decode_stream(s); return s.result.text.replace(' ','')
F=["사과","포도","수박","딸기","자두","복숭아","바나나","토마토","키위","참외","망고","오렌지"]
V={'A':'{} 침대예요.','B':'{} 침대예요','C':'{} 침대에요.','D':'네. {} 침대예요.'}
for k,fmt in V.items():
    ok=0; bad=[]
    for f in F:
        w,sr=gen(fmt.format(f)); t=asr(w,sr)
        if f in t and '침대' in t: ok+=1
        else: bad.append(f+':'+t)
    print(k, fmt, ok,'/12', bad)
