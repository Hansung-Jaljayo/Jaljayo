# 고른 목소리 14개로 우리 문장 5개를 합성한다(Qwen3-TTS 1.7B Base, 목소리 따라 하기)
import json, os, time, torch, soundfile as sf
from qwen_tts import Qwen3TTSModel
W = os.path.expanduser('~/aihub/work'); od = f'{W}/synth'; os.makedirs(od, exist_ok=True)
dev = 'mps' if torch.backends.mps.is_available() else 'cpu'
t0 = time.time()
m = Qwen3TTSModel.from_pretrained('Qwen/Qwen3-TTS-12Hz-1.7B-Base', device_map=dev, dtype=torch.bfloat16)
print('모델 준비', round(time.time() - t0), '초', dev, flush=True)
SENT = ['사과 침대', '포도 침대', '잘 자요', '머리 삼십 도 올려 줘', '다리를 십오 도 올려 줘']
for p in json.load(open(f'{W}/ref/picked.json')):
    prompt = m.create_voice_clone_prompt(ref_audio=f"{W}/ref/{p['name']}.wav", ref_text=p['text'])
    for i, s in enumerate(SENT):
        t = time.time()
        wavs, sr = m.generate_voice_clone(text=s, language='Korean', voice_clone_prompt=prompt)
        sf.write(f"{od}/{p['name']}_{i+1}.wav", wavs[0], sr)
        print(p['name'], s, round(time.time() - t, 1), '초', flush=True)
