# 채점
#
# 저장한 모델로 개발 1,000문장이나 새 평가 146문장을 채점합니다.
# 새 평가 146문장(v0.6/test.json)은 학습이 다 끝난 뒤 한 번만 잽니다. 이 점수를 보고 모델을 고르거나 데이터를 고치면 안 됩니다.
# 새 평가는 서버에 보내지 않고 맥에서만 잽니다(모델 폴더를 맥으로 받아서).
# 옛 274문장(--split final)은 v0.6부터 학습에 들어가 평가로 쓰지 않습니다. 1차 점수를 다시 낼 때만 씁니다.
# 1차 모델(v04-1)은 옛 규격으로 답하므로 새 평가 점수를 2차 점수와 바로 비교하면 안 됩니다.
#
# 실행: python ai/train/evaluate.py --model ai/train/runs/<이름>/best --split dev
#       python ai/train/evaluate.py --model ai/train/runs/<이름>/best --split test
# 결과: <model>/<split>/report.md, summary.json, wrong.json
import argparse, os, time, json

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

from common import device, generate, load_split, path, score, write_report, validate_dataset_schema, schema_parser, score_partitioned

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', required=True)
    ap.add_argument('--schema', choices=['v0.6','v0.7','v0.8','v0.9'], default='v0.6')
    ap.add_argument('--out', help='Separate output directory; never overwrite an existing report')
    ap.add_argument('--split', choices=['dev', 'test', 'final', 'gemini'], required=True)
    ap.add_argument('--limit', type=int)
    ap.add_argument('--batch', type=int, default=32)
    ap.add_argument('--dataset', default='ai/data/datasets/v0.6', help='개발·새 평가 문장 폴더')
    ap.add_argument('--final_file', default='ai/data/datasets/v0.3-final/final-v04.json', help='274문장 정답 파일(원본은 final.json)')
    a = ap.parse_args()
    if a.split=='gemini' and a.schema!='v0.7':raise ValueError('Gemini evaluation requires --schema v0.7')
    m = path(a.model)
    dest = path(a.out) if a.out else os.path.join(m, a.split + ('-v07' if a.schema=='v0.7' else ''))
    if os.path.exists(dest): raise ValueError('Report directory already exists: '+dest)
    if a.split!='final': validate_dataset_schema(path(a.dataset),a.schema)
    rows = load_split(a.split, a.limit, path(a.dataset), path(a.final_file))
    for r in rows:
        err=schema_parser(a.schema)(r['gold'])
        if err:raise ValueError('Gold schema mismatch: '+err)
    dev_ = device()
    tok = AutoTokenizer.from_pretrained(m)
    model = AutoModelForCausalLM.from_pretrained(m, torch_dtype=torch.float32 if dev_ == 'cpu' else torch.float16).to(dev_)
    excluded_counts={}
    if a.split=='gemini':
        from collections import Counter
        excluded_counts=dict(Counter(r['pool'] for r in rows if r['pool'] not in ('primary','not_scored_integration')))
        rows=[r for r in rows if r['pool'] in ('primary','not_scored_integration')]
    t = time.time()
    preds = generate(model, tok, [r['prompt'] for r in rows], a.batch)
    if a.split=='gemini':
        if a.schema!='v0.7':raise ValueError('Gemini migrated evaluation requires v0.7')
        groups=score_partitioned(rows,preds,a.schema)
        groups.update({k:{'count':v,'evaluated':False} for k,v in excluded_counts.items()})
        # Preserve original pool names as provenance; include all selected 242 rows.
        s,wrong=score(rows,preds,a.schema)
    else:s, wrong = score(rows, preds,a.schema)
    name = {'dev':'개발','test':'평가','final':'옛 평가(현재 학습 포함)','gemini':'Gemini 평가(기존 213 + 보완 29)'}[a.split]+f' {s["count"]}문장 ({a.schema})'
    src = a.final_file if a.split == 'final' else a.dataset
    write_report(dest, name, s, wrong, f'모델 {a.model}, 정답 {src}, {dev_}에서 {round(time.time() - t)}초')
    if a.split=='gemini':
        json.dump(groups,open(os.path.join(dest,'partition-scores.json'),'w'),ensure_ascii=False,indent=2)
        json.dump([{'id':r['id'],'pool':r['pool'],'gold':r['gold'],'pred':p} for r,p in zip(rows,preds)],open(os.path.join(dest,'predictions.json'),'w'),ensure_ascii=False,indent=2)
    print(name, '정답', s['accuracy'], '기능', s['function_accuracy'], '규격 오류', s['invalid_answers'], '->', os.path.join(dest, 'report.md'))

if __name__ == '__main__':
    main()
