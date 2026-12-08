#!/bin/bash
# 11/21 에코 제거 라이브러리(libjaec.so) 만들기. webrtc-audio-processing 2.1을 NDK로 먼저 빌드한 폴더(WAP)가 있어야 한다:
#   git clone https://gitlab.freedesktop.org/pulseaudio/webrtc-audio-processing.git && git checkout v2.1
#   meson setup build-android --cross-file android-arm64.ini --default-library=static -Dbuildtype=release && ninja -C build-android
# 결과를 app/src/main/jniLibs/arm64-v8a/libjaec.so 로 복사한다
set -e
WAP=${WAP:?webrtc-audio-processing 폴더}
NDK=${NDK:-$HOME/Library/Android/sdk/ndk/27.1.12297006}
TC=$NDK/toolchains/llvm/prebuilt/darwin-x86_64/bin
HERE=$(cd "$(dirname "$0")" && pwd)
B=$WAP/build-android
ABSL=$(ls -d $WAP/subprojects/abseil-cpp-*/ | head -1)
LIBS=$(find $B -name '*.a' | tr '\n' ' ')
$TC/aarch64-linux-android33-clang++ -std=c++17 -O2 -shared -fPIC -o "$HERE/libjaec.so" "$HERE/jaec.cc" \
  -I$WAP -I$WAP/webrtc -I$ABSL -DNDEBUG -DWEBRTC_ANDROID -DWEBRTC_LINUX -DWEBRTC_POSIX -DWEBRTC_ARCH_ARM64 -DWEBRTC_APM_DEBUG_DUMP=0 -DWEBRTC_LIBRARY_IMPL \
  -Wl,--start-group $LIBS -Wl,--end-group -static-libstdc++ -llog -Wl,--exclude-libs,ALL -Wl,--gc-sections -Wl,-z,max-page-size=16384
$TC/llvm-strip --strip-unneeded "$HERE/libjaec.so"
ls -la "$HERE/libjaec.so"
