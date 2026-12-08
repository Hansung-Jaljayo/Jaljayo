// 잘자요 보드 에코 제거: WebRTC AEC3(webrtc-audio-processing 2.1)를 16kHz 모노 10ms 묶음으로 쓰는 얇은 C 함수 묶음.
// 맥 시험(ctypes)과 보드 앱(JNI)이 같은 코드를 쓴다.
#include <memory>
#include <optional>
#include <cstring>
#include <array>
#include "api/audio/audio_processing.h"
#include "api/audio/echo_canceller3_config.h"
#include "api/audio/echo_control.h"
#include "modules/audio_processing/aec3/echo_canceller3.h"

namespace {
class Factory : public webrtc::EchoControlFactory {
 public:
  explicit Factory(const webrtc::EchoCanceller3Config& c) : c_(c) {}
  std::unique_ptr<webrtc::EchoControl> Create(int sr, int nr, int nc) override {
    return std::make_unique<webrtc::EchoCanceller3>(c_, std::nullopt, sr, nr, nc);
  }
 private:
  webrtc::EchoCanceller3Config c_;
};
struct Jaec {
  rtc::scoped_refptr<webrtc::AudioProcessing> apm;
  webrtc::StreamConfig sc{16000, 1};
  bool linear = false;
};
void scale(webrtc::EchoCanceller3Config::Suppressor::MaskingThresholds& m, float s) {
  m.enr_transparent *= s; m.enr_suppress *= s;
}
}  // namespace

extern "C" {
// refined_blocks: 선형 거르개 길이(4ms 묶음, 기본 13). sup: 억제 문턱 배수(1=기본, 클수록 덜 억제). len: 에코 꼬리 길이 추정(기본 0.83)
// linear: 1이면 억제 전 선형 거르개 출력도 꺼낼 수 있게 한다
void* jaec_new(int refined_blocks, float sup, float len, int linear, float inc, int trig) {
  webrtc::EchoCanceller3Config c;
  if (refined_blocks > 0) { c.filter.refined.length_blocks = refined_blocks; c.filter.refined_initial.length_blocks = refined_blocks;
    c.filter.coarse.length_blocks = refined_blocks; c.filter.coarse_initial.length_blocks = refined_blocks; }
  if (sup > 0) { scale(c.suppressor.normal_tuning.mask_lf, sup); scale(c.suppressor.normal_tuning.mask_hf, sup);
    scale(c.suppressor.nearend_tuning.mask_lf, sup); scale(c.suppressor.nearend_tuning.mask_hf, sup); }
  if (len > 0) { c.ep_strength.default_len = len; c.ep_strength.nearend_len = len; }
  // inc: 억제를 푸는 빠르기(묶음마다 몇 배까지, 기본 2). trig: 사람 말이 앞선다고 볼 때까지 묶음 수(기본 12)
  if (inc > 0) { c.suppressor.normal_tuning.max_inc_factor = inc; c.suppressor.nearend_tuning.max_inc_factor = inc; }
  if (trig > 0) c.suppressor.dominant_nearend_detection.trigger_threshold = trig;
  c.filter.export_linear_aec_output = linear != 0;
  webrtc::AudioProcessing::Config ac;
  ac.echo_canceller.enabled = true;
  ac.echo_canceller.mobile_mode = false;
  ac.echo_canceller.export_linear_aec_output = linear != 0;
  ac.high_pass_filter.enabled = true;
  ac.noise_suppression.enabled = false;
  ac.gain_controller1.enabled = false;
  ac.gain_controller2.enabled = false;
  auto* j = new Jaec();
  j->linear = linear != 0;
  j->apm = webrtc::AudioProcessingBuilder().SetConfig(ac).SetEchoControlFactory(std::make_unique<Factory>(c)).Create();
  if (!j->apm) { delete j; return nullptr; }
  return j;
}
// 보드가 낸 소리 10ms(160개)
int jaec_render(void* h, const int16_t* ref) {
  auto* j = static_cast<Jaec*>(h); int16_t tmp[160]; std::memcpy(tmp, ref, sizeof(tmp));
  return j->apm->ProcessReverseStream(tmp, j->sc, j->sc, tmp);
}
// 마이크 10ms(160개)를 그 자리에서 에코 뺀 소리로 바꾼다. lin이 있으면 억제 전 선형 출력(16kHz 160개)
int jaec_capture(void* h, int16_t* mic, int delay_ms, int16_t* lin) {
  auto* j = static_cast<Jaec*>(h);
  j->apm->set_stream_delay_ms(delay_ms);
  int r = j->apm->ProcessStream(mic, j->sc, j->sc, mic);
  if (lin && j->linear) {
    std::array<std::array<float, 160>, 1> buf;
    rtc::ArrayView<std::array<float, 160>> v(buf.data(), 1);
    if (j->apm->GetLinearAecOutput(v)) for (int i = 0; i < 160; i++) { float x = buf[0][i]; lin[i] = (int16_t)(x > 32767.f ? 32767 : x < -32768.f ? -32768 : x); }
  }
  return r;
}
// 에코 경로 지연 추정(ms), 에코 되돌림 손실(ERL·ERLE dB)
void jaec_stats(void* h, float* out3) {
  auto* j = static_cast<Jaec*>(h); auto s = j->apm->GetStatistics();
  out3[0] = s.delay_ms ? *s.delay_ms : -1; out3[1] = s.echo_return_loss ? *s.echo_return_loss : 0; out3[2] = s.echo_return_loss_enhancement ? *s.echo_return_loss_enhancement : 0;
}
void jaec_free(void* h) { delete static_cast<Jaec*>(h); }
}

#ifdef __ANDROID__
// 보드 앱(EchoCanceller.kt)에서 부르는 JNI 함수
#include <jni.h>
extern "C" {
JNIEXPORT jlong JNICALL Java_com_jaljayo_board_audio_EchoCanceller_nNew(JNIEnv*, jclass, jint blocks, jfloat sup, jfloat len, jfloat inc, jint trig) {
  return reinterpret_cast<jlong>(jaec_new(blocks, sup, len, 0, inc, trig));
}
// ref·mic: 같은 시각의 16kHz 소리 n개(160의 배수). mic를 그 자리에서 에코 뺀 소리로 바꾼다
JNIEXPORT jint JNICALL Java_com_jaljayo_board_audio_EchoCanceller_nProcess(JNIEnv* env, jclass, jlong h, jshortArray ref, jshortArray mic, jint n, jint delay) {
  jshort* r = env->GetShortArrayElements(ref, nullptr);
  jshort* m = env->GetShortArrayElements(mic, nullptr);
  int err = 0;
  for (int i = 0; i + 160 <= n; i += 160) {
    err |= jaec_render(reinterpret_cast<void*>(h), r + i);
    err |= jaec_capture(reinterpret_cast<void*>(h), m + i, delay, nullptr);
  }
  env->ReleaseShortArrayElements(ref, r, JNI_ABORT);
  env->ReleaseShortArrayElements(mic, m, 0);
  return err;
}
JNIEXPORT void JNICALL Java_com_jaljayo_board_audio_EchoCanceller_nStats(JNIEnv* env, jclass, jlong h, jfloatArray out) {
  float s[3]; jaec_stats(reinterpret_cast<void*>(h), s); env->SetFloatArrayRegion(out, 0, 3, s);
}
JNIEXPORT void JNICALL Java_com_jaljayo_board_audio_EchoCanceller_nFree(JNIEnv*, jclass, jlong h) { jaec_free(reinterpret_cast<void*>(h)); }
}
#endif
