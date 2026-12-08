"""Schema-derived catalog. Not a finite exhaustive list of numeric outputs.
Membership is parse(output) is None, not literal membership of sample strings.
"""
from v07_tools import *
from v07.spec import ANSWER_VALUES
def main():
    records=[]
    for (tok,c),fs in SPEC.items():
        records.append({'token':tok,'command':c,'fields':[{'name':n,'description':d,'allowed':k} for n,d,k in fs]})
    dump(ROOT/'ai/data/answers/v0.7/schema.json',{'version':VERSION,'revision':REVISION,'commands':records,'answer_values':ANSWER_VALUES,'membership':'v07.check.parse(output) is None'})
    (ROOT/'ai/data/answers/v0.7/README.md').write_text('# v0.7 정답 모양 목록\n\nSPEC에서 생성한 명령·필드·허용 값 목록입니다. 숫자와 날짜 조합을 모두 열거한 목록이 아닙니다. 정답의 포함 여부는 v07.check.parse로 검사하세요. 기존 answers.json은 v0.6용으로 보존합니다.\n')
if __name__=='__main__':main()
