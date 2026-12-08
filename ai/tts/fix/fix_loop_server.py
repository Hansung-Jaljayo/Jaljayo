# 1만 문장 소리: 오류 0개가 될 때까지 확인 → 다시 만들기 → 바꿔 넣기 → 다시 확인을 되풀이한다(맥)
# 판정: 받아쓰기 두 개(보드 옛 모델, 보드 새 모델) 중 하나라도 문장과 똑같으면 통과. 숫자는 한글로 읽고,
# 소리가 같은 받아쓰기 버릇(다리/달이, 맞췄어요/마쳤어요)만 같은 것으로 본다. 그 밖의 한 글자 차이도 오류
import json, os, re, sys, time, glob, torch, numpy as np, soundfile as sf, librosa, sherpa_onnx as so
D='/workspace/t10k/'
META=D+'meta.jsonl'; WAV=D+'wav/'
LOG=open('/workspace/t10k/fix_log.txt','a')
def log(*a):
    s=' '.join(str(x) for x in a); print(s,flush=True); LOG.write(s+'\n'); LOG.flush()
def rec(dir): return so.OfflineRecognizer.from_sense_voice(dir+'model.int8.onnx',dir+'tokens.txt',num_threads=6,language='ko',use_itn=False)
R=[rec('/workspace/t10k/asr/'), rec('/workspace/t10k/asr2/')]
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
def heard(w,sr):
    w16=librosa.resample(w,orig_sr=sr,target_sr=16000) if sr!=16000 else w
    out=[]
    for r in R:
        s=r.create_stream(); s.accept_waveform(16000,w16); r.decode_stream(s); out.append(s.result.text)
    return out
def judge(w,sr,text):
    hs=heard(w,sr); ok=any(norm_heard(h)==norm_want(text) for h in hs); return ok,hs
meta={}
for l in open(META):
    x=json.loads(l); meta[x['id']]=x
def save_meta():
    tmp=META+'.tmp'
    with open(tmp,'w') as f:
        for x in meta.values(): f.write(json.dumps(x,ensure_ascii=False)+'\n')
    os.replace(tmp,META)
# 1) 전부 다시 확인
if not os.path.exists(D+'.checked_all'):
    t0=time.time(); bad=0
    for i,(k,x) in enumerate(meta.items()):
        w,sr=sf.read(WAV+k+'.wav',dtype='float32'); ok,hs=judge(w,sr,x['text'])
        x['ok2']=ok; x['heard2']=hs; bad+= (not ok)
        if i%1000==0: log(f'전부 확인 {i}/{len(meta)} 오류 {bad} 경과 {time.time()-t0:.0f}초')
    save_meta(); open(D+'.checked_all','w').write('1')
todo=[k for k,x in meta.items() if not x.get('ok2')]
log('전부 확인 끝. 오류', len(todo))
# 2) 오류 0개까지 다시 만들기
from qwen_tts import Qwen3TTSModel
REF_TEXT='네. 사과 침대예요. 머리를 삼십 도 올렸어요. 오늘은 푹 주무세요. 내일 아침 일곱 시에 깨워 드릴게요.'
m=Qwen3TTSModel.from_pretrained('Qwen/Qwen3-TTS-12Hz-1.7B-Base', device_map='cuda', dtype=torch.bfloat16)
P=m.create_voice_clone_prompt(ref_audio=D+'ref.wav', ref_text=REF_TEXT)
BS=int(os.environ.get('BS','8'))
rnd=int(open(D+'.round').read()) if os.path.exists(D+'.round') else 0
while todo:
    rnd+=1; fixed=0; open(D+'.round','w').write(str(rnd))
    todo=sorted(todo,key=lambda k: len(meta[k]['text']))
    for i in range(0,len(todo),BS):
        b=todo[i:i+BS]; torch.manual_seed(1000+rnd*97+i)
        try: ws,sr=m.generate_voice_clone(text=[meta[k]['text'] for k in b], language=['Korean']*len(b), voice_clone_prompt=P*len(b), temperature=0.6, subtalker_temperature=0.6)
        except torch.OutOfMemoryError:
            save_meta(); log(f'메모리 부족(묶음 {len(b)}개) → 묶음 줄여 새로 띄움'); sys.exit(3)
        for k,w in zip(b,ws):
            w=np.asarray(w,dtype=np.float32); ok,hs=judge(w,sr,meta[k]['text'])
            if ok:
                sf.write(WAV+k+'.wav',w,sr,subtype='PCM_16'); x=meta[k]
                x.update(ok2=True, heard2=hs, sec=round(len(w)/sr,2), regen=rnd); fixed+=1
        save_meta()
    todo=[k for k,x in meta.items() if not x.get('ok2')]
    log(f'{rnd}바퀴: 고침 {fixed}, 남은 오류 {len(todo)}', [meta[k]['text'] for k in todo[:5]])
    if rnd>=40: log('40바퀴를 넘겨 멈춤. 남은 것:', [(meta[k]['text'], meta[k].get('heard2')) for k in todo]); open(D+'FIX_DONE','w').write(str(len(todo))); sys.exit(1)
log('오류 0개'); open(D+'FIX_DONE','w').write('0')
