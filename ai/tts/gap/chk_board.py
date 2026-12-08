import os
import numpy as np, sherpa_onnx as so, sys
b=open(sys.argv[1],'rb').read(); sr=int.from_bytes(b[:4],'little'); w=np.frombuffer(b[4:],dtype='<i2').astype(np.float32)/32768
print('sr',sr,'len ms',len(w)*1000//sr)
z=np.where(w==0)[0]; runs=[];i=0
while i<len(z):
    j=i
    while j+1<len(z) and z[j+1]==z[j]+1: j+=1
    if z[j]-z[i]>sr*0.05: runs.append((z[i]*1000//sr,(z[j]-z[i])*1000//sr))
    i=j+1
print('0 구간(시작ms,길이ms):',runs)
A=os.path.expanduser('~/aihub/board_asr_before_1116/')
r=so.OfflineRecognizer.from_sense_voice(A+'model.int8.onnx',A+'tokens.txt',num_threads=4,language='ko',use_itn=False)
s=r.create_stream(); s.accept_waveform(sr,w); r.decode_stream(s); print(s.result.text, list(zip(s.result.tokens,[round(x*1000) for x in s.result.timestamps])))
hop=sr//100; e=[float(np.sqrt(np.mean(w[k*hop:(k+1)*hop]**2))) for k in range(len(w)//hop)]
print(' '.join(f'{k*10}:{v:.3f}' for k,v in enumerate(e) if 30<=k<=110))
