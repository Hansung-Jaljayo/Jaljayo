# 학습 데이터 v0.4를 학습에 넣는 글 모양으로 바꾸기
#
# 마음AI 특강 S05의 Octopus v2 모양을 따릅니다. 문장 하나가 아래 두 부분이 됩니다.
#   prompt:     Below is the query from the users, please choose the correct function and generate the parameters to call the function. Query: <문장> Response:
#   completion: <정답><maum_end> + 줄바꿈 + Function description: + 줄바꿈 + 그 이름표의 함수 설명(ai/spec/spec.py FUNC_DESC)
# 정답은 "Response:" 바로 뒤에 붙입니다. 앱이 넣는 프롬프트도 "Response:"로 끝나기 때문입니다.
# BOS는 글에 넣지 않습니다. 학습 코드가 토크나이저의 BOS를 앞에 붙입니다.
# 손실은 completion에만 겁니다(특강 자료에 위치가 없어 우리가 정한 것, 마음AI에 확인할 것).
#
# 실행: python3 ai/data/scripts/build_train_text.py [버전, 기본 v0.5]
# 입력: ai/data/datasets/<버전>/train.json, dev.json ([기능 라벨, 정답, 문장])
# 결과: ai/data/datasets/<버전>/train_text.jsonl, dev_text.jsonl (줄마다 label, prompt, completion)
#       최종 평가 274문장은 밖에 내보내지 않으므로 여기서 만들지 않고 평가 코드가 직접 읽습니다.
import json, os, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'spec'))
from spec import FUNC_DESC

DATASETS = os.path.join(ROOT, 'data', 'datasets')
HEAD = 'Below is the query from the users, please choose the correct function and generate the parameters to call the function. Query: '
END = '<maum_end>'

def prompt(utterance):
    return f'{HEAD}{utterance} Response:'

def completion(label, output):
    tok = label.split()[0]  # 라벨은 "maum_1 set"처럼 명령까지 붙어 있어 이름표만 쓴다
    assert output.startswith(f'<{tok}>') and output.endswith(END), output
    return f'{output}\nFunction description:\n{FUNC_DESC[tok]}'

def main():
    DS = os.path.join(DATASETS, sys.argv[1] if len(sys.argv) > 1 else 'v0.5')
    for name in ('train', 'dev'):
        rows = json.load(open(os.path.join(DS, name + '.json')))
        with open(os.path.join(DS, name + '_text.jsonl'), 'w') as f:
            for label, output, utterance in rows:
                f.write(json.dumps({'label': label, 'prompt': prompt(utterance), 'completion': completion(label, output)}, ensure_ascii=False) + '\n')
        print(name, len(rows), '->', name + '_text.jsonl')

if __name__ == '__main__':
    main()
