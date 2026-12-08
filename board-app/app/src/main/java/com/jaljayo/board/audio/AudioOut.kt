package com.jaljayo.board.audio

import android.media.AudioAttributes
import android.media.AudioFormat
import android.media.AudioTimestamp
import android.media.AudioTrack
import android.os.Process
import android.util.Log
import java.util.concurrent.CopyOnWriteArrayList

// 11/21 에코 제거용 소리 내보내기: 보드가 내는 모든 소리(말·알람·띠링)를 늘 열어 둔 소리 길 하나(48kHz)로 섞어 낸다.
// 보드 시험: 소리마다 AudioTrack을 따로 열면 재생 시각 기록(getTimestamp)이 소리마다 1에서 2ms씩 다르게 어긋났고(첫 기록은 36ms까지),
// 에코 제거가 문장마다 다시 맞추느라 문장 앞부분 에코가 새어 받아써졌다("오 도", "도화기 상품 얼마").
// 한 길로 내면 낸 소리와 마이크 사이 지연이 늘 같다. 섞은 소리를 16kHz로도 같이 만들어 두고(기준 소리), Listener가 마이크 시각에 맞춰 꺼내 간다.
// 소리 길을 계속 열어 두므로 USB 소리 장치가 무음 뒤 첫소리를 삼키는 일(11/17·11/19)도 생기지 않는다.
// 열지 못하면 ok=false이고, 말·알람·띠링은 예전처럼 소리마다 AudioTrack을 연다(에코 제거도 쓰지 않음)
object AudioOut {
    private const val TAG = "JaljayoOut"
    const val OUT = 48000
    const val SR = 16000
    private const val CH = 480                       // 10ms씩 섞어 쓴다
    private const val BUF_MS = 250                   // 장치에 미리 넣어 두는 양. 11/23: 수퍼토닉이 말을 만드는 동안 끊겨(underrun) 150 → 400 → 늦게 나와서 250

    class Clip internal constructor(val out: FloatArray, val ref: FloatArray, val gain: Float, val loop: Boolean, val chime: Boolean = false) {
        @Volatile internal var pos = 0                   // 다음에 섞을 48kHz 자리
        @Volatile var cancelled = false
        @Volatile internal var fade = -1                 // 11/24: 0 이상이면 줄여 끄는 중(남은 프레임 수)
        @Volatile var endFrame = -1L; internal set       // 마지막 소리를 쓴 뒤의 출력 프레임 번호(다 썼으면 0 이상)
    }

    @Volatile var ok = false; private set
    private val clips = CopyOnWriteArrayList<Clip>()
    @Volatile private var track: AudioTrack? = null
    @Volatile private var written = 0L               // 장치에 쓴 48kHz 프레임 수
    private val ring = FloatArray(SR * 4)            // 기준 소리(16kHz). 출력 프레임 f는 ring[(f/3) % size]
    private val tsLock = Any()
    private var tsFrame = 0L; private var tsNanos = 0L; @Volatile private var timed = false; private var tsAt = 0L
    private val ts = AudioTimestamp()

    private fun open(): AudioTrack {
        val min = AudioTrack.getMinBufferSize(OUT, AudioFormat.CHANNEL_OUT_MONO, AudioFormat.ENCODING_PCM_16BIT)
        return AudioTrack.Builder()
            .setAudioAttributes(AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_ASSISTANT).setContentType(AudioAttributes.CONTENT_TYPE_SPEECH).build())
            .setAudioFormat(AudioFormat.Builder().setSampleRate(OUT).setEncoding(AudioFormat.ENCODING_PCM_16BIT).setChannelMask(AudioFormat.CHANNEL_OUT_MONO).build())
            .setTransferMode(AudioTrack.MODE_STREAM).setBufferSizeInBytes(maxOf(min, OUT * BUF_MS / 1000 * 2)).build()
            .also { it.play() }
    }

    @Synchronized fun start(): Boolean {
        if (ok) return true
        try { track = open() } catch (e: Exception) { Log.e(TAG, "소리 길을 못 열었어요(소리마다 따로 열어요)", e); return false }
        ok = true
        Thread({ Process.setThreadPriority(Process.THREAD_PRIORITY_URGENT_AUDIO); loop() }, "audio-out").apply { isDaemon = true }.start()
        Log.i(TAG, "소리 길 열음(48kHz 하나로 섞어 냄)")
        return true
    }

    private fun loop() {
        val out = ShortArray(CH); val acc = FloatArray(CH); val acc16 = FloatArray(CH / 3)
        val rnd = java.util.Random(7)
        while (true) {
            java.util.Arrays.fill(acc, 0f); java.util.Arrays.fill(acc16, 0f)
            for (c in clips) {
                if (c.cancelled) { c.endFrame = written; clips.remove(c); continue }
                var p = c.pos
                var faded = false
                for (i in 0 until CH) {
                    if (p >= c.out.size) { if (c.loop) p = 0 else break }
                    var g = c.gain
                    if (c.fade >= 0) { if (c.fade == 0) { faded = true; break }; g *= c.fade.toFloat() / FADE; c.fade-- }
                    acc[i] += c.out[p] * g
                    if (i % 3 == 0) { val k = p / 3; if (k < c.ref.size) acc16[i / 3] += c.ref[k] * g }
                    p++
                }
                c.pos = p
                if (faded) { c.endFrame = written + CH; clips.remove(c); continue }
                if (!c.loop && p >= c.out.size) { c.endFrame = written + CH; clips.remove(c) }
            }
            // 기준 소리를 먼저 적고 장치에 쓴다(마이크가 그 소리를 받기 전에 늘 준비돼 있게)
            val g0 = written / 3
            for (i in acc16.indices) ring[((g0 + i) % ring.size).toInt()] = acc16[i]
            // 11/17: 완전한 무음이 이어지면 USB 장치가 출력을 꺼 두었다 첫소리를 삼켰다. 귀에 안 들리는 작은 잡음(최대 6/32768)을 늘 섞는다
            for (i in 0 until CH) {
                var v = (soft(acc[i]) * 32767).toInt()
                if (kotlin.math.abs(v) <= 4) v = if (rnd.nextBoolean()) 3 + rnd.nextInt(4) else -3 - rnd.nextInt(4)
                out[i] = v.toShort()
            }
            val t = track
            val n = try { t?.write(out, 0, CH) ?: -1 } catch (e: Exception) { -1 }
            if (n == CH) { written += CH; continue }
            // 장치가 빠졌다 다시 꽂히는 등으로 쓰기가 실패하면 소리 길을 다시 연다
            Log.w(TAG, "소리 쓰기 실패($n), 소리 길을 다시 열어요")
            synchronized(tsLock) { timed = false }
            try { t?.release() } catch (_: Exception) {}
            track = null
            Thread.sleep(500)
            try { track = open(); synchronized(tsLock) { written = 0; timed = false }; java.util.Arrays.fill(ring, 0f) } catch (e: Exception) { Log.e(TAG, "소리 길 다시 열기 실패", e) }
        }
    }

    private const val FADE = OUT / 50                // 11/24: 알림 소리를 끌 때 0.02초 동안 줄여 끈다(뚝 끊기는 소리 막기)

    /** 11/24 "띠링 소리 겹쳤어": 두 소리가 겹쳐 합이 1을 넘으면 예전에는 잘라 냈다(coerceIn, 깨지는 소리).
     *  0.8까지는 그대로 두고, 넘는 부분은 부드럽게 눌러 1에 닿지 않게 한다 */
    private fun soft(x: Float): Float {
        val a = kotlin.math.abs(x); if (a <= 0.8f) return x
        val y = 0.8f + 0.2f * kotlin.math.tanh((a - 0.8f) / 0.2f)
        return if (x < 0) -y else y
    }

    /** 소리를 섞어 낸다. pcm: 16비트 모노, rate: 그 빠르기, loop: 멈출 때까지 되풀이, chime: 알림 소리(띠링)
     *  11/24: 새 소리가 들어오면 아직 나고 있는 알림 소리는 0.02초 동안 줄여 끈다(띠링과 말·다른 띠링이 겹치지 않게) */
    fun play(pcm: ShortArray, rate: Int, gain: Float, loop: Boolean = false, chime: Boolean = false): Clip {
        val f = FloatArray(pcm.size) { pcm[it] / 32768f }
        val c = Clip(AecTest.resample(f, rate, OUT), AecTest.resample(f, rate, SR), gain, loop, chime)
        var cut = 0
        for (o in clips) if (o.chime && o.fade < 0 && !o.cancelled && o.pos < o.out.size) { o.fade = FADE; cut++ }
        if (cut > 0) Log.i(TAG, "새 소리가 시작돼 나고 있던 알림 소리 ${cut}개를 줄여 껐어요(${if (chime) "알림 소리" else "말·알람"})")
        clips += c
        return c
    }

    /** 장치에 미리 넣어 두는 양만큼 스피커가 늦게 낸다(ms). 소리 끝을 기다릴 때 더한다 */
    val LATENCY_MS: Long get() = BUF_MS.toLong()
    fun stop(c: Clip?) { c?.cancelled = true }

    /** 지금 스피커로 나가고 있는 출력 프레임(재생 시각 기록 기준). 모르면 -1 */
    private fun frameAt(t: Long): Double {
        refresh()
        synchronized(tsLock) { return if (timed) tsFrame + (t - tsNanos) * OUT / 1e9 else -1.0 }
    }

    /** 0.1초마다 재생 시각 기록을 본다. 지금 기준과 2ms 넘게 어긋날 때만(처음, 끊김 뒤) 다시 맞춘다 */
    private fun refresh() {
        val now = System.nanoTime()
        synchronized(tsLock) {
            if (timed && now - tsAt < 100_000_000L) return
            tsAt = now
            val t = track ?: return
            try {
                if (!t.getTimestamp(ts) || ts.framePosition <= 0) return
                val dev = ts.framePosition - (tsFrame + (ts.nanoTime - tsNanos) * OUT / 1e9)
                if (!timed || kotlin.math.abs(dev) > OUT * 0.002) {
                    if (timed) Log.i(TAG, "재생 시각 다시 맞춤: %.1fms 어긋남".format(dev * 1000.0 / OUT))
                    tsFrame = ts.framePosition; tsNanos = ts.nanoTime; timed = true
                }
            } catch (_: Exception) {}
        }
    }

    /** 다 낼 때까지(스피커로 마지막 소리가 나갈 때까지) 기다린다. stop()이 true가 되면 멈춘다 */
    fun waitDone(c: Clip, stop: () -> Boolean) {
        val limit = System.currentTimeMillis() + (c.out.size * 1000L / OUT) + 3000
        while (System.currentTimeMillis() < limit) {
            if (stop()) { c.cancelled = true; return }
            val end = c.endFrame
            if (end >= 0) { val f = frameAt(System.nanoTime()); if (f < 0 || f >= end) return }
            Thread.sleep(10)
        }
        c.cancelled = true
    }

    /** 재생 시각을 아직 모른 채 소리를 내는 중이면 true(그동안은 에코를 뺄 수 없다) */
    fun untimed(): Boolean { if (!ok) return true; refresh(); return !timed && clips.isNotEmpty() }
    val busy: Boolean get() = clips.isNotEmpty()

    /** 마이크 소리 n개(첫 소리가 t0 나노초에 잡힘)와 같은 때 스피커에서 나던 소리(16kHz)를 out에 채운다 */
    fun render(out: ShortArray, n: Int, t0: Long) {
        val f0 = frameAt(t0)
        val w = written
        for (i in 0 until n) {
            var v = 0f
            if (f0 >= 0) {
                val g = (f0 + i * 3.0) / 3.0             // 16kHz 자리(소수)
                val k = g.toLong(); val a = (g - k).toFloat()
                if (k >= 0 && k + 1 < w / 3 && k > w / 3 - ring.size + 1)
                    v = ring[(k % ring.size).toInt()] * (1 - a) + ring[((k + 1) % ring.size).toInt()] * a
            }
            out[i] = (v.coerceIn(-1f, 1f) * 32767).toInt().toShort()
        }
    }
}
