import sherpa_onnx as so, soundfile as sf, numpy as np, json, glob, os, sys
from scipy.signal import resample_poly
A='board-app/app/src/main/assets/models/'
r=so.OfflineRecognizer.from_sense_voice(A+'asr/model.int8.onnx', A+'asr/tokens.txt', num_threads=4, language='ko', use_itn=False)
d=sys.argv[1]
meta={p['name']:p['text'] for p in json.load(open(d+'/picked.json'))} if os.path.exists(d+'/picked.json') else {}
for f in sorted(glob.glob(d+'/*.wav')):
    a,sr=sf.read(f,dtype='float32')
    if sr!=16000: a=resample_poly(a,16000,sr).astype(np.float32)
    s=r.create_stream(); s.accept_waveform(16000,a); r.decode_stream(s)
    n=os.path.basename(f)[:-4]
    print(n,'|',s.result.text.strip(),'|',meta.get(n,''))
