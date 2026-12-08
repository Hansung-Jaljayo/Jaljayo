package com.jaljayo.board.audio

import ai.onnxruntime.OnnxTensor
import ai.onnxruntime.OrtEnvironment
import ai.onnxruntime.OrtSession
import java.io.File
import java.nio.FloatBuffer
import java.nio.IntBuffer
import kotlin.math.PI
import kotlin.math.cos
import kotlin.math.exp
import kotlin.math.ln
import kotlin.math.max

/**
 * 11/15 병원용 부르는 이름 찾기. 받아쓴 글자를 보지 않고, 소리가 "과일 12개 + 침대" 중 어느 것과 가장 맞는지 SenseVoice의 글자 확률 표로 점수를 매긴다.
 * 받아쓰기가 "보토 침대", "복수아 침대"처럼 틀려도 소리 자체는 "포도 침대", "복숭아 침대"에 가장 가깝게 나온다.
 *
 * 맥 검증(GoodNight/.../round22/stt_1115, 같은 계산의 파이썬판 ctc15.py):
 *  - 실제로 부른 이름 33개 중 31개를 맞는 침대로 받고 다른 침대로 받은 것 0, 이름이 아닌 실제 녹음 228개 중 받은 것 0.
 *  - 합성 녹음: "네, 사과 침대예요"(다른 침대의 대답) 12개·"아까 사과 침대 옆을…" 12개는 모두 거절, "사과 침대" 11/12, "사과 침대 머리 올려 줘" 12/12.
 * 받는 조건(셋 다): 자유 받아쓰기 점수와 이름 점수의 차이 ≤ 8, 1등과 다른 과일 2등의 차이 ≥ 10, 이름 앞에 글자가 나온 칸이 없음.
 *
 * 11/16 받아쓰기 모델을 우리 말로 다시 학습한 것(ft1)으로 바꾸면서 기준을 다시 맞췄다(맥 ~/aihub/work/retune_name.py).
 *  - 새 모델은 문장 첫 단어를 ▁ 없이 나눈다(sentencepiece와 같음). 그래서 후보에 "첫 단어 ▁ 없음" 나눔을 더했다. 이것이 없으면 이름을 거의 못 받는다.
 *  - 차이 기준 8: 맥(파이썬) 점수로 이름의 차이는 가장 커도 4.5였지만 보드 코드(코틀린) 점수는 1쯤 크게 나와(토마토 5.47) 넉넉히 잡았다. 5에서 10.5 사이로 바꿔도 이름이 아닌 것을 더 받지 않았다.
 *  - 같은 녹음 379개: 이름 115개 중 114개를 맞는 침대로 받음, 다른 침대로 받은 것 0. 이름이 아닌 것으로 적혀 있던 252개 중 8개를 받음(8개 모두 다른 받아쓰기 모델들도 "망고 침대", "사과 침대"처럼 들어 정답 표가 틀렸을 수 있음, 들어 보고 확인 필요).
 */
class NameScorer(modelFile: File, tokensFile: File) {
    data class Result(val fruit: String?, val top: String, val diff: Float, val margin: Float, val before: Int, val after: Int, val ms: Long)

    private val env = OrtEnvironment.getEnvironment()
    private val sess: OrtSession = env.createSession(modelFile.path, OrtSession.SessionOptions().apply { setIntraOpNumThreads(4) })
    private val negMean: FloatArray
    private val invStd: FloatArray
    private val ids = HashMap<String, Int>()
    private val cands: List<Pair<String, IntArray>>

    init {
        val meta = sess.metadata.customMetadata
        negMean = meta.getValue("neg_mean").split(',').map { it.trim().toFloat() }.toFloatArray()
        invStd = meta.getValue("inv_stddev").split(',').map { it.trim().toFloat() }.toFloatArray()
        tokensFile.readLines(Charsets.UTF_8).forEachIndexed { i, l -> val t = l.trimEnd(); val sp = t.lastIndexOf(' '); ids[if (sp > 0) t.substring(0, sp) else t] = i }
        cands = FRUITS.flatMap { f -> listOf("$f 침대", "${f}침대").flatMap { t -> listOfNotNull(encode(t)?.let { f to it }, encode(t, firstMark = false)?.let { f to it }) } }
    }

    /** 띄어쓰기마다 ▁를 붙여 가장 긴 조각부터 맞춘다(파이썬 Model.encode와 같음). firstMark=false면 첫 단어에는 ▁를 붙이지 않는다(11/16 새 모델) */
    private fun encode(text: String, firstMark: Boolean = true): IntArray? {
        val out = ArrayList<Int>()
        for ((wi, w0) in text.split(' ').filter { it.isNotEmpty() }.withIndex()) {
            val w = if (wi == 0 && !firstMark) w0 else "▁$w0"; var i = 0
            while (i < w.length) {
                var j = w.length; var hit = -1
                while (j > i) { val id = ids[w.substring(i, j)]; if (id != null) { hit = id; break }; j-- }
                if (hit < 0) return null
                out += hit; i = j
            }
        }
        return out.toIntArray()
    }

    /** 칸마다 글자 확률(로그). [칸 수][어휘 수] */
    fun logProbs(audio: FloatArray): Array<FloatArray> {
        val f = Fbank.compute(audio)
        val n = f.size
        // 파이썬판과 같게: 앞에 첫 칸 3개, 뒤에 마지막 칸 7개를 덧대고, 7칸씩 6칸 간격으로 묶는다
        val pad = ArrayList<FloatArray>(n + 10)
        repeat(3) { pad += f[0] }; pad.addAll(f); repeat(7) { pad += f[n - 1] }
        val t = if (n >= 7) (n - 7) / 6 + 1 else 1
        val x = FloatBuffer.allocate(t * 560)
        for (i in 0 until t) for (k in 0 until 7) { val row = pad[i * 6 + k]; for (d in 0 until 80) x.put((row[d] + negMean[k * 80 + d]) * invStd[k * 80 + d]) }
        x.rewind()
        val inputs = mapOf(
            "x" to OnnxTensor.createTensor(env, x, longArrayOf(1, t.toLong(), 560)),
            "x_length" to OnnxTensor.createTensor(env, IntBuffer.wrap(intArrayOf(t)), longArrayOf(1)),
            "language" to OnnxTensor.createTensor(env, IntBuffer.wrap(intArrayOf(12)), longArrayOf(1)),
            "text_norm" to OnnxTensor.createTensor(env, IntBuffer.wrap(intArrayOf(15)), longArrayOf(1)),
        )
        try {
            sess.run(inputs).use { r ->
                @Suppress("UNCHECKED_CAST")
                val lg = (r[0].value as Array<Array<FloatArray>>)[0]
                return Array(lg.size - 4) { i ->
                    val row = lg[i + 4]; var mx = Float.NEGATIVE_INFINITY; for (v in row) mx = max(mx, v)
                    var s = 0.0; for (v in row) s += exp((v - mx).toDouble())
                    val lse = mx + ln(s).toFloat()
                    FloatArray(row.size) { row[it] - lse }
                }
            }
        } finally { inputs.values.forEach { it.close() } }
    }

    fun score(audio: FloatArray): Result {
        val t0 = System.currentTimeMillis()
        val lp = logProbs(audio)
        val am = IntArray(lp.size) { i -> var b = 0; for (k in lp[i].indices) if (lp[i][k] > lp[i][b]) b = k; b }
        var greedy = 0.0; for (i in lp.indices) greedy += lp[i][am[i]]
        var best: Triple<Double, String, IntArray>? = null   // 점수, 과일, (시작 칸, 끝 칸)
        val perFruit = HashMap<String, Double>()
        for ((f, c) in cands) {
            val (v, se) = prefixViterbi(lp, c)
            if (v > (perFruit[f] ?: Double.NEGATIVE_INFINITY)) perFruit[f] = v
            if (best == null || v > best.first) best = Triple(v, f, se)
        }
        val b = best!!
        val second = perFruit.filterKeys { it != b.second }.values.maxOrNull() ?: Double.NEGATIVE_INFINITY
        val before = (0 until max(b.third[0], 0)).count { am[it] != 0 }
        val after = (b.third[1] + 1 until lp.size).count { am[it] != 0 }
        val diff = (greedy - b.first).toFloat(); val margin = (b.first - second).toFloat()
        val ok = diff <= MAX_DIFF && margin >= MIN_MARGIN && before <= 0
        return Result(if (ok) b.second else null, b.second, diff, margin, before, after, System.currentTimeMillis() - t0)
    }

    /** 앞부분이 ids이고 그 뒤는 아무 말이나 되는 가장 좋은 한 길. 돌려주는 값: (점수, [이름 첫 글자 칸, 이름이 끝난 칸]) */
    private fun prefixViterbi(lp: Array<FloatArray>, ids: IntArray): Pair<Double, IntArray> {
        val l = IntArray(ids.size * 2 + 1) { if (it % 2 == 0) 0 else ids[it / 2] }
        val n = l.size; val tN = lp.size; val neg = -1e30
        val rest = DoubleArray(tN)   // t 뒤 칸들의 가장 높은 값 합
        run { var s = 0.0; for (t in tN - 1 downTo 0) { rest[t] = s; s += lp[t].max() } }
        var al = DoubleArray(n) { neg }; var st = IntArray(n) { -1 }
        al[0] = lp[0][l[0]].toDouble(); al[1] = lp[0][l[1]].toDouble(); st[1] = 0
        val skip = BooleanArray(n) { it > 1 && l[it] != 0 && l[it] != l[it - 2] }
        var bestV = neg; var bestSe = intArrayOf(-1, -1)
        fun fin(t: Int) {
            val k = if (al[n - 1] >= al[n - 2]) n - 1 else n - 2
            val v = al[k] + rest[t]
            if (v > bestV) { bestV = v; bestSe = intArrayOf(st[k], t) }
        }
        fin(0)
        for (t in 1 until tN) {
            val nal = DoubleArray(n); val nst = IntArray(n)
            for (k in 0 until n) {
                var v = al[k]; var s = st[k]; var from = 0
                if (k > 0 && al[k - 1] > v) { v = al[k - 1]; s = st[k - 1]; from = 1 }
                if (skip[k] && al[k - 2] > v) { v = al[k - 2]; s = st[k - 2]; from = 2 }
                if (k == 1 && from == 1) s = t   // 앞 공백에서 첫 글자로 넘어오면 시작은 지금 칸
                nal[k] = v + lp[t][l[k]]; nst[k] = s
            }
            al = nal; st = nst
            fin(t)
        }
        return bestV to bestSe
    }

    fun close() { try { sess.close() } catch (_: Exception) {} }

    companion object {
        val FRUITS = listOf("사과", "포도", "수박", "딸기", "자두", "복숭아", "바나나", "토마토", "키위", "참외", "망고", "오렌지")
        const val MAX_DIFF = 8f
        const val MIN_MARGIN = 10f
    }
}

/** kaldi-native-fbank와 같은 80칸 멜 필터 뱅크(16kHz, 25ms 창, 10ms 간격, 해밍 창, 가장자리 자름, 떨림 없음, 소리 크기는 16비트 정수 범위) */
object Fbank {
    private const val SR = 16000; private const val WIN = 400; private const val HOP = 160; private const val NFFT = 512; private const val BINS = 80
    private val window = DoubleArray(WIN) { 0.54 - 0.46 * cos(2 * PI * it / (WIN - 1)) }
    private fun mel(f: Double) = 1127.0 * ln(1 + f / 700.0)
    private val weights: Array<DoubleArray> = run {
        val lo = mel(20.0); val hi = mel(SR / 2.0); val d = (hi - lo) / (BINS + 1)
        Array(BINS) { b ->
            val l = lo + b * d; val c = l + d; val r = c + d
            DoubleArray(NFFT / 2) { i ->
                val m = mel(i * SR.toDouble() / NFFT)
                if (m > l && m < r) { if (m <= c) (m - l) / (c - l) else (r - m) / (r - c) } else 0.0
            }
        }
    }

    fun compute(audio: FloatArray): List<FloatArray> {
        if (audio.size < WIN) return listOf(FloatArray(BINS) { ln(1.1920929e-7f) })
        val nF = 1 + (audio.size - WIN) / HOP
        val re = DoubleArray(NFFT); val im = DoubleArray(NFFT)
        return List(nF) { fi ->
            val off = fi * HOP
            var mean = 0.0; for (i in 0 until WIN) mean += audio[off + i] * 32768.0
            mean /= WIN
            val x = DoubleArray(WIN) { audio[off + it] * 32768.0 - mean }
            for (i in WIN - 1 downTo 1) x[i] -= 0.97 * x[i - 1]
            x[0] -= 0.97 * x[0]
            java.util.Arrays.fill(re, 0.0); java.util.Arrays.fill(im, 0.0)
            for (i in 0 until WIN) re[i] = x[i] * window[i]
            fft(re, im)
            val pw = DoubleArray(NFFT / 2) { re[it] * re[it] + im[it] * im[it] }
            FloatArray(BINS) { b -> var s = 0.0; val w = weights[b]; for (i in w.indices) if (w[i] != 0.0) s += w[i] * pw[i]; ln(max(s, 1.1920928955078125e-7)).toFloat() }
        }
    }

    private fun fft(re: DoubleArray, im: DoubleArray) {
        val n = re.size; var j = 0
        for (i in 1 until n) { var bit = n shr 1; while (j and bit != 0) { j = j xor bit; bit = bit shr 1 }; j = j xor bit
            if (i < j) { var t = re[i]; re[i] = re[j]; re[j] = t; t = im[i]; im[i] = im[j]; im[j] = t } }
        var len = 2
        while (len <= n) {
            val ang = -2 * PI / len; val wr = cos(ang); val wi = kotlin.math.sin(ang)
            var i = 0
            while (i < n) { var cr = 1.0; var ci = 0.0
                for (k in 0 until len / 2) {
                    val ur = re[i + k]; val ui = im[i + k]
                    val vr = re[i + k + len / 2] * cr - im[i + k + len / 2] * ci; val vi = re[i + k + len / 2] * ci + im[i + k + len / 2] * cr
                    re[i + k] = ur + vr; im[i + k] = ui + vi; re[i + k + len / 2] = ur - vr; im[i + k + len / 2] = ui - vi
                    val nr = cr * wr - ci * wi; ci = cr * wi + ci * wr; cr = nr
                }
                i += len }
            len = len shl 1
        }
    }
}
