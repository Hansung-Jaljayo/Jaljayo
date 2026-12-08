# 남은 오류 문장 다시 만들기(2판): 문장마다 후보 8개를 한 번에 GPU로 만들고, 받아쓰기 셋 중 하나라도 문장과 똑같으면 그 후보를 쓴다.
# 받아쓰기: 보드 옛 모델·새 모델(SenseVoice, CPU 여러 코어) + Whisper large-v3(GPU). SenseVoice 둘은 글자 목록에 "뛸"이 없어 "건너뛸"을 쓸 수 없다.
# 판정 기준은 그대로(숫자는 한글로 읽고, 정해 둔 받아쓰기 버릇만 같은 것으로 봄). 끝나면 FIX_DONE에 남은 개수
import json, os, re, sys, time, torch, numpy as np, soundfile as sf, librosa, sherpa_onnx as so
D='/workspace/t10k/'; META=D+'meta.jsonl'; WAV=D+'wav/'
LOG=open(D+'fix_log.txt','a')
def log(*a):
    s=' '.join(str(x) for x in a); s=time.strftime('%H:%M:%S ')+s; print(s,flush=True); LOG.write(s+'\n'); LOG.flush()
def rec(d): return so.OfflineRecognizer.from_sense_voice(d+'model.int8.onnx',d+'tokens.txt',num_threads=32,language='ko',use_itn=False)
R=[rec(D+'asr/'), rec(D+'asr2/')]
Dg='영일이삼사오육칠팔구'
def sino(n):
    n=int(n); s=''
    if n>=100: s+=('' if n//100==1 else Dg[n//100])+'백'; n%=100
    if n>=10: s+=('' if n//10==1 else Dg[n//10])+'십'; n%=10
    return s+(Dg[n] if n else '') or '영'
NAT={1:'한',2:'두',3:'세',4:'네',5:'다섯',6:'여섯',7:'일곱',8:'여덟',9:'아홉',10:'열',11:'열한',12:'열두'}
SAME=[('TV','티브이'),('티비','티브이'),('달이','다리'),('마쳤','맞췄'),('맞쳤','맞췄'),('마췄','맞췄'),('에요','예요')]
def norm_heard(t):
    t=re.sub(r'(\d+)\s*시(?!간)', lambda m:(NAT.get(int(m.group(1)),sino(m.group(1))))+'시', t)
    t=re.sub(r'(\d+)', lambda m: sino(m.group(1)), t)
    t=re.sub(r'[\s.,?!]','',t)
    for a,b in SAME: t=t.replace(a,b)
    return t
def norm_want(t):
    t=re.sub(r'[\s.,?!\'·]','',t)
    for a,b in SAME: t=t.replace(a,b)
    return t
from transformers import pipeline
W=pipeline('automatic-speech-recognition', model='openai/whisper-large-v3', torch_dtype=torch.float16, device='cuda:0')
def judge_many(ws, sr, texts):
    w16=[librosa.resample(w,orig_sr=sr,target_sr=16000) if sr!=16000 else w for w in ws]
    hs=[[] for _ in ws]
    for r in R:
        ss=[r.create_stream() for _ in w16]
        for s,w in zip(ss,w16): s.accept_waveform(16000,w)
        r.decode_streams(ss)
        for i,s in enumerate(ss): hs[i].append(s.result.text)
    outs=W([{'raw':w,'sampling_rate':16000} for w in w16], batch_size=8, generate_kwargs={'language':'korean','task':'transcribe','num_beams':1})
    for i,o in enumerate(outs): hs[i].append(o['text'])
    return [(any(norm_heard(h)==norm_want(t) for h in h3), h3) for h3,t in zip(hs,texts)]
meta={}
for l in open(META):
    x=json.loads(l); meta[x['id']]=x
def save_meta():
    tmp=META+'.tmp'
    with open(tmp,'w') as f:
        for x in meta.values(): f.write(json.dumps(x,ensure_ascii=False)+'\n')
    os.replace(tmp,META)
todo=[k for k,x in meta.items() if not x.get('ok2')]
log('2판 시작. 남은 오류', len(todo))
# 먼저 지금 소리를 Whisper까지 셋으로 다시 판정(지금 소리가 이미 맞는데 두 받아쓰기가 못 쓴 것)
for i in range(0,len(todo),16):
    b=todo[i:i+16]; ws=[]; srs=None
    for k in b: w,sr=sf.read(WAV+k+'.wav',dtype='float32'); ws.append(w); srs=sr
    for k,(ok,hs) in zip(b,judge_many(ws,srs,[meta[k]['text'] for k in b])):
        meta[k]['heard3']=hs
        if ok: meta[k].update(ok2=True, heard2=hs, judge='whisper포함')
save_meta()
todo=[k for k,x in meta.items() if not x.get('ok2')]
log('지금 소리를 셋으로 판정한 뒤 남은 오류', len(todo), [(meta[k]['text'], meta[k]['heard3']) for k in todo[:10]])
from qwen_tts import Qwen3TTSModel
REF_TEXT='네. 사과 침대예요. 머리를 삼십 도 올렸어요. 오늘은 푹 주무세요. 내일 아침 일곱 시에 깨워 드릴게요.'
m=Qwen3TTSModel.from_pretrained('Qwen/Qwen3-TTS-12Hz-1.7B-Base', device_map='cuda', dtype=torch.bfloat16)
P=m.create_voice_clone_prompt(ref_audio=D+'ref.wav', ref_text=REF_TEXT)
BS=int(os.environ.get('BS','32')); N=8
rnd=0
while todo and rnd<6:
    rnd+=1; fixed=0; t0=time.time()
    per=max(1,BS//N)
    for i in range(0,len(todo),per):
        b=todo[i:i+per]; items=[k for k in b for _ in range(N)]
        torch.manual_seed(5000+rnd*131+i)
        try: ws,sr=m.generate_voice_clone(text=[meta[k]['text'] for k in items], language=['Korean']*len(items), voice_clone_prompt=P*len(items), temperature=0.6, subtalker_temperature=0.6)
        except torch.OutOfMemoryError:
            save_meta(); log(f'메모리 부족(묶음 {len(items)}개) → 묶음 줄여 새로 띄움'); sys.exit(3)
        ws=[np.asarray(w,dtype=np.float32) for w in ws]
        try: res=judge_many(ws,sr,[meta[k]['text'] for k in items])
        except torch.OutOfMemoryError:
            save_meta(); log(f'받아쓰기 메모리 부족(묶음 {len(items)}개) → 묶음 줄여 새로 띄움'); sys.exit(3)
        for j,k in enumerate(b):
            if meta[k].get('ok2'): continue
            for c in range(N):
                ok,hs=res[j*N+c]
                if ok:
                    w=ws[j*N+c]; sf.write(WAV+k+'.wav',w,sr,subtype='PCM_16')
                    meta[k].update(ok2=True, heard2=hs, sec=round(len(w)/sr,2), regen=100+rnd); fixed+=1; break
        save_meta()
    todo=[k for k,x in meta.items() if not x.get('ok2')]
    log(f'2판 {rnd}바퀴({time.time()-t0:.0f}초): 고침 {fixed}, 남은 오류 {len(todo)}')
log('끝. 남은 것:', [(meta[k]['text'], meta[k].get('heard3')) for k in todo])
open(D+'FIX_DONE','w').write(str(len(todo)))
