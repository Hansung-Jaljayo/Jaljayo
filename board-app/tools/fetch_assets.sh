#!/bin/bash
# 보드 앱에 넣을 음성 모델·라이브러리·실행 파일을 모은다. 레포에는 올리지 않는다(.gitignore)
#  1) 선배 팀 SUDA 앱(보드에서 받은 base.apk)의 음성 모델: SenseVoice, silero VAD, 한국어 목소리(VITS)
#  2) sherpa-onnx v1.12.7 공식 안드로이드 배포본의 JNI 라이브러리(선배 앱과 같은 버전)
#  3) llama.cpp 안드로이드 빌드의 llama-server(앱이 lib 폴더에서 실행할 수 있게 lib*.so 이름으로 넣음)
# 사용: tools/fetch_assets.sh <base.apk> <sherpa 배포본 jniLibs/arm64-v8a> <llama-server>
set -e
APK=$1; SHERPA=$2; LLAMA=$3
cd "$(dirname "$0")/.."
A=app/src/main/assets/models; L=app/src/main/jniLibs/arm64-v8a
rm -rf "$A" "$L"; mkdir -p "$A" "$L"
T=$(mktemp -d)
unzip -q "$APK" 'assets/sherpa-onnx-sense-voice-zh-en-ja-ko-yue-2024-07-17/model.int8.onnx' \
  'assets/sherpa-onnx-sense-voice-zh-en-ja-ko-yue-2024-07-17/tokens.txt' 'assets/silero_vad.onnx' \
  'assets/tts_korean_female_v241021/*' -d "$T"
mkdir -p "$A/asr" "$A/tts"
cp "$T"/assets/sherpa-onnx-sense-voice-zh-en-ja-ko-yue-2024-07-17/{model.int8.onnx,tokens.txt} "$A/asr/"
cp "$T"/assets/silero_vad.onnx "$A/"
cp "$T"/assets/tts_korean_female_v241021/epoch=6999-step=70000_sherpa.onnx "$A/tts/model.onnx"
cp "$T"/assets/tts_korean_female_v241021/tokens.txt "$A/tts/"
cp -R "$T"/assets/tts_korean_female_v241021/espeak-ng-data "$A/tts/"
rm -rf "$T"
cp "$SHERPA"/libsherpa-onnx-jni.so "$SHERPA"/libonnxruntime.so "$L/"
cp "$LLAMA" "$L/libllama_server.so"
du -sh "$A" "$L"
