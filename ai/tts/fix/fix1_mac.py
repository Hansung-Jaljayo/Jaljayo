# r03138 다시: 쉼표 넣은 글로 만든 소리를 쉼표 없는 글("꺼 둬써요")로 다시 만든다. 그 밖은 fix5와 같음
# 남은 5문장("꺼 뒀어요"가 매번 "꺼 됐어요"로 들림): 모델에 넣는 글만 바꿔 소리를 다시 만든다(맥 MPS).
# 판정은 원래 문장 그대로: 받아쓰기 둘(보드 옛 모델·새 모델) 중 하나라도 원래 문장과 똑같으면 통과. 통과한 소리로 바꿔 넣고 meta에 적는다
import json, os, re, sys, time, torch, numpy as np, soundfile as sf, librosa, sherpa_onnx as so
D=os.path.expanduser('~/aihub/tts_data_1117/t10k/'); META=D+'meta.jsonl'; WAV=D+'wav/'
OUT=os.path.expanduser('~/aihub/work/tts_fix/fix1_try/'); os.makedirs(OUT,exist_ok=True)
def log(*a): print(time.strftime('%H:%M:%S'),*a,flush=True)
def rec(d): return so.OfflineRecognizer.from_sense_voice(d+'model.int8.onnx',d+'tokens.txt',num_threads=8,language='ko',use_itn=False)
R=[rec(os.path.expanduser('~/aihub/board_asr_before_1116/')), rec('board-app/app/src/main/assets/models/asr/')]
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
def judge(w,sr,text):
    w16=librosa.resample(w,orig_sr=sr,target_sr=16000) if sr!=16000 else w
    hs=[]
    for r in R:
        s=r.create_stream(); s.accept_waveform(16000,w16); r.decode_stream(s); hs.append(s.result.text)
    return any(norm_heard(h)==norm_want(text) for h in hs), hs
meta={}
for l in open(META):
    x=json.loads(l); meta[x['id']]=x
todo=['r03138']
log('다시 만들 문장', meta['r03138']['text'], '전에 넣은 글', meta['r03138'].get('tts_input'))
# 모델에 넣을 글: 소리 나는 대로 쓴 것, 쉼표로 띄운 것, 붙여 쓴 것, 원래 글(낮은 temperature)
VAR=[('꺼 둬써요',0.6),('꺼 둬써요',0.4),('꺼 둬써요',0.8)]
N=int(os.environ.get('N','4'))
from qwen_tts import Qwen3TTSModel
REF_TEXT='네. 사과 침대예요. 머리를 삼십 도 올렸어요. 오늘은 푹 주무세요. 내일 아침 일곱 시에 깨워 드릴게요.'
m=Qwen3TTSModel.from_pretrained('Qwen/Qwen3-TTS-12Hz-1.7B-Base', device_map='mps', dtype=torch.bfloat16)
P=m.create_voice_clone_prompt(ref_audio=D+'ref.wav', ref_text=REF_TEXT)
log('모델 준비됨')
for rnd in range(1,7):
    for k in list(todo):
        text=meta[k]['text']; done=False
        for vi,(v,temp) in enumerate(VAR):
            inp=text.replace('꺼 뒀어요',v); t0=time.time()
            torch.manual_seed(700+rnd*31+vi)
            ws,sr=m.generate_voice_clone(text=[inp]*N, language=['Korean']*N, voice_clone_prompt=P*N, temperature=temp, subtalker_temperature=temp)
            for c,w in enumerate(ws):
                w=np.asarray(w,dtype=np.float32); ok,hs=judge(w,sr,text)
                sf.write(f'{OUT}{k}_r{rnd}_v{vi}_{c}.wav',w,sr,subtype='PCM_16')
                if ok:
                    sf.write(WAV+k+'.wav',w,sr,subtype='PCM_16')
                    meta[k].update(ok2=True, heard2=hs, sec=round(len(w)/sr,2), regen=300+rnd, tts_input=inp); done=True
                    log(f'{k} 통과: 넣은 글 "{inp}" 들은 말 {hs}'); break
            log(f'{k} 표기 {vi}({v}) {time.time()-t0:.0f}초 {"통과" if done else "실패 "+str(hs)}')
            if done: break
        if done:
            with open(META+'.tmp','w') as f:
                for x in meta.values(): f.write(json.dumps(x,ensure_ascii=False)+'\n')
            os.replace(META+'.tmp',META)
    todo=[k for k in todo if meta[k].get('tts_input','').find(',')>=0 or meta[k].get('regen',0)<300]
    log(f'{rnd}바퀴 끝, 남은 {len(todo)}')
    if not todo: break
log('끝. 남은 것', todo)
