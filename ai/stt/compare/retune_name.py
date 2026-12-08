# 새 받아쓰기 모델로 이름 찾기(NameScorer) 기준값 다시 맞추기. 옛 모델과 새 모델에 같은 녹음을 돌려 diff·margin·before를 잰다.
# 쓰는 법: <stt_1115 .venv>/bin/python -I retune_name.py
import sys, json, os
S = os.path.expanduser('~/GoodNight/ai-training-v5/reports/next-step-1107/round22/stt_1115')
sys.path.insert(0, S)
import ctc15, numpy as np, soundfile as sf
from ctc15 import FRUITS, ctc_prefix_vit

MODELS = {'old': 'board-app/app/src/main/assets/models/', 'new': os.path.expanduser('~/aihub/ft/exp/ft1/')}

def load(kind):
    ctc15.A = MODELS[kind]
    if kind == 'new':   # 새 모델은 ft1/onnx 폴더에 있다
        ctc15.A = os.path.expanduser('~/aihub/ft/exp/ft1/')
        os.makedirs(ctc15.A + 'asr', exist_ok=True)
        for f in ('model.int8.onnx', 'tokens.txt'):
            d = ctc15.A + 'asr/' + f
            if not os.path.exists(d): os.symlink(ctc15.A + 'onnx/' + f, d)
    return ctc15.Model('sv')

# 기대값: 받아야 할 과일 이름, 또는 None(받으면 안 됨)
judge = json.load(open(S + '/out/judge_all.json'))
items = []
for x in judge:
    g = x['g']
    if 'f' in x: path = S + '/rec/' + x['f']
    else: path = S + '/synth/' + x['fruit'] + '_' + g + '.wav'
    want = x['fruit'] if g in ('실제이름', '호출', '이름+명령') else None
    items.append((g, path, want))
for l in open(os.path.expanduser('~/aihub/eval/board.jsonl')):
    r = json.loads(l)
    if r['kind'] == 'name': items.append(('보드이름1115', r['source'], r['target'].replace(' 침대', '')))

res = {}
for kind in ('old', 'new'):
    m = load(kind)
    import sentencepiece as spm
    sp = spm.SentencePieceProcessor(model_file=os.environ['BPE'])
    def enc2(t):  # 첫 단어는 ▁ 없이 가장 긴 조각부터, 뒤 단어는 ▁ 붙여서
        out = []
        for wi, w0 in enumerate(t.split()):
            w = w0 if wi == 0 else '▁' + w0; i = 0
            while i < len(w):
                for j in range(len(w), i, -1):
                    if w[i:j] in m.id: out.append(m.id[w[i:j]]); i = j; break
                else: return None
        return out
    MODE = os.environ.get('MODE', 'old')
    def cands(f):
        cs = [m.encode(f + ' 침대'), m.encode(f + '침대')]
        if MODE in ('spm', 'all'): cs += [[m.id[x] for x in sp.encode(f + ' 침대', out_type=str)], [m.id[x] for x in sp.encode(f + '침대', out_type=str)]]
        if MODE in ('nofirst', 'all'): cs += [enc2(f + ' 침대'), enc2(f + '침대')]
        return [c for c in cs if c]
    C = {f: cands(f) for f in FRUITS}
    out = []
    for g, p, want in items:
        a, sr = sf.read(p, dtype='float32')
        if a.ndim > 1: a = a.mean(1)
        lp = m.logp(a); am = lp.argmax(1); greedy = float(lp.max(1).sum())
        per = {}; best = None
        for f in FRUITS:
            for c in C[f]:
                v, st = ctc_prefix_vit(lp, c)
                per[f] = max(per.get(f, -1e30), v)
                if best is None or v > best[0]: best = (v, f, st)
        second = max(v for f, v in per.items() if f != best[1])
        before = int(sum(am[:max(best[2], 0)] != 0))
        out.append(dict(g=g, p=p, want=want, top=best[1], diff=greedy - best[0], margin=best[0] - second, before=before, text=m.greedy(lp)[0]))
    res[kind] = out
    print(kind, '끝', len(out), flush=True)
json.dump(res, open(os.path.expanduser('~/aihub/eval/name_retune_'+MODE+'.json'), 'w'), ensure_ascii=False, indent=0)
