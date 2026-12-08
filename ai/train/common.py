# 학습·채점 코드가 같이 쓰는 것
#
# - 문장 묶음 읽기(학습, 개발, 새 평가 146, 옛 274문장)
# - 모델에게 정답을 만들게 하기(<maum_end>에서 멈춤)
# - 채점(정답 글자와 똑같으면 맞음)과 결과 파일 쓰기
import json, os, sys
from collections import defaultdict

import torch

TRAIN_DIR = os.path.dirname(os.path.abspath(__file__))
AI = os.path.dirname(TRAIN_DIR)
REPO = os.path.dirname(AI)
sys.path.insert(0, os.path.join(AI, 'spec'))
sys.path.insert(0, os.path.join(AI, 'data', 'scripts'))
from check import parse
from build_train_text import prompt as make_prompt

END = '<maum_end>'
# 모델에 더하는 이름표 7개
NEW_TOKENS = ['<maum_0>', '<maum_1>', '<maum_2>', '<maum_3>', '<maum_4>', '<General_Conversation>', END]
PAD = '<|finetune_right_pad_id|>'  # Llama 3.2에 원래 있는 채우기용 글자
V04 = os.path.join(AI, 'data', 'datasets', 'v0.4')
# 274문장 정답: final.json은 원본(1차 공식 점수), final-v04.json은 10/17 규칙으로 고친 판(바뀐 줄은 final-v04-changes.md)
# v0.6부터 274문장은 학습에 들어가서 평가로 쓰지 않는다. 1차 점수를 다시 낼 때만 쓴다. 지금 평가는 v0.6/test.json(새 평가 146)
FINAL = os.path.join(AI, 'data', 'datasets', 'v0.3-final', 'final-v04.json')

def path(p):
    """설정 파일의 경로는 저장소 맨 위 기준이다"""
    return p if os.path.isabs(p) else os.path.join(REPO, p)

def utterance_of(prompt):
    return prompt.split(' Query: ', 1)[1].rsplit(' Response:', 1)[0]

def load_split(name, limit=None, dataset=V04, final=FINAL):
    """train, dev는 build_train_text.py가 만든 글을, test(새 평가 146)와 final(옛 274문장)은 문장과 정답을 직접 읽는다.
    줄마다 label, prompt, gold(정답 글자), completion(학습할 글. test·final에는 없음)"""
    if name == 'gemini':
        data=json.load(open(os.path.join(dataset,'gemini300.json')))
        partition={r['id']:r for r in json.load(open(os.path.join(dataset,'gemini300-partition.json')))}
        if len(partition)!=len(data) or {r['id'] for r in data}!=set(partition):raise ValueError('Gemini partition mismatch')
        rows=[]
        for r in data:
            p=partition[r['id']]
            if r['utterance']!=p['utterance']:raise ValueError('Gemini utterance changed')
            rows.append({'id':r['id'],'label':r['output'].split('(',1)[0][1:-1]+(' '+r['output'].split('command=',1)[1].split(',',1)[0].split(')',1)[0] if 'command=' in r['output'] else ''),'prompt':make_prompt(r['utterance']),'gold':r['output'],'pool':p['pool'],'section':r['section']})
    elif name == 'final':
        rows = [{'label': l, 'prompt': make_prompt(q), 'gold': a} for l, a, q in json.load(open(final))]
    elif name == 'test':
        rows = [{'label': l, 'prompt': make_prompt(q), 'gold': a} for l, a, q in json.load(open(os.path.join(dataset, 'test.json')))]
    else:
        rows = []
        for line in open(os.path.join(dataset, f'{name}_text.jsonl')):
            r = json.loads(line)
            r['gold'] = r['completion'].split('\n', 1)[0]
            rows.append(r)
    return rows[:limit] if limit else rows

def device():
    if torch.cuda.is_available(): return 'cuda'
    if torch.backends.mps.is_available(): return 'mps'
    return 'cpu'

@torch.no_grad()
def generate(model, tok, prompts, batch_size=32, max_new_tokens=96):
    """문장마다 모델 답을 만든다. 같은 문장이면 늘 같은 답(무작위 없음). <maum_end>까지만 남긴다"""
    end_id = tok.convert_tokens_to_ids(END)
    side, tok.padding_side = tok.padding_side, 'left'
    was_training = model.training
    model.eval()
    outs = []
    for i in range(0, len(prompts), batch_size):
        enc = tok(prompts[i:i + batch_size], return_tensors='pt', padding=True).to(model.device)
        g = model.generate(**enc, max_new_tokens=max_new_tokens, do_sample=False, temperature=None, top_p=None,
                           eos_token_id=end_id, pad_token_id=tok.pad_token_id, use_cache=True)
        for row in g[:, enc['input_ids'].shape[1]:]:
            t = tok.decode(row, skip_special_tokens=False).replace(tok.pad_token, '')
            if END in t: t = t[:t.index(END) + len(END)]
            outs.append(t.strip())
    tok.padding_side = side
    if was_training: model.train()
    return outs

def schema_parser(schema):
    if schema == 'v0.6': return parse
    if schema == 'v0.7':
        from v07.check import parse as new_parse
        return new_parse
    if schema == 'v0.8':  # 5차(10/25): ai/spec/v08
        from v08.check import parse as v08_parse
        return v08_parse
    if schema == 'v0.9':  # 9차(11/03): ai/spec/v09, skip·disable 통합 79종
        from v09.check import parse as v09_parse
        return v09_parse
    raise ValueError('Unsupported schema: '+schema)

def validate_dataset_schema(dataset, schema, expected_revision=None):
    manifest = os.path.join(dataset, 'manifest.json')
    if os.path.exists(manifest):
        m=json.load(open(manifest))
        if m.get('schema') != schema: raise ValueError('Dataset/schema mismatch')
        if expected_revision and m.get('schema_revision') != expected_revision: raise ValueError('Dataset revision mismatch')
    elif schema in ('v0.7', 'v0.8', 'v0.9'): raise ValueError(schema + ' requires a dataset manifest')
    if schema == 'v0.7':
        from v07.spec import REVISION
        if m.get('schema_revision') != REVISION: raise ValueError('Installed schema revision differs from dataset')
    if schema == 'v0.8':
        from v08.spec import REVISION
        if m.get('schema_revision') != REVISION: raise ValueError('Installed schema revision differs from dataset')
    if schema == 'v0.9':
        from v09.spec import REVISION
        if m.get('schema_revision') != REVISION: raise ValueError('Installed schema revision differs from dataset')

def score(rows, preds, schema='v0.6'):

    """정답 글자와 똑같으면 맞음. 기능(이름표)만 맞은 것, 규격에 안 맞는 답도 따로 센다"""
    if len(rows) != len(preds) or not rows: raise ValueError("Prediction count must match a nonempty gold set")
    checker = schema_parser(schema)
    by = defaultdict(lambda: [0, 0])
    ok = func_ok = invalid = 0
    wrong = []
    for r, p in zip(rows, preds):
        good = p == r['gold']
        tok_gold = r['gold'].split('(', 1)[0]
        ok += good
        func_ok += p.startswith(tok_gold + '(')
        invalid += bool(checker(p))
        by[r['label']][0] += 1
        by[r['label']][1] += good
        if not good:
            wrong.append({'label': r['label'], 'utterance': utterance_of(r['prompt']), 'gold': r['gold'], 'pred': p})
    n = len(rows)
    return {
        'schema': schema,
        'count': n,
        'accuracy': round(ok / n, 4),
        'function_accuracy': round(func_ok / n, 4),
        'invalid_answers': invalid,
        'by_label': {k: {'count': v[0], 'correct': v[1], 'accuracy': round(v[1] / v[0], 4)} for k, v in sorted(by.items())},
    }, wrong

def score_partitioned(rows, preds, schema='v0.7'):
    if len(rows)!=len(preds):raise ValueError('Prediction count mismatch')
    groups={}
    for r,p in zip(rows,preds):
        for key in [r['pool'],r['pool']+'/'+r['section']]:
            groups.setdefault(key,([],[]));groups[key][0].append(r);groups[key][1].append(p)
    return {k:score(rs,ps,schema)[0] for k,(rs,ps) in groups.items()}

def write_report(out_dir, name, summary, wrong, extra=''):
    """summary.json(숫자), wrong.json(틀린 문장 전부), report.md(사람이 읽는 표)"""
    os.makedirs(out_dir, exist_ok=True)
    json.dump(summary, open(os.path.join(out_dir, 'summary.json'), 'w'), ensure_ascii=False, indent=1)
    json.dump(wrong, open(os.path.join(out_dir, 'wrong.json'), 'w'), ensure_ascii=False, indent=1)
    s = summary
    L = [f'# {name} 채점 결과', '', extra, '',
         f'- 문장 {s["count"]}개 중 정답과 똑같은 것 {round(s["accuracy"] * 100, 1)}%',
         f'- 기능(이름표)만 맞은 것 {round(s["function_accuracy"] * 100, 1)}%',
         f'- 규격에 안 맞는 답 {s["invalid_answers"]}개', '',
         '| 기능 | 문장 수 | 맞음 | 맞힌 비율 |', '|---|---:|---:|---:|']
    L += [f'| {k} | {v["count"]} | {v["correct"]} | {round(v["accuracy"] * 100, 1)}% |' for k, v in s['by_label'].items()]
    L += ['', f'## 틀린 문장 (처음 100개, 전체는 wrong.json)', '', '| 기능 | 문장 | 정답 | 모델 답 |', '|---|---|---|---|']
    L += [f'| {w["label"]} | {w["utterance"]} | `{w["gold"]}` | `{w["pred"]}` |' for w in wrong[:100]]
    open(os.path.join(out_dir, 'report.md'), 'w').write('\n'.join(L) + '\n')
