# 학습 시작 모델 만들기
#
# 8차부터(2026-11-03 결정) Llama-3.2-1B Instruct판에 이름표 7개(<maum_0>~<maum_4>, <General_Conversation>, <maum_end>)를 더하고,
# 특강2 스크립트(2_train_tokenizer.py)처럼 토크나이저에 octopusv2 대화 틀(templates/octopusv2.jinja)을 넣어 저장합니다.
# 대화 틀이 만드는 글은 학습 입력 글(BOS + "Below is the query … Query: " + 문장 + " Response:")과 같아야 하고, 저장 전에 확인합니다.
# 7차까지는 기본판(Instruct 아님, 2026-10-16 결정)이었습니다.
# 새 이름표의 처음 값은 기존 글자들의 평균으로 둡니다. transformers 기본 방식(평균 + 공분산으로 뽑기)은
# CPU에서 12만 단어 전체 통계를 내느라 6분 넘게 걸려서(2026-10-17 서버에서 확인) 평균만 직접 넣습니다.
#
# 실행:
#   서버: python ai/train/prepare_model.py --src meta-llama/Llama-3.2-1B-Instruct --out ai/train/models/instruct
#         (Hugging Face에서 Llama 사용 동의와 로그인이 먼저 필요합니다)
#   맥 시험용 작은 모델: python ai/train/prepare_model.py --src <Llama 폴더> --out ai/train/models/tiny --tiny
#         (같은 글자 사전에 층 2개짜리 무작위 모델. 코드가 도는지만 볼 때 씁니다)
import argparse

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer, LlamaConfig, LlamaForCausalLM

from common import NEW_TOKENS, PAD, path, make_prompt

TEMPLATE = path('ai/train/templates/octopusv2.jinja')

def check_template(tok):
    """대화 틀로 만든 글이 학습 입력 글(BOS + prompt)과 같은지 확인한다"""
    for q in ['머리 올려', '내일 일곱 시에 깨워 줘', '알아서 해']:
        got = tok.apply_chat_template([{'role': 'user', 'content': q}], tokenize=False)
        assert got == tok.bos_token + make_prompt(q), (got, make_prompt(q))

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--src', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--tiny', action='store_true')
    ap.add_argument('--template', default=TEMPLATE)
    a = ap.parse_args()
    src = path(a.src) if a.src.startswith('ai/') else a.src
    tok = AutoTokenizer.from_pretrained(src)
    added = tok.add_special_tokens({'additional_special_tokens': NEW_TOKENS}, replace_additional_special_tokens=False)
    tok.pad_token = PAD
    tok.chat_template = open(a.template).read()
    check_template(tok)
    if a.tiny:
        base = LlamaConfig.from_pretrained(src)
        cfg = LlamaConfig(vocab_size=len(tok), hidden_size=64, intermediate_size=128, num_hidden_layers=2,
                          num_attention_heads=4, num_key_value_heads=2, max_position_embeddings=2048,
                          tie_word_embeddings=True, bos_token_id=base.bos_token_id, eos_token_id=base.eos_token_id)
        torch.manual_seed(777)
        model = LlamaForCausalLM(cfg)
    else:
        model = AutoModelForCausalLM.from_pretrained(src, torch_dtype=torch.bfloat16)
        old = model.get_input_embeddings().weight.shape[0]
        model.resize_token_embeddings(len(tok), mean_resizing=False)
        with torch.no_grad():
            emb = model.get_input_embeddings().weight
            emb[old:] = emb[:old].float().mean(0).to(emb.dtype)
            out_emb = model.get_output_embeddings().weight
            if out_emb.data_ptr() != emb.data_ptr():  # 입력·출력을 따로 쓰는 모델이면 출력 쪽도 평균
                out_emb[old:] = out_emb[:old].float().mean(0).to(out_emb.dtype)
    model.config.pad_token_id = tok.pad_token_id
    ids = tok.convert_tokens_to_ids(NEW_TOKENS)
    # 이름표가 한 글자(토큰)로 읽히는지 확인
    for t, i in zip(NEW_TOKENS, ids):
        assert tok.encode(t, add_special_tokens=False) == [i], t
    out = path(a.out)
    model.save_pretrained(out)
    tok.save_pretrained(out)
    print('더한 이름표', added, '개, 번호', ids, '글자 사전', len(tok), '->', out)

if __name__ == '__main__':
    main()
