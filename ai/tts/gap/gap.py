# 보드와 같은 설정으로 수퍼토닉 말을 만들고(쉼표 늘이기 포함) 말 안쪽 조용한 구간을 잰다
import sherpa_onnx as so, numpy as np, soundfile as sf, os, inspect
D='board-app/app/src/main/assets/models/tts_st'
cfg=so.OfflineTtsConfig(model=so.OfflineTtsModelConfig(supertonic=so.OfflineTtsSupertonicModelConfig(
    duration_predictor=f'{D}/duration_predictor.int8.onnx', text_encoder=f'{D}/text_encoder.int8.onnx', vector_estimator=f'{D}/vector_estimator.int8.onnx',
    vocoder=f'{D}/vocoder.int8.onnx', tts_json=f'{D}/tts.json', unicode_indexer=f'{D}/unicode_indexer.bin', voice_style=f'{D}/voice.bin'), num_threads=4))
tts=so.OfflineTts(cfg)
def gen(t):
    g=so.GenerationConfig(); g.sid=2; g.speed=1.05; g.num_steps=8; g.extra={'lang':'ko','seed':'7'}
    a=tts.generate(t, g); return np.array(a.samples,dtype=np.float32), a.sample_rate
def comma(w,sr,k,P=0.4,PL=0.15):
    if k==0: return w
    hop=sr//100; n=len(w)//hop; e=np.array([np.sqrt(np.mean(w[i*hop:(i+1)*hop]**2)) for i in range(n)]); th=0.03*e.max()
    idx=np.where(e>th)[0]; first,last=idx[0],idx[-1]; runs=[]; i=first
    while i<=last:
        if e[i]<=th:
            j=i
            while j<=last and e[j]<=th: j+=1
            runs.append((i,j)); i=j
        else: i+=1
    pick=sorted(sorted(runs,key=lambda r:-(r[1]-r[0]))[:k]); out=[]; fr=0
    for a,b in pick:
        a*=hop; b*=hop; mid=(a+b)//2; need=int(sr*(P if k==1 else PL))-(b-a); out.append(w[fr:mid]); out.append(np.zeros(max(need,0),np.float32)); fr=mid
    out.append(w[fr:]); return np.concatenate(out), [(a*10,b*10) for a,b in pick]
def gaps(w,sr):
    hop=sr//100; e=np.array([np.sqrt(np.mean(w[i*hop:(i+1)*hop]**2)) for i in range(len(w)//hop)]); th=0.03*e.max()
    idx=np.where(e>th)[0]; res=[]; i=idx[0]
    while i<=idx[-1]:
        if e[i]<=th:
            j=i
            while j<=idx[-1] and e[j]<=th: j+=1
            if (j-i)>=8: res.append((i*10,(j-i)*10))
            i=j
        else: i+=1
    return res
for t in ['네, 사과 침대예요','네, 포도 침대예요','다시 한 번 말씀해 주세요','머리 올릴까요, 내릴까요?','움직이는 중이에요. 다 움직인 뒤 결과를 말해요.']:
    w,sr=gen(t); print(t,'| 원래 소리 안쪽 쉼(시작ms,길이ms):',gaps(w,sr))
    k=t.count(',')
    if k:
        w2,pk=comma(w,sr,k); print('   쉼표 늘인 자리(ms):',pk,'| 늘인 뒤 쉼:',gaps(w2,sr))
    else: w2=w
    sf.write(os.path.expanduser(f'~/aihub/ttsgap/{t[:8]}.wav'),w2,sr)
