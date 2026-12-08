package com.jaljayo.board.audio

import android.annotation.SuppressLint
import android.media.AudioAttributes
import android.media.AudioFormat
import android.media.AudioRecord
import android.media.AudioTimestamp
import android.media.AudioTrack
import android.media.MediaRecorder
import android.media.audiofx.AcousticEchoCanceler
import android.media.audiofx.NoiseSuppressor
import android.util.Log
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import kotlin.math.PI
import kotlin.math.sin

// 11/21 에코 제거 시험: 보드가 낸 소리(기준 소리)와 마이크 소리를 같은 시간축으로 함께 저장한다.
// 시험음(쓸어 올리는 소리) → 보드 목소리 문장들 → 알람 삐삐 소리를 16kHz로 한 번에 내고, 마이크 설정마다(소리 종류, 기기 에코 제거 붙임/안 붙임) 녹음한다.
// 저장: files/aec/<시각>/ref.pcm(낸 소리), mic-<설정>.pcm(마이크), meta.json(재생·녹음 시각 기록, 기기 에코 제거 상태). 모두 16kHz 16비트 모노.
// 맥에서 두 소리를 맞대어 재생→녹음 지연, 기기 에코 제거가 실제로 빼는지를 잰다(BoardService "aectest" 메시지로 시작)
object AecTest {
    private const val TAG = "JaljayoAec"
    private const val SR = 16000

    /** 낼 소리를 만든다. 문장 소리는 Speaker가 실제로 내는 소리를 16kHz로 바꾼 것 */
    fun buildRef(texts: List<String>, clip: (String) -> Pair<ShortArray, Int>, marks: JSONArray): FloatArray {
        val out = ArrayList<Float>()
        fun silence(s: Double) { repeat((s * SR).toInt()) { out += 0f } }
        fun mark(name: String, from: Int) { marks.put(JSONObject().put("name", name).put("from", from).put("to", out.size)) }
        silence(1.0)
        // 쓸어 올리는 소리 1초(100Hz → 7000Hz, 로그), 크기 0.5
        val f0 = 100.0; val f1 = 7000.0; val T = 1.0; val k = Math.log(f1 / f0)
        var a = out.size
        for (i in 0 until (T * SR).toInt()) { val t = i.toDouble() / SR; out += (0.5 * sin(2 * PI * f0 * T / k * (Math.exp(t / T * k) - 1))).toFloat() }
        mark("sweep", a); silence(1.0)
        for (t in texts) {
            a = out.size
            val (pcm, rate) = try { clip(t) } catch (e: Exception) { Log.w(TAG, "문장 소리 실패: $t", e); continue }
            for (v in resample(FloatArray(pcm.size) { pcm[it] / 32768f }, rate, SR)) out += v
            mark("say:$t", a); silence(1.2)
        }
        // 알람 소리와 같은 모양(880Hz 0.15초·쉼 0.1초·0.15초·쉼 0.6초) 3번, 크기 0.9×0.55
        a = out.size
        repeat(3) { for (i in 0 until SR) { val s = i.toDouble() / SR; out += if (s < 0.15 || (s >= 0.25 && s < 0.40)) (0.9 * 0.55 * sin(2 * PI * 880 * i / SR)).toFloat() else 0f } }
        mark("alarm", a); silence(1.0)
        return out.toFloatArray()
    }

    /** 표본 빠르기 바꾸기(창 씌운 sinc, 낮추는 쪽은 저역 통과 포함). 기준 소리를 마이크 빠르기(16kHz)에 맞출 때 쓴다 */
    fun resample(x: FloatArray, from: Int, to: Int): FloatArray {
        if (from == to || x.isEmpty()) return x
        val ratio = to.toDouble() / from
        val n = (x.size * ratio).toInt()
        val cut = minOf(1.0, ratio) * 0.95          // 저역 통과(입력 기준 나이퀴스트 비율)
        val half = 16                              // 한쪽 탭 수(입력 표본 기준, 낮출 땐 늘림)
        val span = (half / minOf(1.0, ratio)).toInt()
        val y = FloatArray(n)
        for (j in 0 until n) {
            val c = j / ratio; val i0 = Math.floor(c).toInt()
            var s = 0.0; var w = 0.0
            for (i in i0 - span + 1..i0 + span) {
                if (i < 0 || i >= x.size) continue
                val d = c - i
                val sinc = if (Math.abs(d) < 1e-9) cut else sin(PI * d * cut) / (PI * d)
                val win = 0.5 + 0.5 * Math.cos(PI * d / (span + 1))
                val h = sinc * win; s += x[i] * h; w += h
            }
            y[j] = if (w != 0.0) (s / w * 1.0).toFloat() else 0f
        }
        return y
    }

    private fun source(name: String) = when (name) {
        "vc" -> MediaRecorder.AudioSource.VOICE_COMMUNICATION
        "mic" -> MediaRecorder.AudioSource.MIC
        "unp" -> MediaRecorder.AudioSource.UNPROCESSED
        else -> MediaRecorder.AudioSource.VOICE_RECOGNITION
    }

    /** cfgs 예: ["vr", "vc+aec", "vc", "mic+aec"]. 하나씩 같은 소리를 내며 녹음한다 */
    @SuppressLint("MissingPermission")
    fun run(dir: File, ref: FloatArray, marks: JSONArray, cfgs: List<String>, gain: Float, log: (String) -> Unit) {
        dir.mkdirs()
        val meta = JSONObject().put("sr", SR).put("marks", marks).put("gain", gain.toDouble())
            .put("aecAvailable", AcousticEchoCanceler.isAvailable()).put("nsAvailable", NoiseSuppressor.isAvailable())
        val refPcm = ShortArray(ref.size) { (ref[it].coerceIn(-1f, 1f) * 32767).toInt().toShort() }
        File(dir, "ref.pcm").writeBytes(toBytes(refPcm))
        val runs = JSONArray()
        for (cfg in cfgs) {
            val r = JSONObject().put("cfg", cfg)
            try { one(dir, refPcm, cfg, gain, r) } catch (e: Exception) { Log.e(TAG, "시험 실패 $cfg", e); r.put("error", e.toString()) }
            runs.put(r); log("에코 시험 $cfg: ${r.optString("error", "끝")}")
            Thread.sleep(500)
        }
        meta.put("runs", runs)
        File(dir, "meta.json").writeText(meta.toString(2))
        log("에코 시험 저장: ${dir.absolutePath}")
    }

    @SuppressLint("MissingPermission")
    private fun one(dir: File, refPcm: ShortArray, cfg: String, gain: Float, r: JSONObject) {
        val parts = cfg.split("+"); val src = parts[0]; val wantAec = "aec" in parts; val wantNs = "ns" in parts
        val min = AudioRecord.getMinBufferSize(SR, AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT)
        val rec = AudioRecord(source(src), SR, AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT, maxOf(min, 512 * 8))
        var aec: AcousticEchoCanceler? = null; var ns: NoiseSuppressor? = null
        if (wantAec) {
            aec = AcousticEchoCanceler.create(rec.audioSessionId)
            r.put("aecCreated", aec != null)
            aec?.let { e -> val en = e.setEnabled(true); r.put("aecSetEnabled", en).put("aecEnabled", e.enabled).put("aecHasControl", e.hasControl())
                r.put("aecName", e.descriptor.name).put("aecImpl", e.descriptor.implementor) }
        }
        if (wantNs) { ns = NoiseSuppressor.create(rec.audioSessionId); ns?.setEnabled(true); r.put("nsCreated", ns != null) }
        val track = AudioTrack.Builder()
            .setAudioAttributes(AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_ASSISTANT).setContentType(AudioAttributes.CONTENT_TYPE_SPEECH).build())
            .setAudioFormat(AudioFormat.Builder().setSampleRate(SR).setEncoding(AudioFormat.ENCODING_PCM_16BIT).setChannelMask(AudioFormat.CHANNEL_OUT_MONO).build())
            .setTransferMode(AudioTrack.MODE_STATIC).setBufferSizeInBytes(refPcm.size * 2).build()
        track.write(refPcm, 0, refPcm.size); track.setVolume(gain)
        val mic = java.io.ByteArrayOutputStream()
        val buf = ShortArray(512); var got = 0L
        val recTs = JSONArray(); val trkTs = JSONArray()
        rec.startRecording()
        // 녹음이 자리 잡을 때까지 0.5초 먼저 받는다
        val warm = SR / 2
        while (got < warm) { val n = rec.read(buf, 0, buf.size); if (n > 0) { mic.write(toBytes(buf, n)); got += n } }
        track.play()
        val playAt = got
        val total = refPcm.size + SR * 3 / 2
        val ts = AudioTimestamp(); var lastTs = 0L
        while (got < playAt + total) {
            val n = rec.read(buf, 0, buf.size); if (n <= 0) continue
            mic.write(toBytes(buf, n)); got += n
            if (got - lastTs >= SR / 4) {   // 0.25초마다 두 쪽의 시각 기록(같은 단조 시계)
                lastTs = got
                if (rec.getTimestamp(ts, AudioTimestamp.TIMEBASE_MONOTONIC) == AudioRecord.SUCCESS) recTs.put(JSONArray().put(ts.framePosition).put(ts.nanoTime).put(got))
                if (track.getTimestamp(ts)) trkTs.put(JSONArray().put(ts.framePosition).put(ts.nanoTime))
            }
        }
        track.stop(); track.release()
        rec.stop(); aec?.release(); ns?.release(); rec.release()
        File(dir, "mic-${cfg.replace('+', '_')}.pcm").writeBytes(mic.toByteArray())
        r.put("playCalledAtMicSample", playAt).put("micSamples", got).put("recTs", recTs).put("trackTs", trkTs)
    }

    private fun toBytes(s: ShortArray, n: Int = s.size): ByteArray {
        val b = ByteArray(n * 2); for (i in 0 until n) { b[i * 2] = (s[i].toInt() and 0xff).toByte(); b[i * 2 + 1] = (s[i].toInt() shr 8).toByte() }; return b
    }
}
