# 학습
#
# build_train_text.py가 만든 학습 글(ai/data/datasets/v0.4/train_text.jsonl)로 모델 전체를 학습합니다.
# 질문 부분(prompt)은 읽기만 하고, 정답과 함수 설명(completion)에서만 틀린 만큼 배웁니다.
# 매 반복(epoch)이 끝날 때 개발 문장을 채점하고, 점수가 제일 좋은 모델을 <out>/best에 남깁니다.
# 반복이 끝날 때마다 이어서 학습할 수 있는 저장본(<out>/checkpoint-<걸음>, 가장 최근 것 하나만)도 남깁니다.
# 학습 프로그램만 죽었을 때는 --resume으로 마지막 저장본부터 이어 갑니다.
# 서버(Pod)가 멈추거나 지워지면 컨테이너 디스크의 저장본도 사라지므로 처음부터 다시 해야 합니다.
#
# 실행: python ai/train/train.py --config ai/train/train.yaml --out ai/train/runs/<이름> [--resume]
#   새 학습은 <out> 폴더가 이미 있으면 멈춥니다(이전 결과와 섞이지 않게). 이어 하기는 저장본이 있어야 합니다.
#   같은 <out>으로 이미 돌고 있는 학습이 있으면 멈춥니다.
# 결과: <out>/best(모델), <out>/scores.json(반복마다 개발 점수), <out>/log.json(손실 기록), <out>/best/dev/report.md
#       21차부터: 설정에 dev_extra(이어 말하기 개발 묶음)가 있으면 매 반복 따로 채점해 scores.json에 prev_* 로 함께 적고,
#       best_rule(guard_prev)로 best를 고른다(best_key 주석). <out>/best/<dev_extra>/report.md
#       화면 기록에 [시간] 줄이 찍힙니다(걸음당 초, 남은 시간 어림, GPU 최대 메모리)
import argparse, fcntl, filecmp, glob, json, os, shutil, sys, time

import torch
import yaml
from transformers import AutoModelForCausalLM, AutoTokenizer, Trainer, TrainerCallback, TrainingArguments, set_seed

from common import generate, load_split, path, score, write_report, validate_dataset_schema, schema_parser

class Data(torch.utils.data.Dataset):
    # loss_target='all'(기본): 정답 줄과 그 뒤 함수 설명까지 모두 배운다(1차부터 9차까지 같음).
    # loss_target='answer'(11/05 비교 시험): 정답 줄(<maum_end>까지)과 끝 표시(EOS)만 배운다. 함수 설명은 정답 뒤에 오므로
    # 앞 글자만 보고 다음 글자를 맞히는 모델에서는 정답 줄의 예측에 영향을 주지 않는다. 그래서 설명을 손실에서 가리는 것과 잘라 내는 것은
    # 정답 줄 손실이 같고, 잘라 내면 글이 짧아 학습이 빨라진다.
    def __init__(self, rows, tok, max_len, loss_target='all'):
        assert loss_target in ('all', 'answer'), loss_target
        self.items, self.cut = [], 0
        head = 'Below is the query from the users, please choose the correct function and generate the parameters to call the function. Query: '
        for r in rows:
            # 토크나이저에 대화 틀이 있으면(8차 Instruct판) 그 틀로 만든 글이 학습 입력 글과 같은지 문장마다 확인한다
            if tok.chat_template:
                q = r['prompt'][len(head):-len(' Response:')]
                assert tok.apply_chat_template([{'role': 'user', 'content': q}], tokenize=False) == tok.bos_token + r['prompt'], r['prompt']
            p = tok(r['prompt'])['input_ids']  # 맨 앞에 BOS가 붙는다(대화 틀의 bos_token과 같음)
            comp = r['completion'] if loss_target == 'all' else r['completion'].split('\n', 1)[0]
            if loss_target == 'answer': assert comp.endswith('<maum_end>') and comp == r['gold'], comp
            c = tok(comp, add_special_tokens=False)['input_ids'] + [tok.eos_token_id]
            ids = (p + c)[:max_len]
            self.cut += len(p + c) > max_len
            self.items.append({'input_ids': ids, 'labels': ([-100] * len(p) + c)[:max_len]})
    def __len__(self): return len(self.items)
    def __getitem__(self, i): return self.items[i]

def collate(pad_id):
    def f(batch):
        n = max(len(b['input_ids']) for b in batch)
        ids = torch.full((len(batch), n), pad_id)
        labels = torch.full((len(batch), n), -100)
        mask = torch.zeros((len(batch), n), dtype=torch.long)
        for i, b in enumerate(batch):
            k = len(b['input_ids'])
            ids[i, :k] = torch.tensor(b['input_ids']); labels[i, :k] = torch.tensor(b['labels']); mask[i, :k] = 1
        return {'input_ids': ids, 'labels': labels, 'attention_mask': mask}
    return f

def write_json(f, obj):
    """다 쓴 뒤에 바꿔 끼워서, 쓰다가 꺼져도 반쯤 쓴 파일이 남지 않게 한다"""
    json.dump(obj, open(f + '.tmp', 'w'), indent=1)
    os.replace(f + '.tmp', f)

def best_key(cfg, acc, prev):
    """best를 고르는 비교 열쇠(클수록 좋음). 설정의 best_rule로 정한다(21차부터, 학습 전에 고정).
    - 없음(20차까지): 기존 개발 정답 비율만.
    - guard_prev(21차): 기존 개발 정답 비율이 best_guard_dev 이상인 에폭끼리는 이어 말하기(dev_extra) 점수가 높은 것, 같으면 기존 개발이 높은 것.
      문턱을 넘은 에폭이 하나도 없으면 기존 개발 점수로 고르고(옛 방식), 문턱을 넘은 에폭이 나오면 그쪽이 늘 이긴다."""
    rule = cfg.get('best_rule')
    if not rule: return (acc,)
    if rule == 'guard_prev':
        p = -1.0 if prev is None else prev
        return (1, p, acc) if acc >= cfg['best_guard_dev'] else (0, acc, p)
    raise ValueError('모르는 best_rule: ' + str(rule))

class DevEval(TrainerCallback):
    """반복이 끝날 때마다 개발 문장 채점(이어 말하기 개발 묶음이 있으면 따로 채점), best_key가 제일 크면 저장"""
    def __init__(self, tok, dev, out, cfg, dev_extra=None):
        self.tok, self.dev, self.out, self.cfg, self.dev_extra = tok, dev, out, cfg, dev_extra
        self.extra_name = cfg.get('dev_extra')
        self.best, self.best_k, self.scores = -1, None, []
        best, old = os.path.join(out, 'best'), os.path.join(out, 'best.old')
        # 바꿔 끼우던 중에 꺼졌으면 보관해 둔 이전 best를 되돌리고, 다 못 쓴 임시 폴더는 버린다
        if not os.path.exists(best) and os.path.exists(old):
            os.replace(old, best)
        shutil.rmtree(old, ignore_errors=True)
        shutil.rmtree(os.path.join(out, 'best.tmp'), ignore_errors=True)
        f = os.path.join(out, 'scores.json')
        if os.path.exists(f):
            self.scores = json.load(open(f))
        # 제일 좋은 점수는 best 폴더 안에 모델과 같이 적어 둔 값을 믿는다(점수 목록과 어긋나도 모델 기준)
        meta = os.path.join(best, 'score.json')
        if os.path.exists(meta) and os.path.exists(os.path.join(best, 'model.safetensors')):
            m = json.load(open(meta))
            self.best = m['accuracy']
            self.best_k = best_key(cfg, m['accuracy'], m.get('prev_accuracy'))
    def on_epoch_end(self, args, state, control, model=None, **kw):
        t = time.time()
        schema = self.cfg.get('schema', 'v0.6')
        preds = generate(model, self.tok, [r['prompt'] for r in self.dev], self.cfg['eval_batch_size'])
        s, wrong = score(self.dev, preds, schema)
        ep = round(state.epoch)
        print(f'[개발 채점] {ep}번째 반복 정답 {s["accuracy"]:.4f} 기능 {s["function_accuracy"]:.4f} 규격 오류 {s["invalid_answers"]} ({round(time.time() - t)}초)', flush=True)
        sx = wx = None
        if self.dev_extra:
            t2 = time.time()
            px = generate(model, self.tok, [r['prompt'] for r in self.dev_extra], self.cfg['eval_batch_size'])
            sx, wx = score(self.dev_extra, px, schema)
            print(f'[{self.extra_name} 채점] {ep}번째 반복 정답 {sx["accuracy"]:.4f} 기능 {sx["function_accuracy"]:.4f} 규격 오류 {sx["invalid_answers"]} ({round(time.time() - t2)}초)', flush=True)
        prev = sx['accuracy'] if sx else None
        k = best_key(self.cfg, s['accuracy'], prev)
        rule = self.cfg.get('best_rule') or 'dev'
        print(f'[best 기준] {rule} 열쇠 {k} / 지금까지 best {self.best_k}', flush=True)
        # 새 best: 임시 폴더에 모델·점수를 다 쓴 뒤, 이전 best는 best.old로 보관하고 바꿔 끼운 다음에야 지운다
        if self.best_k is None or k > self.best_k:
            best, tmp, old = (os.path.join(self.out, n) for n in ('best', 'best.tmp', 'best.old'))
            shutil.rmtree(tmp, ignore_errors=True)
            dtype = getattr(torch, self.cfg['save_dtype'])
            model.save_pretrained(tmp, state_dict={k: v.to(dtype) for k, v in model.state_dict().items()})
            self.tok.save_pretrained(tmp)
            write_report(os.path.join(tmp, 'dev'), f'개발 {len(self.dev)}문장', s, wrong, f'{ep}번째 반복이 끝난 모델')
            if sx: write_report(os.path.join(tmp, self.extra_name), f'{self.extra_name} {len(self.dev_extra)}문장', sx, wx, f'{ep}번째 반복이 끝난 모델')
            meta = {'epoch': ep, 'step': state.global_step, 'accuracy': s['accuracy'], 'best_rule': rule, 'best_key': list(k)}
            if sx: meta.update(prev_accuracy=prev, best_guard_dev=self.cfg.get('best_guard_dev'))
            write_json(os.path.join(tmp, 'score.json'), meta)
            if os.path.exists(best): os.replace(best, old)
            os.replace(tmp, best)
            shutil.rmtree(old, ignore_errors=True)
            self.best, self.best_k = s['accuracy'], k
            print(f'[best 바꿈] {ep}번째 반복 (개발 {s["accuracy"]:.4f}' + (f', {self.extra_name} {prev:.4f}' if sx else '') + ')', flush=True)
        # 11/15 22차(결정): keep_epochs면 에폭마다 모델을 epoch_<n>/에 남긴다. 끝난 뒤 점수를 보고 사람이 고른다(best는 참고용).
        if self.cfg.get('keep_epochs'):
            ed, etmp = os.path.join(self.out, f'epoch_{ep}'), os.path.join(self.out, f'epoch_{ep}.tmp')
            shutil.rmtree(etmp, ignore_errors=True)
            dtype = getattr(torch, self.cfg['save_dtype'])
            model.save_pretrained(etmp, state_dict={kk: v.to(dtype) for kk, v in model.state_dict().items()})
            self.tok.save_pretrained(etmp)
            write_report(os.path.join(etmp, 'dev'), f'개발 {len(self.dev)}문장', s, wrong, f'{ep}번째 반복이 끝난 모델')
            if sx: write_report(os.path.join(etmp, self.extra_name), f'{self.extra_name} {len(self.dev_extra)}문장', sx, wx, f'{ep}번째 반복이 끝난 모델')
            write_json(os.path.join(etmp, 'score.json'), {'epoch': ep, 'step': state.global_step, 'accuracy': s['accuracy'], **({'prev_accuracy': prev} if sx else {})})
            shutil.rmtree(ed, ignore_errors=True); os.replace(etmp, ed)
            print(f'[에폭 저장] {ed}', flush=True)
        # 같은 반복을 다시 채점했으면(저장본 전에 꺼졌다 이어 한 경우) 새 값으로 바꾼다
        self.scores = [x for x in self.scores if x['epoch'] != ep]
        row = {'epoch': ep, 'step': state.global_step, 'accuracy': s['accuracy'], 'function_accuracy': s['function_accuracy'], 'invalid_answers': s['invalid_answers']}
        if sx: row.update({'prev_accuracy': sx['accuracy'], 'prev_function_accuracy': sx['function_accuracy'], 'prev_invalid_answers': sx['invalid_answers'],
                           'eligible': s['accuracy'] >= self.cfg['best_guard_dev'] if self.cfg.get('best_rule') == 'guard_prev' else None})
        row.update({'best_key': list(k), 'seconds': round(time.time() - t)})
        self.scores.append(row)
        write_json(os.path.join(self.out, 'scores.json'), self.scores)

class TimeLog(TrainerCallback):
    """걸음당 걸린 시간, 남은 시간 어림, GPU 최대 메모리를 찍는다. 첫 학습에서 비용을 계산하려고 둔다"""
    def on_train_begin(self, args, state, control, **kw):
        self.t0, self.step0 = time.time(), state.global_step
    def on_log(self, args, state, control, logs=None, **kw):
        done = state.global_step - self.step0
        if done <= 0: return
        sec = (time.time() - self.t0) / done
        left = (state.max_steps - state.global_step) * sec
        mem = f', GPU 최대 {torch.cuda.max_memory_allocated() / 1e9:.1f}GB' if torch.cuda.is_available() else ''
        print(f'[시간] {state.global_step}/{state.max_steps}걸음, 걸음당 {sec:.1f}초, 남은 시간 약 {left / 60:.0f}분(첫 채점 전에는 채점 시간 빠짐){mem}', flush=True)

class CrashAfter(TrainerCallback):
    """N번째 반복의 채점과 저장본 저장이 끝난 직후 학습 프로그램을 끝낸다. 저장본에서 --resume으로 이어 간다.
    --crash_after_epoch(이어 하기 시험, 종료 코드 3)와 --pause_after_epoch(본학습 중간 점검, 종료 코드 0)가 쓴다"""
    def __init__(self, n, code): self.n, self.code = n, code
    def on_save(self, args, state, control, **kw):
        if round(state.epoch) >= self.n:
            if self.code: print(f'[시험] {self.n}번째 반복 저장 후 강제 종료', flush=True)
            else: print(f'[멈춤] {self.n}번째 반복 채점·저장 후 멈춤. 이어 가려면 이 옵션 없이 --resume', flush=True)
            sys.stdout.flush()
            os._exit(self.code)

LOCK = None  # check_out이 잡는 잠금 파일(학습 내내 열어 둠)

class JaljayoTrainer(Trainer):
    """fp16 보정값(GradScaler)도 저장본에 넣고 이어 할 때 되돌린다.
    transformers 4.47.1 Trainer는 주석과 달리 scheduler만 저장하고 scaler는 저장하지 않는다(2026-10-17 소스 확인)"""
    def _save_optimizer_and_scheduler(self, output_dir):
        super()._save_optimizer_and_scheduler(output_dir)
        scaler = getattr(self.accelerator, 'scaler', None)
        if scaler is not None and self.args.should_save:
            torch.save(scaler.state_dict(), os.path.join(output_dir, 'scaler.pt'))
            print(f'[저장] fp16 보정값 scale={scaler.get_scale()}', flush=True)
    def _load_optimizer_and_scheduler(self, checkpoint):
        super()._load_optimizer_and_scheduler(checkpoint)
        if not checkpoint: return  # 새 학습
        scaler = getattr(self.accelerator, 'scaler', None)
        f = os.path.join(checkpoint, 'scaler.pt')
        # fp16으로 이어 하는데 보정값이 없으면 처음 값으로 조용히 이어 가지 않고 멈춘다
        if self.args.fp16 and (scaler is None or not os.path.exists(f)):
            sys.exit(f'fp16 이어 하기인데 fp16 보정값이 없습니다({f}). 멈춥니다')
        if scaler is not None and os.path.exists(f):
            saved = torch.load(f, weights_only=True)
            scaler.load_state_dict(saved)
            # scale 하나가 아니라 보정값 전체(scale, growth_tracker, 배율, 간격)가 저장값과 같은지 본다
            if scaler.state_dict() != saved:
                sys.exit(f'fp16 보정값을 되돌렸는데 저장값과 다릅니다: {scaler.state_dict()} != {saved}')
            print(f'[이어 하기] fp16 보정값 되돌림 scale={scaler.get_scale()} (전체 상태 일치)', flush=True)

def check_out(out, config, resume):
    """새 학습/이어 하기가 이전 결과와 섞이지 않게 막고, 같은 폴더로 두 번 돌지 않게 잠근다"""
    if resume:
        if not glob.glob(os.path.join(out, 'checkpoint-*')):
            sys.exit(f'이어 할 저장본이 없습니다: {out}')
        if not filecmp.cmp(config, os.path.join(out, 'config.yaml'), shallow=False):
            sys.exit('설정 파일이 처음 학습과 다릅니다. 같은 설정으로만 이어 할 수 있습니다')
    elif os.path.exists(out):
        sys.exit(f'이미 있는 폴더입니다: {out} (새 학습은 새 이름으로, 이어 하기는 --resume)')
    os.makedirs(out, exist_ok=True)
    # 운영체제 파일 잠금: 학습이 살아 있는 동안만 잡혀 있고, 꺼지면(강제 종료 포함) 저절로 풀린다
    global LOCK
    LOCK = open(os.path.join(out, 'running.lock'), 'w')
    try:
        fcntl.flock(LOCK, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        sys.exit('같은 폴더로 이미 학습이 돌고 있습니다')
    if not resume:
        shutil.copy(config, os.path.join(out, 'config.yaml'))

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--config', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--resume', action='store_true')
    ap.add_argument('--crash_after_epoch', type=int, help='이어 하기 시험용')
    ap.add_argument('--pause_after_epoch', type=int, help='본학습 중간 점검용. 이어 갈 때는 빼고 --resume')
    a = ap.parse_args()
    cfg = yaml.safe_load(open(path(a.config)))
    schema = cfg.get('schema', 'v0.6')
    ds = path(cfg.get('dataset', 'ai/data/datasets/v0.4'))
    validate_dataset_schema(ds, schema, cfg.get('schema_revision'))
    checker = schema_parser(schema)
    extra = cfg.get('dev_extra')  # 21차: 이어 말하기 개발 묶음(<dataset>/<이름>_text.jsonl). 설정에 있는데 파일이 없으면 시작 전에 멈춘다
    if extra and not os.path.exists(os.path.join(ds, f'{extra}_text.jsonl')):
        sys.exit(f'설정의 dev_extra 파일이 묶음에 없습니다: {os.path.join(ds, extra + "_text.jsonl")}')
    if cfg.get('best_rule') == 'guard_prev' and not (extra and isinstance(cfg.get('best_guard_dev'), float)):
        sys.exit('best_rule=guard_prev에는 dev_extra와 best_guard_dev(소수)가 있어야 합니다')
    for split_name in ('train', 'dev') + ((extra,) if extra else ()):
        for row in load_split(split_name, dataset=ds):
            err = checker(row['gold'])
            if err: raise ValueError(split_name+' gold: '+err)
    out = path(a.out)
    check_out(out, path(a.config), a.resume)
    set_seed(cfg['seed'])
    tok = AutoTokenizer.from_pretrained(path(cfg['model']))
    model = AutoModelForCausalLM.from_pretrained(path(cfg['model']), torch_dtype=torch.float32, attn_implementation=cfg['attn_implementation'])
    ds = path(cfg.get('dataset', 'ai/data/datasets/v0.4'))  # 1차 학습(v04-1) 설정에는 이 칸이 없어 v0.4
    train = Data(load_split('train', cfg.get('limit_train'), ds), tok, cfg['max_seq_len'], cfg.get('loss_target', 'all'))
    print('손실 대상', cfg.get('loss_target', 'all'), flush=True)
    dev = load_split('dev', cfg.get('limit_dev'), ds)
    dev_extra = load_split(extra, cfg.get('limit_dev'), ds) if extra else None
    print('데이터', ds, flush=True)
    print('학습', len(train), '문장(길이 넘어 잘린 것', train.cut, ') 개발', len(dev), '문장' + (f' {extra} {len(dev_extra)}문장' if extra else ''), flush=True)
    print('best 기준', cfg.get('best_rule') or 'dev(개발 정답 비율)', ('문턱 ' + str(cfg.get('best_guard_dev'))) if cfg.get('best_rule') else '', flush=True)
    if cfg.get('require_no_cut') and train.cut: sys.exit(f'길이 제한 {cfg["max_seq_len"]}을 넘어 잘린 학습 문장이 {train.cut}개 있습니다. 멈춥니다')
    args = TrainingArguments(
        output_dir=out, seed=cfg['seed'], data_seed=cfg['seed'],
        learning_rate=cfg['learning_rate'], lr_scheduler_type=cfg['lr_scheduler_type'], warmup_ratio=cfg['warmup_ratio'],
        num_train_epochs=cfg['num_train_epochs'], max_steps=cfg.get('max_steps', -1),
        per_device_train_batch_size=cfg['per_device_train_batch_size'], gradient_accumulation_steps=cfg['gradient_accumulation_steps'],
        fp16=cfg['precision'] == 'fp16', bf16=cfg['precision'] == 'bf16',
        gradient_checkpointing=cfg['gradient_checkpointing'],
        logging_steps=cfg['logging_steps'], save_strategy='no' if cfg.get('resume_checkpoints') is False else 'epoch', save_total_limit=1, report_to=[], remove_unused_columns=False,
        dataloader_num_workers=0, use_cpu=cfg.get('use_cpu', False))
    cb = DevEval(tok, dev, out, cfg, dev_extra)
    callbacks = [cb, TimeLog()]
    if a.crash_after_epoch: callbacks.append(CrashAfter(a.crash_after_epoch, 3))
    if a.pause_after_epoch: callbacks.append(CrashAfter(a.pause_after_epoch, 0))
    trainer = JaljayoTrainer(model=model, args=args, train_dataset=train, data_collator=collate(tok.pad_token_id), callbacks=callbacks)
    trainer.train(resume_from_checkpoint=True if a.resume else None)
    write_json(os.path.join(out, 'log.json'), trainer.state.log_history)
    # '끝. 제일 좋은' 글자는 맥의 감시·받기 스크립트(overnight_21.sh, fetch_21_scp.sh)가 끝 표시로 찾으므로 바꾸지 않는다
    print('끝. 제일 좋은 개발 정답 비율', cb.best, '(best 열쇠', cb.best_k, ') ->', os.path.join(out, 'best'))

if __name__ == '__main__':
    main()
