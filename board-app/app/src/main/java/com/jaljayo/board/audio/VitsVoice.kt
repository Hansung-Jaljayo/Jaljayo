package com.jaljayo.board.audio

import ai.onnxruntime.OnnxTensor
import ai.onnxruntime.OrtEnvironment
import ai.onnxruntime.OrtSession
import java.io.Closeable
import java.io.File
import java.nio.FloatBuffer
import java.nio.LongBuffer
import kotlin.math.ceil
import kotlin.math.exp
import kotlin.math.roundToInt

/**
 * 11/18 우리가 직접 학습한 보드 목소리(VITS). 모델을 ONNX 두 개로 나눠 두었다.
 *  - 앞(vits_front.onnx): 자모 토큰 → 소리 특징(m_p, logs_p)과 토큰마다 길이(logw)
 *  - 가운데(이 파일의 durations·expand): 길이를 정수 프레임으로 정하고, 쉼표 쉼을 넣고, 토큰마다 특징을 길이만큼 늘린다
 *  - 뒤(vits_back.onnx): 늘린 특징 → 22050Hz 소리
 * 기준 구현은 맥의 ~/aihub/tts_train_1118/onnx_check/pipeline_onnx.py, 글자 → 토큰은 vits/text/__init__.py와 같다.
 * 맥 시험(VitsVoiceTest)에서 토큰 568문장이 파이썬과 모두 같고, 같은 잡음을 넣은 소리가 파이썬 소리와 거의 같은지 확인한다.
 *
 * 쉼 규칙(11/18 들어 보고 정함): pause.py의 자동 끊기는 쓰지 않는다. 글에 실제로 있는 쉼표만 0.15초(13프레임)로 늘리고 양옆 빈칸은 1프레임으로 줄인다.
 * 잡음 크기(들어 보고 정함): noise_scale 0.333, noise_scale_w 0.8. 잡음은 씨앗을 고정해 같은 문장은 늘 같은 소리가 난다.
 */
class VitsVoice(front: File, back: File, threads: Int = THREADS) : Closeable {
    /** 표준정규분포 잡음 n개를 내어 주는 곳. 시험에서는 파이썬이 쓴 잡음을 그대로 넣는다 */
    fun interface Noise { fun next(n: Int): FloatArray }

    private val env = OrtEnvironment.getEnvironment()
    private val opts = OrtSession.SessionOptions().apply { setIntraOpNumThreads(threads); setInterOpNumThreads(1) }
    private val frontSess: OrtSession = env.createSession(front.path, opts)
    private val backSess: OrtSession = env.createSession(back.path, opts)

    /** 문장 하나의 소리(−1..1, 22050Hz). noise는 앞 모델 잡음(2×T) → 뒤 모델 잡음(192×F) 순서로 두 번 부른다 */
    fun synth(text: String, noise: Noise = seeded(SEED), noiseScale: Float = NOISE_SCALE, noiseScaleW: Float = NOISE_SCALE_W, lengthScale: Float = LENGTH_SCALE): FloatArray {
        val ids = tokens(if (PRON_INPUT) Pron.convert(text) else text); val t = ids.size
        val nw = noise.next(2 * t)
        val frontIn = mapOf(
            "x" to OnnxTensor.createTensor(env, LongBuffer.wrap(ids), longArrayOf(1, t.toLong())),
            "x_lengths" to OnnxTensor.createTensor(env, LongBuffer.wrap(longArrayOf(t.toLong())), longArrayOf(1)),
            "noise_w" to OnnxTensor.createTensor(env, FloatBuffer.wrap(nw), longArrayOf(1, 2, t.toLong())),
            "noise_scale_w" to OnnxTensor.createTensor(env, FloatBuffer.wrap(floatArrayOf(noiseScaleW)), longArrayOf(1)),
        )
        val mp: FloatArray; val logsp: FloatArray; val w: IntArray
        try {
            frontSess.run(frontIn).use { r ->
                mp = floats(r, "m_p"); logsp = floats(r, "logs_p")
                w = durations(floats(r, "logw"), floats(r, "x_mask"), ids, lengthScale)
            }
        } finally { frontIn.values.forEach { it.close() } }
        val f = maxOf(w.sum(), 1)
        val m = expand(mp, t, w); val logs = expand(logsp, t, w)
        val nz = noise.next(CH * f)
        val shape = longArrayOf(1, CH.toLong(), f.toLong())
        val backIn = mapOf(
            "m" to OnnxTensor.createTensor(env, FloatBuffer.wrap(m), shape),
            "logs" to OnnxTensor.createTensor(env, FloatBuffer.wrap(logs), shape),
            "y_mask" to OnnxTensor.createTensor(env, FloatBuffer.wrap(FloatArray(f) { 1f }), longArrayOf(1, 1, f.toLong())),
            "noise" to OnnxTensor.createTensor(env, FloatBuffer.wrap(nz), shape),
            "noise_scale" to OnnxTensor.createTensor(env, FloatBuffer.wrap(floatArrayOf(noiseScale)), longArrayOf(1)),
        )
        try {
            backSess.run(backIn).use { r -> return floats(r, "audio") }
        } finally { backIn.values.forEach { it.close() } }
    }

    private fun floats(r: OrtSession.Result, name: String): FloatArray {
        val b = (r.get(name).get() as OnnxTensor).floatBuffer
        return FloatArray(b.remaining()).also { b.get(it) }
    }

    override fun close() { frontSess.close(); backSess.close(); opts.close() }

    companion object {
        /** 모델 폴더(assets/models/vits/)와 파일 이름. 새 체크포인트로 바꿀 때는 이 폴더의 두 파일만 같은 이름으로 바꿔 넣는다 */
        const val ASSET_DIR = "models/vits"
        const val FRONT = "vits_front.onnx"
        const val BACK = "vits_back.onnx"
        const val THREADS = 4               // 한 모델 안에서 쓰는 CPU 수
        const val SR = 22050
        const val HOP = 256                 // 프레임 하나 = 소리 256칸
        const val CH = 192                  // 특징 수
        const val NOISE_SCALE = 0.333f
        const val NOISE_SCALE_W = 0.8f
        // 11/19 보드에서 들음 "좀 빨라": 글자마다 말하는 길이를 1.1배(10% 느리게). 쉼표 쉼(COMMA_FRAMES)은 그대로
        const val LENGTH_SCALE = 1.1f
        const val SEED = 7L
        // 11/22 모델 입력을 소리 나는 대로 바꾼 글자(Pron.convert)로 학습한 모델이면 true. 지금 보드 모델(철자 그대로 학습)은 false.
        // 모델과 반드시 같이 바꾼다: 철자 모델에 발음 글자를 넣거나 그 반대면 발음이 망가진다
        const val PRON_INPUT = true   // 11/23 보드에 46,260 판(발음 입력으로 학습) 넣음
        const val COMMA_S = 0.15            // 쉼표 쉼(초)
        val COMMA_FRAMES = (COMMA_S * SR / HOP).roundToInt()   // 13

        // 기호 73개: 빈칸 '_'(0), ' ,.?!'(1..5), 초성 19, 중성 21, 종성 27 (vits/text/symbols.py와 같은 순서)
        private const val PUNCT = " ,.?!"
        const val COMMA_ID = 2L
        private const val CHO0 = 1 + PUNCT.length      // 6
        private const val JUNG0 = CHO0 + 19            // 25
        private const val JONG0 = JUNG0 + 21           // 46

        fun seeded(seed: Long) = java.util.Random(seed).let { r -> Noise { n -> FloatArray(n) { r.nextGaussian().toFloat() } } }

        /** 파이썬 str.isspace()와 같은 빈칸 판정(\s+ 줄이기·strip()에 씀) */
        private fun isSpace(c: Char) = Character.isWhitespace(c) || Character.isSpaceChar(c) || c == '\u0085'

        /** 글자 → 토큰. 앞뒤 빈칸을 지우고 빈칸 여러 개는 하나로, 한글 음절은 초성·중성·(종성)으로 나누고, ' ,.?!'만 남기고 나머지 글자는 버린다.
         *  그다음 토큰 사이사이와 앞뒤에 빈칸 0을 끼운다(길이 2N+1) */
        fun tokens(text: String): LongArray {
            val sb = StringBuilder(); var lastSpace = false
            for (c in text.trim { isSpace(it) }) {
                if (isSpace(c)) { if (!lastSpace) sb.append(' '); lastSpace = true } else { sb.append(c); lastSpace = false }
            }
            val seq = ArrayList<Long>(sb.length * 3)
            for (c in sb) {
                val o = c.code
                if (o in 0xAC00..0xD7A3) {
                    val s = o - 0xAC00
                    seq += (CHO0 + s / 588).toLong(); seq += (JUNG0 + (s % 588) / 28).toLong()
                    if (s % 28 != 0) seq += (JONG0 + s % 28 - 1).toLong()
                } else {
                    val p = PUNCT.indexOf(c); if (p >= 0) seq += (1 + p).toLong()
                }
            }
            val out = LongArray(seq.size * 2 + 1)
            for (i in seq.indices) out[2 * i + 1] = seq[i]
            return out
        }

        /** 토큰마다 프레임 수: ceil(exp(logw) × x_mask). 글에 있는 쉼표 토큰은 COMMA_FRAMES, 그 양옆 빈칸은 1 */
        fun durations(logw: FloatArray, xMask: FloatArray, ids: LongArray, lengthScale: Float = LENGTH_SCALE): IntArray {
            val w = IntArray(ids.size) { ceil(exp(logw[it]) * xMask[it] * lengthScale).toInt() }
            for (j in ids.indices) if (ids[j] == COMMA_ID && j > 0 && j < ids.size - 1) { w[j] = COMMA_FRAMES; w[j - 1] = 1; w[j + 1] = 1 }
            return w
        }

        /** [CH×T] 특징에서 토큰 i의 열을 w[i]번 되풀이해 [CH×F]로 늘린다(F = w 합계). 합계가 0이면 0으로 채운 1프레임(파이썬판과 같음) */
        fun expand(src: FloatArray, t: Int, w: IntArray): FloatArray {
            val idx = IntArray(w.sum()); var k = 0
            for (i in 0 until t) repeat(w[i]) { idx[k++] = i }
            if (idx.isEmpty()) return FloatArray(CH)
            val f = idx.size
            val out = FloatArray(CH * f)
            for (c in 0 until CH) { val s = c * t; val d = c * f; for (j in 0 until f) out[d + j] = src[s + idx[j]] }
            return out
        }

        /** −1..1로 자른 뒤 16비트로 */
        fun toPcm16(a: FloatArray) = ShortArray(a.size) { (a[it].coerceIn(-1f, 1f) * 32767).toInt().toShort() }
    }
}
