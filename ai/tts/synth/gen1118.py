# 6번 목소리(기준: 후보01 Serena 9초)로 보드 대답 10,174개를 만든다. 받아쓰기로 확인해 틀린 건 seed를 바꿔 두 번까지 다시
# 11/17: 가장 긴 문장(80자)의 절반(40자) 이하는 32개씩, 넘으면 16개씩. 메모리가 넘치면 멈추지 말 것:
# 넘치면 그 자리에서 프로그램을 끝내고(코드 3) run.sh가 묶음 크기를 반으로 줄여 새로 띄운다. 저장한 문장은 건너뛰고 이어서 한다
import torch, json, os, re, sys, time, soundfile as sf, numpy as np, librosa, sherpa_onnx as so
from qwen_tts import Qwen3TTSModel
DIV=int(os.environ.get('DIV','1'))
REF_TEXT='네. 사과 침대예요. 머리를 삼십 도 올렸어요. 오늘은 푹 주무세요. 내일 아침 일곱 시에 깨워 드릴게요.'
S=[json.loads(l) for l in open('sents_1118.jsonl')]
os.makedirs('wav',exist_ok=True)
def load_meta():
    if not os.path.exists('meta.jsonl'): return {}
    return {d['id']:d for d in (json.loads(l) for l in open('meta.jsonl') if l.strip())}
fails={}
if os.path.exists('fails.json'): fails=json.load(open('fails.json'))
m=Qwen3TTSModel.from_pretrained('Qwen/Qwen3-TTS-12Hz-1.7B-Base', device_map='cuda', dtype=torch.bfloat16)
P=m.create_voice_clone_prompt(ref_audio='ref.wav', ref_text=REF_TEXT)
r=so.OfflineRecognizer.from_sense_voice('/workspace/tts/asr/model.int8.onnx','/workspace/tts/asr/tokens.txt',num_threads=8,language='ko',use_itn=False)
D='영일이삼사오육칠팔구'
def sino(n):
    n=int(n); s=''
    if n>=100: s+=('' if n//100==1 else D[n//100])+'백'; n%=100
    if n>=10: s+=('' if n//10==1 else D[n//10])+'십'; n%=10
    return s+(D[n] if n else '') or '영'
NAT={1:'한',2:'두',3:'세',4:'네',5:'다섯',6:'여섯',7:'일곱',8:'여덟',9:'아홉',10:'열',11:'열한',12:'열두'}
def heard_norm(t):
    t=re.sub(r'(\d+)\s*시(?!간)', lambda mm: (NAT.get(int(mm.group(1)),sino(mm.group(1))))+'시', t)
    t=re.sub(r'(\d+)', lambda mm: sino(mm.group(1)), t)
    return re.sub(r'[\s.,?!]','',t).replace('에요','예요')
def want(t): return re.sub(r'[\s.,?!]','',t).replace('에요','예요')
def ed(a,b):
    p=list(range(len(b)+1))
    for i,ca in enumerate(a,1):
        q=[i]
        for j,cb in enumerate(b,1): q.append(min(p[j]+1,q[j-1]+1,p[j-1]+(ca!=cb)))
        p=q
    return p[-1]
# 11/17: 글자 하나라도 다르면 다시 만들던 기준을 바꿈. 받아쓰기가 "미뤘어요"를 다르게 적는 식의 차이가 많아서,
# 틀린 글자가 2개 이하이거나 비율(CER)이 15% 이하면 통과. 소리가 망가진 판은 보통 CER이 훨씬 크다
def judge(h,t):
    a,b=heard_norm(h),want(t); d=ed(a,b); c=d/max(1,len(b))
    return (d<=2 or c<=0.15), round(c,3)
def asr(w,sr):
    w16=librosa.resample(w,orig_sr=sr,target_sr=16000); s=r.create_stream(); s.accept_waveform(16000,w16); r.decode_stream(s); return s.result.text
SEEDS=[11,23,37]
meta=open('meta.jsonl','a'); t0=time.time(); n=len(load_meta())
done=load_meta()
todo=sorted([x for x in S if x['id'] not in done], key=lambda x: len(x['text']))
short=[x for x in todo if len(x['text'])<=40]; long_=[x for x in todo if len(x['text'])>40]
bs_s=max(1,32//DIV); bs_l=max(1,16//DIV)
B=[short[k:k+bs_s] for k in range(0,len(short),bs_s)]+[long_[k:k+bs_l] for k in range(0,len(long_),bs_l)]
print(f'남은 {len(todo)}개, 묶음 {bs_s}/{bs_l}개, 묶음 수 {len(B)}',flush=True)
for i,b in enumerate(B):
    # 문장마다 몇 번째 시도인지(fails)에 따라 seed를 고른다. 세 번째도 틀리면 그대로 저장하고 ok=false로 남긴다
    groups={}
    for x in b: groups.setdefault(fails.get(x['id'],0),[]).append(x)
    for att,g in groups.items():
        try:
            torch.manual_seed(SEEDS[att]+i*7)
            ws,sr=m.generate_voice_clone(text=[x['text'] for x in g], language=['Korean']*len(g), voice_clone_prompt=P*len(g), temperature=0.6, subtalker_temperature=0.6)
        except torch.OutOfMemoryError:
            print(f'메모리 부족(묶음 {len(g)}개) → 묶음을 줄여 새로 띄움',flush=True); meta.close(); json.dump(fails,open('fails.json','w')); sys.exit(3)
        for x,w in zip(g,ws):
            w=np.asarray(w,dtype=np.float32); h=asr(w,sr); ok,cer=judge(h,x['text'])
            if ok or att>=2:
                sf.write(f"wav/{x['id']}.wav",w,sr,subtype='PCM_16')
                meta.write(json.dumps({**x,'heard':h,'ok':ok,'cer':cer,'try':att,'sec':round(len(w)/sr,2)},ensure_ascii=False)+'\n'); meta.flush(); n+=1
            else:
                fails[x['id']]=att+1; open('fail_log.jsonl','a').write(json.dumps({'id':x['id'],'text':x['text'],'heard':h,'cer':cer,'try':att},ensure_ascii=False)+'\n')
    json.dump(fails,open('fails.json','w'))
    if i%10==0: print(f'묶음 {i}/{len(B)} 저장 {n}/{len(S)} 다시할것 {sum(1 for k in fails if k not in done)} 경과 {time.time()-t0:.0f}초',flush=True)
left=[x for x in S if x['id'] not in load_meta()]
if left: print(f'다시 할 문장 {len(left)}개 남음',flush=True); sys.exit(4)
print('끝', n, '경과', round(time.time()-t0), '초', flush=True)
