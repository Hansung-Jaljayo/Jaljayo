잘자요 보드 목소리 — ONNX 변환 확인 (11/18)

■ 쓴 체크포인트
  r5/G_18000.pth (시작할 때 r5 안 가장 큰 번호) → 전체 스텝 24000 + 18000 = 42000

■ 파일
  vits_front.onnx   글자 토큰 → m_p, logs_p, logw(길이 로그), x_mask      28.2 MB
  vits_back.onnx    늘린 m, logs → 소리(flow 거꾸로 + 디코더)              85.8 MB
  vits_back_int8.onnx  back 을 onnxruntime 동적 int8 로 줄인 것(시험용)    29.8 MB
  0_변환확인_파이토치→ONNX.wav   문장 4, 파이토치(pause.py 경로, 설정1) → 0.8초 → ONNX(같은 잡음)
  1_사과침대_설정1→2→3.wav … 5_머리나다리_설정1→2→3.wav   설정 1→2→3 이어 붙임(0.8초 사이)
      설정1 noise_scale 0.667 / noise_scale_w 0.8 (지금)
      설정2 0.333 / 0.8
      설정3 0.333 / 0.4
      모두 ONNX 경로, comma 쉼, 설정마다 numpy 씨앗 0(길이 잡음은 세 설정이 같은 값)
  참고_int8비교_float→int8.wav   문장 4, float back → 0.8초 → int8 back (같은 잡음)
  common.py         모델 불러오기, pause.py 쉼 규칙(breaks/build) 옮긴 것, 파이토치 기준 경로
  export.py         ONNX 두 개 내보내기 (opset 17, T·F 길이 가변)
  pipeline_onnx.py  ONNX 경로 기준 구현. 가운데 numpy 단계가 코틀린으로 옮길 부분
  verify.py / verify_result.json   검증
  bench.py / bench_result.json     속도, int8 만들기
  int8_check.py / int8_result.json int8 차이 재기
  listen.py         설정 1→2→3 파일 만들기

■ 모델 입출력
  front 입력: x int64[1,T] (빈칸 0 끼운 토큰), x_lengths int64[1], noise_w float32[1,2,T], noise_scale_w float32[1]
        출력: m_p, logs_p [1,192,T], logw [1,1,T], x_mask [1,1,T]
  back  입력: m, logs float32[1,192,F], y_mask float32[1,1,F](전부 1), noise float32[1,192,F], noise_scale float32[1]
        출력: audio float32[1,1,F*256]  (22050 Hz)
  잡음 처리: 그래프 안에 난수 없음. 두 잡음 모두 앱이 표준정규분포로 만들어 넣는다(noise_w, noise).
    그래서 파이토치와 똑같은 잡음을 넣어 비교할 수 있었고, 씨앗을 고정하면 같은 소리가 다시 나온다.

■ 코틀린이 똑같이 해야 할 것 (pipeline_onnx.py 참고)
  1. 글자 → 자모 토큰(text/__init__.py), 단어 사이 ' ', 쉼 자리는 ' ' 앞에 ',' 넣기(pause.py comma 규칙)
  2. 토큰 사이사이와 앞뒤에 0 끼우기 → 쉼표 토큰 위치 j = 2k+1
  3. w = ceil(exp(logw))  (정수 프레임 수)
  4. 쉼 자리: w[j] = round(초 × 22050/256)  (0.08초→7, 0.17초→15), w[j-1] = w[j+1] = 1
  5. 늘리기: 토큰 i 의 192개 값을 w[i] 번 반복 → F = w 합계
  6. noise [1,192,F] 표준정규 → back → 소리. PCM16 로 바꿀 때 [-1,1] 로 자르기
  7. 문장부호 쉼, 빈칸 끼우기는 학습 때와 같아야 함(add_blank true)

■ 검증 (같은 잡음, 파이토치 vs ONNX 전체 경로)
  쉼 규칙: pause.py 원본 build 를 그대로 실행한 결과와 5문장 모두 같음
  파이토치 기준 경로 vs pause.py 실제 실행(문장 4): 길이 같음, 최대 차 3.1e-5 (wav 16비트 저장 오차 수준)
  문장  설정                  최대 절대 차    상관          SNR
  1     0.667/0.8             2.1e-5          0.9999999996  91.4 dB
  1     0/0 (잡음 없음)       3.4e-5          0.9999999994  89.1 dB
  3     0.667/0.8             3.6e-5          0.9999999999  96.7 dB
  3     0/0                   3.8e-5          0.9999999998  95.2 dB
  4     0.667/0.8             2.8e-5          0.9999999998  93.6 dB
  4     0/0                   6.6e-5          0.9999999995  90.4 dB
  길이(프레임 수)도 모두 같음 → 변환은 맞음

■ 속도 (맥 CPU, onnxruntime 1.32, front+가운데+back, 3번 중 가운데 값)
  RTF = 걸린 시간 / 소리 길이 (작을수록 빠름)
  문장  소리(초)  float 1스레드     float 4스레드     int8 1스레드      int8 4스레드
  1     2.05      1.26초 RTF 0.62   0.36초 RTF 0.17   0.44초 RTF 0.22   0.16초 RTF 0.08
  2     1.96      1.20초 RTF 0.61   0.37초 RTF 0.19   0.43초 RTF 0.22   0.16초 RTF 0.08
  3     3.62      2.24초 RTF 0.62   0.62초 RTF 0.17   0.80초 RTF 0.22   0.27초 RTF 0.07
  4     8.49      5.26초 RTF 0.62   1.44초 RTF 0.17   1.95초 RTF 0.23   0.62초 RTF 0.07
  5     2.16      1.32초 RTF 0.61   0.37초 RTF 0.17   0.47초 RTF 0.22   0.17초 RTF 0.08
  ※ 맥(Apple Silicon) 숫자. 보드 CPU 는 따로 재야 함.

■ int8 (back 만) — 재서 본 것만
  크기 85.8 → 29.8 MB, 1스레드 약 2.8배 빠름
  float 과 같은 잡음으로 비교: 상관 0.87~0.97, 로그 멜 평균 차 4.3~7.3 dB
    (비교 기준: float 끼리 소리 잡음 씨앗만 바꿨을 때 2.0~3.4 dB)
  문장 4 를 나눠 보면: 말소리 구간 차 2.2 dB(씨앗 차이 수준), 조용한 구간 차 18.6 dB,
    조용한 구간 바닥 소리 -79 dBFS → -62 dBFS (17 dB 커짐) → 쉼·끝에 '쉬' 소리가 들릴 수 있음.
  숫자로는 "말소리는 비슷, 조용한 곳 잡음 증가". 좋고 나쁨은 참고_int8비교 파일로 귀로 판단.

■ 주의
  - front 의 상대 위치 어텐션 코드 한 곳(_get_relative_embeddings)을 내보낼 때만 길이 상관없는 식으로 바꿈
    (common.py patch_for_export). 계산 결과는 같고, 위 검증이 바뀐 ONNX 와 원본 파이토치를 비교한 것.
  - weight norm 은 내보내기 전에 풀어서 넣음(결과 같음).
  - 설정 3(noise_scale_w 0.4)은 길이가 바뀌어 F 가 다르므로 소리 잡음 값도 설정 1·2와 완전히 같지는 않음.
  - 맥 속도만 잼. 보드(adb)는 건드리지 않음.
