# jobs.json대로 AI Hub 화자 목소리로 합성(맥 MPS). 이미 만든 건 건너뛴다
import json, os, time, torch, soundfile as sf
from qwen_tts import Qwen3TTSModel
D = os.path.dirname(os.path.abspath(__file__)); od = f'{D}/wav'; os.makedirs(od, exist_ok=True)
jobs = json.load(open(f'{D}/jobs.json'))
m = Qwen3TTSModel.from_pretrained('Qwen/Qwen3-TTS-12Hz-1.7B-Base', device_map='mps', dtype=torch.bfloat16)
man = open(f'{D}/manifest.tsv', 'a'); t0 = time.time(); n = 0
for j in jobs:
    todo = [(i, t) for i, t in enumerate(j['texts']) if not os.path.exists(f"{od}/{j['spk']}_{i:03d}.wav")]
    if not todo: continue
    prompt = m.create_voice_clone_prompt(ref_audio=j['ref'], ref_text=j['ref_text'])
    for i, t in todo:
        try: wavs, sr = m.generate_voice_clone(text=t, language='Korean', voice_clone_prompt=prompt, max_new_tokens=300)
        except Exception as e: print('실패', j['spk'], t, e, flush=True); continue
        f = f"{od}/{j['spk']}_{i:03d}.wav"; sf.write(f, wavs[0], sr)
        man.write(f"{f}\t{j['labels'][i]}\t{j['spk']}\t{j['cell']}\t{t}\n"); man.flush(); n += 1
        if n % 20 == 0: print(n, '개', round(time.time() - t0), '초', flush=True)
print('끝', n, flush=True)
