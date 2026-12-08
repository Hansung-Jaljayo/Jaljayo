# SenseVoiceSmall 미세조정(FunASR 내장 모델 코드만 사용, 맥 MPS). 쓰는 법: svtrain.py train.jsonl valid.jsonl outdir [steps]
import json, sys, os, time, random, math, torch
from funasr import AutoModel
from funasr.utils.load_utils import load_audio_text_image_video, extract_fbank

def load(dev):
    am = AutoModel(model="FunAudioLLM/SenseVoiceSmall", hub="hf", device="cpu", disable_update=True)
    return am.model.to(dev), am.kwargs["tokenizer"], am.kwargs["frontend"]

def item(r, tok, fe):
    a = load_audio_text_image_video(r["source"], fs=16000)
    sp, sl = extract_fbank(a, data_type="sound", frontend=fe, is_final=True)
    ids = (tok.encode(r.get("text_language", "<|ko|>"), allowed_special="all") + tok.encode("<|NEUTRAL|>", allowed_special="all")
           + tok.encode("<|Speech|>", allowed_special="all") + tok.encode("<|woitn|>", allowed_special="all")
           + tok.encode(r["target"], allowed_special="all"))
    return sp[0], torch.tensor(ids, dtype=torch.int64)

def batch(items, dev):
    sp = torch.nn.utils.rnn.pad_sequence([s for s, _ in items], batch_first=True)
    T = ((sp.shape[1] + 99) // 100) * 100
    if T > sp.shape[1]: sp = torch.nn.functional.pad(sp, (0, 0, 0, T - sp.shape[1]))
    sl = torch.tensor([len(s) for s, _ in items], dtype=torch.int32)
    tx = torch.nn.utils.rnn.pad_sequence([t for _, t in items], batch_first=True, padding_value=-1)
    L = ((tx.shape[1] + 15) // 16) * 16
    if L > tx.shape[1]: tx = torch.nn.functional.pad(tx, (0, L - tx.shape[1]), value=-1)
    tl = torch.tensor([len(t) for _, t in items], dtype=torch.int32)
    return sp.to(dev), sl.to(dev), tx.to(dev), tl.to(dev)

def main():
    tr, va, out = sys.argv[1], sys.argv[2], sys.argv[3]
    steps = int(sys.argv[4]) if len(sys.argv) > 4 else 2000
    bs = int(os.environ.get("BS", 16)); lr = float(os.environ.get("LR", 2e-5))
    dev = "mps" if torch.backends.mps.is_available() else "cpu"
    os.makedirs(out, exist_ok=True)
    model, tok, fe = load(dev)
    if os.environ.get('INIT'):   # 11/18: 앞 학습(ft1)에서 이어서
        model.load_state_dict(torch.load(os.environ['INIT'], map_location='cpu')); print('이어서 시작', os.environ['INIT'], flush=True)
    import soundfile as _sf
    def short(r):
        try: return _sf.info(r["source"]).duration <= 8.0
        except Exception: return False
    rows = [r for r in (json.loads(l) for l in open(tr)) if short(r)]; vrows = [r for r in (json.loads(l) for l in open(va)) if short(r)]
    print("학습", len(rows), "검증", len(vrows), flush=True)
    acc = int(os.environ.get("ACC", 1))
    opt = torch.optim.AdamW([p for p in model.parameters() if p.requires_grad], lr=lr, weight_decay=0.01)
    warm = min(200, steps // 10)
    sched = torch.optim.lr_scheduler.LambdaLR(opt, lambda s: min(1, (s + 1) / warm) * max(0.05, 0.5 * (1 + math.cos(math.pi * s / steps))))
    random.seed(0); t0 = time.time(); best = 1e9
    def evaluate():
        model.eval(); tot = n = 0
        with torch.no_grad():
            for i in range(0, len(vrows), bs):
                b = [item(r, tok, fe) for r in vrows[i:i + bs]]
                loss, st, w = model(*batch(b, dev)); tot += float(loss) * len(b); n += len(b)
        model.train(); return tot / max(n, 1)
    print("검증 손실(학습 전)", round(evaluate(), 4), flush=True)
    model.train()
    for s in range(steps):
        opt.zero_grad()
        for _ in range(acc):
            b = [item(r, tok, fe) for r in random.sample(rows, min(bs, len(rows)))]
            loss, st, w = model(*batch(b, dev)); (loss / acc).backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 5.0); opt.step(); sched.step()
        if dev == "mps" and s % 50 == 0: torch.mps.empty_cache()
        if s % 20 == 0:
            mem = torch.mps.driver_allocated_memory() / 1e9 if dev == "mps" else 0
            print(f"스텝 {s} 손실 {float(loss):.4f} ctc {float(st['loss_ctc']):.4f} {time.time() - t0:.0f}초 메모리 {mem:.1f}GB", flush=True)
        if (s + 1) % int(os.environ.get("EVAL", 500)) == 0 or s + 1 == steps:
            v = evaluate(); print(f"스텝 {s + 1} 검증 손실 {v:.4f}", flush=True)
            torch.save(model.state_dict(), f"{out}/last.pt")
            if v < best: best = v; torch.save(model.state_dict(), f"{out}/best.pt")
main()
