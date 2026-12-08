exec(open('gap.py').read().split("for t in [")[0])
import subprocess
vs=[('1_쉼없이','네 사과 침대예요'),('2_마침표','네. 사과 침대예요'),('3_쉼표그대로','네, 사과 침대예요'),('4_따로읽기',None)]
for name,t in vs:
    if t is None:
        a,sr=gen('네.'); b,_=gen('사과 침대예요.')
        hop=sr//100
        def trim(x):
            e=np.array([np.sqrt(np.mean(x[i*hop:(i+1)*hop]**2)) for i in range(len(x)//hop)]); th=0.03*e.max(); idx=np.where(e>th)[0]
            return x[max(0,idx[0]*hop-hop*2):(idx[-1]+3)*hop]
        w=np.concatenate([np.zeros(int(sr*0.1),np.float32),trim(a),np.zeros(int(sr*0.18),np.float32),trim(b),np.zeros(int(sr*0.2),np.float32)])
    else:
        w,sr=gen(t)
    sf.write(f'pick/{name}.wav',w,sr); print(name, t, len(w)*1000//sr,'ms', gaps(w,sr))
