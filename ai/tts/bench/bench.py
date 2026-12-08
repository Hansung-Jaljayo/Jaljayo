# 런팟: 같은 기준 목소리로 문장 64개를 묶음 크기별로 만들어 한 문장당 시간을 잰다
import torch, time, soundfile as sf, sys, os
from qwen_tts import Qwen3TTSModel
REF_TEXT='네. 사과 침대예요. 머리를 삼십 도 올렸어요. 오늘은 푹 주무세요. 내일 아침 일곱 시에 깨워 드릴게요.'
S=[l.strip() for l in open('sents.txt') if l.strip()]
dt=torch.bfloat16
m=Qwen3TTSModel.from_pretrained('Qwen/Qwen3-TTS-12Hz-1.7B-Base', device_map='cuda', dtype=dt, attn_implementation=os.environ.get('ATTN','sdpa'))
P=m.create_voice_clone_prompt(ref_audio='ref.wav', ref_text=REF_TEXT)
os.makedirs('out',exist_ok=True)
m.generate_voice_clone(text=S[:2], language=['Korean']*2, voice_clone_prompt=P*2)  # 데우기
for bs in [1,8,16,32,64]:
    n=min(len(S),max(bs,16)); torch.cuda.synchronize(); t=time.time(); secs=0
    for i in range(0,n,bs):
        b=S[i:i+bs]
        ws,sr=m.generate_voice_clone(text=b, language=['Korean']*len(b), voice_clone_prompt=P*len(b), temperature=0.6, subtalker_temperature=0.6)
        for j,w in enumerate(ws): secs+=len(w)/sr; sf.write(f'out/bs{bs}_{i+j}.wav',w,sr)
    torch.cuda.synchronize(); el=time.time()-t
    print(f'묶음 {bs}: 문장 {n}개 {el:.1f}초 → 한 문장당 {el/n:.2f}초, 소리 {secs:.0f}초 만듦, 1만개 예상 {el/n*10000/3600:.1f}시간, 메모리 {torch.cuda.max_memory_allocated()/1e9:.1f}GB', flush=True)
