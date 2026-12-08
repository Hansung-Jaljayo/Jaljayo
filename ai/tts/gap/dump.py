exec(open('gap.py').read().split("for t in [")[0])
for name,t in [('ack_sagwa','네, 사과 침대예요'),('ask_head','머리 올릴까요, 내릴까요?'),('list3','알람은 오전 일곱 시, 여덟 시, 아홉 시에 있어요')]:
    w,sr=gen(t); sf.write(f'board-app/app/src/test/resources/tts/{name}.wav',w,sr,subtype='FLOAT'); print(name,sr,len(w))
