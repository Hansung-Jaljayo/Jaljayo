# 11/17 새 쉼표 자리(쉼표의 글자 위치 근처) 시험: 보드 Speaker.commaPause와 같은 계산
import os
import sys; sys.path.insert(0,'.')
exec(open('gap.py').read().split("for t in [")[0])
def comma2(w,sr,text,P=0.4,PL=0.15):
    commas=[i for i,c in enumerate(text) if c==',']
    hop=sr//100; n=len(w)//hop; e=np.array([np.sqrt(np.mean(w[i*hop:(i+1)*hop]**2)) for i in range(n)]); th=0.03*e.max()
    idx=np.where(e>th)[0]; first,last=idx[0],idx[-1]; runs=[]; i=first
    while i<=last:
        if e[i]<=th:
            j=i
            while j<=last and e[j]<=th: j+=1
            runs.append((i,j)); i=j
        else: i+=1
    L=max(1,sum(c.isalnum() for c in text)); span=last-first; win=max(span*0.16,12); used=set(); cuts=[]
    for ci in commas:
        pos=first+span*sum(c.isalnum() for c in text[:ci])/L
        cand=[r for r in runs if r not in used and abs((r[0]+r[1])/2-pos)<=win]
        if cand:
            r=min(cand,key=lambda r:abs((r[0]+r[1])/2-pos)); used.add(r); cuts.append(((r[0]+2)*hop, r[1]-r[0],'틈'))
        else:
            w2=max(span*0.05,6); lo=max(first+1,int(pos-w2)); hi=min(last-1,int(pos+w2))
            sm=np.convolve(e,np.ones(5)/5,'same')
            mins=[k for k in range(lo,hi+1) if sm[k]<=sm[k-1] and sm[k]<=sm[k+1] and sm[k]<0.25*sm.max()]
            if mins:
                f=min(mins,key=lambda k: sm[k]); cuts.append((f*hop,0,'작은칸'))
            else: cuts.append(None)
    cuts=sorted(c for c in cuts if c); out=[]; fr=0; P_=P if len(commas)==1 else PL
    for at,g,_ in cuts:
        out.append(w[fr:at]); out.append(np.zeros(max(int(sr*P_)-g*hop,0),np.float32)); fr=at
    out.append(w[fr:]); return np.concatenate(out),[(at*1000//sr,how) for at,g,how in cuts]
for t in ['네, 사과 침대예요','네, 포도 침대예요','네, 딸기 침대예요','네, 복숭아 침대예요','머리 올릴까요, 내릴까요?','다리 올릴까요, 내릴까요?','네, 오전 일곱 시 알람을 맞췄어요','알람은 오전 일곱 시, 여덟 시, 아홉 시에 있어요']:
    w,sr=gen(t)
    if ',' not in t: continue
    w2,c=comma2(w,sr,t); print(t,'| 길이',len(w)*1000//sr,'ms | 쉼 넣은 자리',c,'| 원래 쉼',gaps(w,sr))
    sf.write(f'new_{t[:8]}.wav',w2,sr)
A=os.path.expanduser('~/aihub/board_asr_before_1116/')
r=so.OfflineRecognizer.from_sense_voice(A+'model.int8.onnx',A+'tokens.txt',num_threads=4,language='ko',use_itn=False)
import glob
for f in sorted(glob.glob('new_*.wav')):
    w,sr=sf.read(f,dtype='float32'); s=r.create_stream(); s.accept_waveform(sr,w); r.decode_stream(s)
    print(f, s.result.text, list(zip(s.result.tokens,[round(x*1000) for x in s.result.timestamps])))
