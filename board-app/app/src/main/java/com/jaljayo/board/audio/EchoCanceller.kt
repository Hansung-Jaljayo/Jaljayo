package com.jaljayo.board.audio

import android.util.Log
import java.util.concurrent.CopyOnWriteArrayList

// 11/21 에코 제거: 보드가 말하는 중·알람 소리가 나는 중에도 사람 말을 듣는다.
// 보드 기기의 에코 제거(Qualcomm Fluence, VOICE_COMMUNICATION)는 USB 소리 장치에서는 빼지 못했다(보드 시험: 붙여도 에코 크기 그대로).
// 그래서 WebRTC AEC3(webrtc-audio-processing 2.1, tools/aec/에서 libjaec.so로 빌드)를 앱 안에서 돌린다.
// 맥 시험(보드에서 낸 소리와 마이크를 같이 녹음한 것에 사람 목소리를 더함): 보드 목소리만 있는 구간을 받아쓴 글 0개,
// 보드 말이 끝나고 0.2초 뒤 시작한 대답은 에코 없는 경우와 거의 같게(137/180 대 140/180) 받아씀.
// 보드에 넣은 뒤(소리 길 하나, AudioOut): 보드 소리가 난 0.5초 칸의 에코가 가운데값 45dB 줄었고, 시험 대화 동안 보드 목소리를 받아쓴 글 0개(켠 직후 맞추는 동안 빼고)
class EchoCanceller private constructor(private val h: Long) {
    /** ref·mic: 같은 시각 16kHz 소리 n개(160의 배수). mic를 에코 뺀 소리로 바꾼다. 0이 아니면 실패 */
    fun process(ref: ShortArray, mic: ShortArray, n: Int): Int = nProcess(h, ref, mic, n, 0)
    /** [에코 경로 지연 ms, ERL dB, ERLE dB] */
    fun stats(): FloatArray = FloatArray(3).also { nStats(h, it) }
    fun release() = nFree(h)

    companion object {
        private const val TAG = "JaljayoAec"
        private val loaded: Boolean = try { System.loadLibrary("jaec"); true } catch (e: Throwable) { Log.e(TAG, "에코 제거 라이브러리를 못 불러왔어요", e); false }
        // 맥 시험으로 고른 설정: 억제를 푸는 빠르기만 30배(기본 2배). 보드 말 끝에 바로 붙은 대답의 첫소리가 덜 깎인다(같은 시험 100 → 129/260, 보드 목소리 새는 것 0 그대로)
        private const val INC = 30f

        /** 못 만들면 null(지금까지처럼 보드가 말하는 동안 마이크를 막는 방식으로 돌아간다) */
        fun create(): EchoCanceller? {
            if (!loaded) return null
            return try { nNew(0, 0f, 0f, INC, 0).takeIf { it != 0L }?.let { EchoCanceller(it) } }
            catch (e: Throwable) { Log.e(TAG, "에코 제거 만들기 실패", e); null }
        }
        @JvmStatic private external fun nNew(blocks: Int, sup: Float, len: Float, inc: Float, trig: Int): Long
        @JvmStatic private external fun nProcess(h: Long, ref: ShortArray, mic: ShortArray, n: Int, delay: Int): Int
        @JvmStatic private external fun nStats(h: Long, out: FloatArray)
        @JvmStatic private external fun nFree(h: Long)
    }
}

/** 11/21: 스피커로 나간 소리(기준 소리)를 마이크 시간축에서 꺼내 준다. 보드가 내는 소리는 모두 AudioOut 한 길로 나가고,
 *  AudioOut이 섞은 소리를 16kHz로 같이 적어 둔다. Listener가 마이크 소리를 받을 때마다 그 소리가 잡힌 시각에 스피커에서 나던 소리를 꺼내 간다.
 *  처음에는 소리마다 AudioTrack을 따로 열고 그 재생 시각으로 맞췄는데, 소리마다 시각이 1에서 2ms씩 달라 에코가 새었다(AudioOut.kt 머리말) */
object EchoRef {
    /** Listener가 에코 제거를 돌리는 중이면 true */
    @Volatile var enabled = false
    /** 재생 시각을 모른 채 소리를 내는 중이면 true(그동안은 예전 방식으로 듣는다). 소리 길(AudioOut)이 없으면 늘 true */
    fun untimed(): Boolean = AudioOut.untimed()
    val active: Boolean get() = AudioOut.busy
    fun render(out: ShortArray, n: Int, t0: Long) = AudioOut.render(out, n, t0)

    // ---------- 보드가 한 말(자기 목소리 거르기용) ----------
    private class Said(val text: String, val start: Long, @Volatile var end: Long)
    private val said = CopyOnWriteArrayList<Said>()
    /** Speaker가 말을 시작할 때·끝낼 때 부른다(벽시계 ms) */
    fun sayStart(text: String) { said += Said(text, System.currentTimeMillis(), Long.MAX_VALUE); while (said.size > 8) said.removeAt(0) }
    fun sayEnd() { said.lastOrNull()?.let { if (it.end == Long.MAX_VALUE) it.end = System.currentTimeMillis() } }

    /** 11/21: 말을 시작한 때(벽시계 ms)가 보드 말 중이거나 끝난 뒤 0.5초 안이고, 받아쓴 글이 그 보드 말 속에 그대로 들어 있으면 보드 자기 목소리로 본다.
     *  에코 제거가 아직 덜 맞춰졌거나 재생이 밀린 순간 새는 조각("예", "라기 오는 없어")을 거르는 마지막 그물이다.
     *  재는 법: 보드 말과 이어서 같은 글자 묶음(최장 공통 부분 문자열)의 길이. 받아쓴 글 전체가 들어 있으면 버리고, 4글자 이상이면 절반만 같아도 버린다.
     *  덧셈 문제의 맞는 답은 문제 글 속에 이어서 들어 있을 수 없다(답이 두 수보다 크다. "삼십칠 더하기 사십" → "칠십칠"은 "십칠"만 겹쳐 남는다).
     *  그래서 문제를 말하는 중에 "구"만 들리면 버려도 된다("구 더하기 오는 얼마예요?") */
    fun selfEcho(heard: String, startWall: Long): String? {
        val h = heard.filter { it.isLetterOrDigit() }
        if (h.isEmpty()) return null
        for (s in said) {
            if (startWall < s.start - 300 || (s.end != Long.MAX_VALUE && startWall > s.end + 500)) continue
            val c = common(h, s.text.filter { it.isLetterOrDigit() })
            if (c == h.length || (h.length >= 4 && c * 2 >= h.length)) return s.text
        }
        return null
    }

    /** 두 글에서 이어서 같은 가장 긴 글자 묶음의 길이 */
    fun common(a: String, b: String): Int {
        var best = 0; val d = IntArray(b.length + 1)
        for (i in a.indices) { var prev = 0
            for (j in b.indices) { val tmp = d[j + 1]; d[j + 1] = if (a[i] == b[j]) prev + 1 else 0; best = maxOf(best, d[j + 1]); prev = tmp } }
        return best
    }
}
