import numpy as np, soundfile as sf
for f in ['pick/2_마침표.wav','pick/4_따로읽기.wav','pick/1_쉼없이.wav']:
    w,sr=sf.read(f,dtype='float32'); hop=sr//100
    e=np.array([np.sqrt(np.mean(w[i*hop:(i+1)*hop]**2)) for i in range(len(w)//hop)]); th=0.02*e.max()
    idx=np.where(e>th)[0]; runs=[]; i=idx[0]
    while i<=idx[-1]:
        if e[i]<=th:
            j=i
            while j<=idx[-1] and e[j]<=th: j+=1
            if j-i>=3: runs.append((i*10,(j-i)*10))
            i=j
        else: i+=1
    print(f, '조용한 틈(시작ms,길이ms):', runs)
