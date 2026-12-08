"""Audit or build new v0.7 training files. Never overwrites v0.6/dev/evaluation.
Default: audit only. --build requires reviewed decisions for every flagged row.
python3 ai/data/scripts/build_v07.py --review <json> --additions <json> --build
"""
import argparse,json
from collections import Counter
from v07_tools import *
SOURCE=ROOT/'ai/data/datasets/v0.6/train.jsonl'
DEFAULT_OUT=ROOT/'ai/data/datasets/v0.7-work'

def prepare(source):
    rows=[json.loads(line) for line in Path(source).read_text().splitlines() if line.strip()]
    assert len({r['id'] for r in rows})==len(rows),'duplicate source ID'
    flagged=[]
    for r in rows:
        rs=review_reasons(r['utterance'],r['output'])
        if rs:flagged.append({'id':r['id'],'utterance':r['utterance'],'old_output':r['output'],'structural_proposal':structural(r['output']),'reasons':rs})
    return rows,flagged

DEFAULT_HOLDS=ROOT/'ai/data/gen/v07_holds.json'

def check_holds(holds, source_hash):
    if not isinstance(holds,dict) or not isinstance(holds.get('holds'),list):raise ValueError('Missing or malformed holds registry')
    if holds['holds']:raise ValueError(f"Unresolved holds: {len(holds['holds'])}; merging is blocked")
    if holds.get('source_sha256')!=source_hash:raise ValueError('Holds source hash mismatch')
    if holds.get('schema_revision')!=REVISION:raise ValueError('Holds schema revision mismatch')

def build(rows,flagged,review,additions,source_hash,*,holds=None):
    # Mandatory by default, also for memory-only builds; missing registry fails closed.
    if holds is None:holds=json.loads(DEFAULT_HOLDS.read_text())
    check_holds(holds,source_hash)
    if review.get('schema_revision')!=REVISION:raise ValueError('Review requires current schema_revision: '+REVISION)
    if review.get('source_sha256')!=source_hash:raise ValueError('Review source hash mismatch')
    decisions=review.get('decisions',[]); byid={r['id']:r for r in decisions}
    if len(byid)!=len(decisions):raise ValueError('Duplicate review IDs')
    known={r['id'] for r in rows}
    if set(byid)-known:raise ValueError('Unknown review IDs')
    missing={r['id'] for r in flagged}-set(byid)
    if missing:raise ValueError(f'{len(missing)} flagged training rows not reviewed')
    built=[]; changes=[]
    for r in rows:
        new=structural(r['output']); q=r['utterance'];d=byid.get(r['id'])
        if d:
            if d.get('old_output')!=r['output'] or not d.get('reason','').strip():raise ValueError('Missing reason or stale old_output: '+r['id'])
            new=d['output'];q=d.get('utterance',q)
        err=parse(new)
        if err:raise ValueError(r['id']+': '+err)
        if not q.strip():raise ValueError('Empty utterance')
        built.append({**r,'utterance':q,'output':new,'function':label(new),'schema_version':VERSION})
        if (q,new)!=(r['utterance'],r['output']):changes.append({'id':r['id'],'old_output':r['output'],'new_output':new,'utterance_changed':q!=r['utterance'],'reason':d['reason'] if d else 'structural default only'})
    for r in additions:
        if r['id'] in known:raise ValueError('Duplicate addition ID')
        known.add(r['id'])
        err=parse(r['output'])
        if err or not r['utterance'].strip():raise ValueError(err or 'Empty utterance')
        built.append({**r,'function':label(r['output']),'schema_version':VERSION})
    normalized=[re.sub(r'\s+','',r['utterance']) for r in built]
    if len(set(normalized))!=len(normalized):raise ValueError('Duplicate utterances ignoring whitespace')
    return built,changes

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--review',type=Path);ap.add_argument('--additions',type=Path);ap.add_argument('--build',action='store_true');ap.add_argument('--out',type=Path,default=DEFAULT_OUT);args=ap.parse_args()
    # Reject destinations that could overwrite established versions or evaluation files.
    if args.out.resolve()!=DEFAULT_OUT.resolve():raise ValueError('Output must be v0.7-work')
    rows,flagged=prepare(SOURCE);h=sha(SOURCE)
    dump(args.out/'training-review.json',{'schema':VERSION,'schema_revision':REVISION,'source_sha256':h,'count':len(rows),'review_required':len(flagged),'rows':flagged})
    if not args.build:
        print(json.dumps({'training_rows':len(rows),'review_required':len(flagged),'training_built':False}));return
    if not args.review:raise ValueError('--review required; semantic decisions cannot be inferred')
    review=json.loads(args.review.read_text()); additions=json.loads(args.additions.read_text()) if args.additions else []
    built,changes=build(rows,flagged,review,additions,h)
    # Held-out overlap verification is a separate evaluator action, before training release.
    dest=args.out/'candidate'
    dump(dest/'train.json',[[r['function'],r['output'],r['utterance']] for r in built]);dump(dest/'changes.json',changes)
    dest.mkdir(exist_ok=True)
    (dest/'train.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in built))
    (dest/'train_text.jsonl').write_text(''.join(json.dumps(text_row(r['output'],r['utterance']),ensure_ascii=False)+'\n' for r in built))
    dump(dest/'manifest.json',{'schema':VERSION,'schema_revision':REVISION,'source_sha256':h,'review_sha256':sha(args.review),'count':len(built),'status':'candidate; held-out overlap and token length checks required before training'})
    print('Candidate built; training not started')
if __name__=='__main__':main()
