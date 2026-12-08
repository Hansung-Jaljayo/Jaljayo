import sherpa_onnx as so, numpy as np, soundfile as sf, time, os
A=os.path.expanduser('~/aihub/board_asr_before_1116/')
r=so.OfflineRecognizer.from_sense_voice(A+'model.int8.onnx',A+'tokens.txt',num_threads=4,language='ko',use_itn=False)
def asr(w,sr):
    s=r.create_stream(); s.accept_waveform(sr,w); r.decode_stream(s); return s.result.text.replace(' ','')
def mk(D,suf):
    c=so.OfflineTtsConfig(model=so.OfflineTtsModelConfig(supertonic=so.OfflineTtsSupertonicModelConfig(
      duration_predictor=f'{D}/duration_predictor{suf}.onnx', text_encoder=f'{D}/text_encoder{suf}.onnx', vector_estimator=f'{D}/vector_estimator{suf}.onnx',
      vocoder=f'{D}/vocoder{suf}.onnx', tts_json=f'{D}/tts.json', unicode_indexer=f'{D}/unicode_indexer.bin', voice_style=f'{D}/voice.bin'), num_threads=4))
    return so.OfflineTts(c)
M={'압축본':mk('board-app/app/src/main/assets/models/tts_st','.int8'),'원본':mk(os.path.expanduser('~/aihub/tts_models/st3_fp32'),'')}
F=["사과","포도","수박","딸기","자두","복숭아","바나나","토마토","키위","참외","망고","오렌지"]
os.makedirs('cmp',exist_ok=True)
for name,tts in M.items():
    g=so.GenerationConfig(); g.sid=2; g.speed=1.05; g.num_steps=8; g.extra={'lang':'ko','seed':'7'}
    for fmt in ['{} 침대예요.','네. {} 침대예요.']:
        ok=0; bad=[]; t0=time.time()
        for f in F:
            a=tts.generate(fmt.format(f),g); w=np.array(a.samples,np.float32); t=asr(w,a.sample_rate)
            if f in t or (f=='참외' and '참' in t): ok+=1
            else: bad.append(f+':'+t)
            if f in ('사과','포도','딸기'): sf.write(f'cmp/{name}_{fmt.split()[0].replace(".","")}_{f}.wav',w,a.sample_rate)
        print(name, fmt, ok,'/12', '평균 %.2f초'%((time.time()-t0)/12), bad, flush=True)
