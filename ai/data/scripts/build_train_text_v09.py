# 출력 규격 v0.9(21차·22차) 학습 자료를 학습 입력 글로 바꾼다.
#
# 입력: ai/data/datasets/<묶음>/train.jsonl, dev.jsonl, dev_prev.jsonl(있으면)
#       줄마다 utterance(말), state(상태), previous_question(앞 질문), previous_reply(앞 대답), output(정답)
# 결과: 같은 폴더의 train_text.jsonl, dev_text.jsonl, dev_prev_text.jsonl
#       줄마다 label(이름표와 명령), prompt(모델 입력), completion(정답 + 함수 설명). ai/train/train.py가 이 파일을 읽는다.
#
# 모델 입력 글 모양(Octopus-v2 프롬프트 형식, 문장은 마음AI 특강 판):
#   Below is the query from the users, please choose the correct function and generate the parameters to call the function.
#   Query: [상태] s [앞 질문] q [앞 대답] r [말] u Response:
#   빈 칸은 '없음'으로 채운다. 상태는 '없음', '알람 울리는 중', '침대 움직이는 중' 셋 중 하나.
# 정답 글: <정답><maum_end> + 줄바꿈 + "Function description:" + 줄바꿈 + 그 이름표의 함수 설명(ai/spec/v09 FUNC_DESC)
#
# 실행: python3 ai/data/scripts/build_train_text_v09.py ai/data/datasets/v0.9-round22
#       22차 묶음에 돌리면 만들어진 train_text.jsonl이 22차 학습에 쓴 파일과 같다(줄 id만 공개용으로 새로 붙였고 글은 같음).
import json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]          # ai/
sys.path.insert(0, str(ROOT))
from spec.v09.spec import FUNC_DESC

HEAD = 'Below is the query from the users, please choose the correct function and generate the parameters to call the function. Query: '
NONE = '없음'
STATES = ('없음', '알람 울리는 중', '침대 움직이는 중')


def query(utterance, previous_question, state, previous_reply):
    s = (state or '').strip() or NONE
    assert s in STATES, f'모르는 상태: {s}'
    q = (previous_question or '').strip() or NONE
    r = (previous_reply or '').strip() or NONE
    return f'[상태] {s} [앞 질문] {q} [앞 대답] {r} [말] {utterance}'


def serialize(x):
    tok = re.match(r'<([^>]+)>', x['output']).group(1)
    cmd = re.search(r'\(command=([^,)]+)', x['output'])
    return {'label': tok + (' ' + cmd.group(1) if cmd else ''),
            'prompt': HEAD + query(x['utterance'], x.get('previous_question'), x.get('state'), x.get('previous_reply')) + ' Response:',
            'completion': x['output'] + '\nFunction description:\n' + FUNC_DESC[tok]}


def main():
    ds = Path(sys.argv[1] if len(sys.argv) > 1 else ROOT / 'data/datasets/v0.9-round22')
    for name in ('train', 'dev', 'dev_prev'):
        src = ds / f'{name}.jsonl'
        if not src.exists():
            continue
        rows = [json.loads(l) for l in open(src) if l.strip()]
        out = [serialize(x) for x in rows]
        (ds / f'{name}_text.jsonl').write_text(''.join(json.dumps(o, ensure_ascii=False) + '\n' for o in out))
        print(name, len(out), '->', f'{name}_text.jsonl')


if __name__ == '__main__':
    main()
