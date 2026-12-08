package com.jaljayo.board.audio

import android.annotation.SuppressLint
import android.content.res.AssetManager
import android.media.AudioFormat
import android.media.AudioRecord
import android.media.MediaRecorder
import android.util.Log
import com.k2fsa.sherpa.onnx.FeatureConfig
import com.k2fsa.sherpa.onnx.OfflineDolphinModelConfig
import com.k2fsa.sherpa.onnx.OfflineModelConfig
import com.k2fsa.sherpa.onnx.OfflineRecognizer
import com.k2fsa.sherpa.onnx.OfflineRecognizerConfig
import com.k2fsa.sherpa.onnx.OfflineSenseVoiceModelConfig
import com.k2fsa.sherpa.onnx.SileroVadModelConfig
import com.k2fsa.sherpa.onnx.Vad
import com.k2fsa.sherpa.onnx.VadModelConfig

// 마이크 → 말 끝 감지(silero VAD) → 음성 인식(SenseVoice). 선배 앱과 같은 모델, 음성 인식은 CPU 4스레드.
// 숫자 바꾸기(ITN)는 끈다: 모델이 "삼십 도"처럼 한글 숫자로 학습했기 때문이다.
class Listener(assets: AssetManager, private val onText: (String, Long, NameScorer.Result?, Int) -> Unit) {
    // 11/15 병원용: 정하면 말 조각마다 "과일 12개 + 침대" 점수를 매겨 부르는 이름을 찾는다(NameScorer). 가정용이면 null
    @Volatile var nameScorer: NameScorer? = null
    @Volatile var muted = false          // 알림 소리·알람 소리가 나는 동안에는 듣지 않는다
    // 11/11: 침대가 말하는 동안에도 "잘자요"는 들어서 말을 멈춘다. 그동안은 1.5초씩 짧게 끊어 받아 적고 onBarge로만 넘긴다
    @Volatile var speaking = false
    @Volatile var inSpeech = false
    @Volatile var lastStartWall = 0L      // 11/14: 방금 넘긴 말이 시작된 때(벽시계 ms). "잘자요" 뒤 8초는 이 때로 판단한다
    @Volatile var recDir: java.io.File? = null   // 11/14: 받아쓰기 모델 비교용. 정하면 받아 적은 말 조각을 wav로 남긴다

    /** 구간 전체를 한 배수로 키운다(최고값 0.7, 최대 20배) */
    private fun evenGain(a: FloatArray): FloatArray {
        var peak = 0f; for (v in a) peak = maxOf(peak, kotlin.math.abs(v))
        if (peak <= 0f) return a
        val g = (TARGET / peak).coerceIn(1f, MAX_GAIN)
        return FloatArray(a.size) { (a[it] * g).coerceIn(-1f, 1f) }
    }

    private fun writeWav(f: java.io.File, samples: FloatArray) {
        val pcm = java.nio.ByteBuffer.allocate(samples.size * 2).order(java.nio.ByteOrder.LITTLE_ENDIAN)
        for (v in samples) pcm.putShort((v.coerceIn(-1f, 1f) * 32767).toInt().toShort())
        val h = java.nio.ByteBuffer.allocate(44).order(java.nio.ByteOrder.LITTLE_ENDIAN)
        h.put("RIFF".toByteArray()).putInt(36 + samples.size * 2).put("WAVE".toByteArray()).put("fmt ".toByteArray())
            .putInt(16).putShort(1).putShort(1).putInt(sampleRate).putInt(sampleRate * 2).putShort(2).putShort(16)
            .put("data".toByteArray()).putInt(samples.size * 2)
        f.outputStream().use { it.write(h.array()); it.write(pcm.array()) }
    }

    private fun saveWav(samples: FloatArray, text: String, raw: FloatArray? = null) {
        val dir = recDir ?: return
        try {
            dir.mkdirs()
            val stamp = java.text.SimpleDateFormat("MMdd-HHmmss-SSS", java.util.Locale.US).format(java.util.Date())
            val name = "$stamp.wav"
            if (raw != null && raw.isNotEmpty()) writeWav(java.io.File(dir, "$stamp-raw.wav"), raw)
            writeWav(java.io.File(dir, name), samples)
            java.io.File(dir, "list.tsv").appendText("$name\t$text\n")
        } catch (e: Exception) { Log.w(TAG, "녹음 저장 실패", e) }
    }        // 11/14: 지금 말소리가 이어지는 중인지(듣기 창을 말 끝까지 열어 두는 데 씀)
    @Volatile var onBarge: ((String, NameScorer.Result?) -> Unit)? = null
    @Volatile private var running = false
    private val sampleRate = 16000
    // 말 구간 앞 여유 0.3초(Preroll.kt). 보관은 30초(VAD 구간 최대 8초보다 넉넉히)
    private val preroll = Preroll(sampleRate * 30)
    private val prerollSamples = (sampleRate * 0.3).toInt()
    private val rawPre = Preroll(sampleRate * 30)          // 11/14: 키우기 전 원래 소리(받아쓰기 비교용으로 함께 저장)
    private val tail = FloatArray(sampleRate)     // 11/14: 보드가 말하는 동안의 마지막 소리(키운 소리, 원래 소리). 11/17: 0.4초 → 1초
    private val tailRaw = FloatArray(sampleRate)
    private var tailN = 0L

    // 마이크가 멀어도 듣도록 입력 크기를 자동으로 맞춘다. 작은 소리일수록 많이 키우되 가까이서 말할 때는 깨지지 않게 줄인다
    private var wasSpeaking = false
    private var level = 0f
    private var lastGain = 1f
    private var levelLogAt = 0L
    // 11/26 "현장이 시끄러워 잘못 듣는다 → 가까이 대고 말할 때만 듣게": 가까이 듣기를 켜면 자동 키움을 2배까지만 하고,
    // 원래 소리가 NEAR_MIN보다 작은 조각은 조용한 것으로 지운다(말 끝이 잘리지 않게 한 번 넘으면 0.5초는 그대로 둔다)
    @Volatile var nearOnly = false
    private var nearOpenUntil = 0L
    private fun boost(x: FloatArray) {
        var peak = 0f
        for (v in x) peak = maxOf(peak, kotlin.math.abs(v))
        val maxG = if (nearOnly) NEAR_MAX_GAIN else MAX_GAIN
        if (nearOnly) {
            val t = System.currentTimeMillis()
            if (peak >= NEAR_MIN) nearOpenUntil = t + 500
            if (t > nearOpenUntil) { java.util.Arrays.fill(x, 0f); peak = 0f }
        }
        level = if (peak > level) level * 0.5f + peak * 0.5f else level * 0.98f + peak * 0.02f
        lastGain = (TARGET / maxOf(level, TARGET / maxG)).coerceIn(1f, maxG)
        // 11/14 보드 시험: 조용하다 말이 시작되면 첫 조각을 20배 그대로 키워 첫소리가 찌그러졌다("어"→"허", "오전"→"모조").
        // 이 조각을 키운 결과가 0.9를 넘으면 배수를 바로 줄인다
        if (peak > 0f && peak * lastGain > CEIL) lastGain = maxOf(1f, CEIL / peak)
        for (i in x.indices) x[i] = (x[i] * lastGain).coerceIn(-1f, 1f)
        val now = System.currentTimeMillis()
        if (now >= levelLogAt) { levelLogAt = now + 5000; Log.i(TAG, "입력 크기 최고=%.4f 키움=%.1f배%s".format(peak, lastGain, if (nearOnly) " (가까이 듣기)" else "")) }
    }

    private val vad = Vad(assets, VadModelConfig(
        sileroVadModelConfig = SileroVadModelConfig(model = "models/silero_vad.onnx", threshold = 0.3f,
            minSilenceDuration = 0.6f, minSpeechDuration = 0.25f, windowSize = 512, maxSpeechDuration = 12f),   // 11/15: 말 끝 쉼 0.6초(11/14에는 0.7초에 잘려 1.2초였음, 녹음으로 잘리는 수 확인)
        sampleRate = sampleRate, numThreads = 1,
    ))
    // 11/21 보드 시험: 문제 알람에 "육"이라고 답해도 안 꺼졌다. 일~십을 한 글자씩 말하면 칠·팔만 받아썼다.
    // 0.25초보다 짧은 한 글자 말이 말소리로 잡히지 않았다. 답을 기다릴 때만 0.1초까지 받는다(평소엔 짧은 잡음을 거르려고 그대로 둔다)
    private val answerVad = Vad(assets, VadModelConfig(
        sileroVadModelConfig = SileroVadModelConfig(model = "models/silero_vad.onnx", threshold = 0.3f,
            minSilenceDuration = 0.6f, minSpeechDuration = 0.1f, windowSize = 512, maxSpeechDuration = 12f),
        sampleRate = sampleRate, numThreads = 1,
    ))
    private val fastVad = Vad(assets, VadModelConfig(
        sileroVadModelConfig = SileroVadModelConfig(model = "models/silero_vad.onnx", threshold = 0.3f,
            minSilenceDuration = 0.25f, minSpeechDuration = 0.25f, windowSize = 512, maxSpeechDuration = 1.5f),
        sampleRate = sampleRate, numThreads = 1,
    ))
    // 11/15: 보드 말이 끝난 뒤 0.25초를 따로 들어 목소리가 이어지는지 본다(이어지면 사람이 걸쳐 말한 것 → 끝 1초를 앞에 붙임, 11/17 0.4초에서 늘림)
    private val probeVad = Vad(assets, VadModelConfig(
        sileroVadModelConfig = SileroVadModelConfig(model = "models/silero_vad.onnx", threshold = 0.3f,
            minSilenceDuration = 0.25f, minSpeechDuration = 0.1f, windowSize = 512, maxSpeechDuration = 5f),
        sampleRate = sampleRate, numThreads = 1,
    ))
    private val probeSamples = sampleRate / 4
    private var probing = false
    private val probeX = ArrayList<FloatArray>(); private val probeRaw = ArrayList<FloatArray>(); private var probeLen = 0
    private var heldTail: Pair<FloatArray, FloatArray>? = null
    /** 11/15: 말 구간을 받아 적는 중(구간이 나온 때부터 onText를 부를 때까지). 질문 대기·알람 듣기 구간을 이 동안 닫지 않는다 */
    @Volatile var busy = false

    // 11/15: 보드를 못 쓰게 되기 전 평가 녹음용. 켜면 마이크 소리(키우기 전)를 끊김 없이 16kHz 16비트 PCM으로 저장하고,
    // 보드가 말하는 때·마이크를 막은 때(알람 소리)를 표본 위치와 함께 events.tsv에 적는다. 말 끝 쉼·자기 목소리 시험을 보드 없이 다시 하려고
    private var contOut: java.io.OutputStream? = null; private var contEv: java.io.Writer? = null
    private var contRef: java.io.OutputStream? = null; private var contAec: java.io.OutputStream? = null   // 11/21: 에코 제거가 켜져 있으면 기준 소리(.ref.pcm)·에코 뺀 소리(.aec.pcm)도 같은 시간축으로
    private var contN = 0L; private var contSpeaking = false; private var contMuted = false
    @Volatile var contDir: java.io.File? = null
    @Volatile var contWant = false
    private fun contWrite(buf: ShortArray, n: Int) {
        if (contWant && contOut == null) {
            val d = contDir ?: return; d.mkdirs()
            val stamp = java.text.SimpleDateFormat("MMdd-HHmmss", java.util.Locale.US).format(java.util.Date())
            contOut = java.io.BufferedOutputStream(java.io.FileOutputStream(java.io.File(d, "cont-$stamp.pcm")), 1 shl 16)
            contEv = java.io.File(d, "cont-$stamp.events.tsv").bufferedWriter().also { it.write("표본\t벽시계ms\t일\n") }
            if (aecOn) { contRef = java.io.BufferedOutputStream(java.io.FileOutputStream(java.io.File(d, "cont-$stamp.ref.pcm")), 1 shl 16); contAec = java.io.BufferedOutputStream(java.io.FileOutputStream(java.io.File(d, "cont-$stamp.aec.pcm")), 1 shl 16) }
            contN = 0; contSpeaking = false; contMuted = false; Log.i(TAG, "통째 녹음 시작 cont-$stamp")
        }
        if (!contWant && contOut != null) { try { contOut?.close(); contEv?.close(); contRef?.close(); contAec?.close() } catch (_: Exception) {}; contOut = null; contEv = null; contRef = null; contAec = null; Log.i(TAG, "통째 녹음 끝"); return }
        val o = contOut ?: return
        if (speaking != contSpeaking) { contSpeaking = speaking; contEv?.write("$contN\t${System.currentTimeMillis()}\t${if (speaking) "보드 말 시작" else "보드 말 끝"}\n") }
        if (muted != contMuted) { contMuted = muted; contEv?.write("$contN\t${System.currentTimeMillis()}\t${if (muted) "마이크 막음(알람 소리)" else "마이크 엶"}\n") }
        val b = ByteArray(n * 2); for (i in 0 until n) { b[i * 2] = (buf[i].toInt() and 0xff).toByte(); b[i * 2 + 1] = (buf[i].toInt() shr 8).toByte() }
        o.write(b); contN += n
    }
    private fun pcmBytes(buf: ShortArray, n: Int) = ByteArray(n * 2).also { b -> for (i in 0 until n) { b[i * 2] = (buf[i].toInt() and 0xff).toByte(); b[i * 2 + 1] = (buf[i].toInt() shr 8).toByte() } }
    /** 들은 말·결과를 통째 녹음 기록에 함께 적는다(BoardService가 부름) */
    fun contNote(text: String) { if (contOut != null) try { contEv?.write("$contN\t${System.currentTimeMillis()}\t$text\n"); contEv?.flush() } catch (_: Exception) {} }

    // 11/16: 0.6초 쉼으로 자른 말이 덜 끝났으면("머리를", "알람을", "다리") 바로 넘기지 않고 1.6초 기다린다.
    // 그 안에 말이 이어지면 앞 구간 시작부터 새 구간 끝까지 원래 소리를 합쳐 처음부터 다시 받아쓴다(글자를 잇지 않음).
    // 맥 시험(board_archive_1115/endpoint_test.py, 통째 녹음): 쉬어 말한 3개 모두 한 문장으로 합침, 잘못 합친 것 0, 보드 녹음 464개 중 덜 끝남으로 본 것 9개
    fun incomplete(t: String) = Incomplete.check(t)
    private val HOLD_MS = 2500L   // 11/16: 1.6초는 짧았다("머리를" 뒤 2초 넘게 쉼). 2.5초로 늘려 본다
    /** 11/16: 기다리다 넘긴 덜 끝난 말. 보드가 그 말을 아직 처리하는 중(대답 전)에 다음 말이 오면 합쳐 다시 받아쓴다 */
    private var flushedAudio: FloatArray? = null; private var flushedRaw: FloatArray? = null; private var flushedText = ""; private var flushedStartWall = 0L
    /** 11/26 "일 분 뒤에 알람… 어 만들어 줘"의 뒷말이 버려졌다: 온전한 말도 보낸 뒤 1.5초 안에 이어 말하면, 앞말 처리를 멈추고 합쳐 다시 받아쓴다. 0이면 덜 끝난 말에서 온 것(시간 제한 없음) */
    private var flushedPlainEndWall = 0L
    /** 보드가 넘긴 덜 끝난 말을 아직 처리하는 중이면 그 처리를 멈추고 true(BoardService가 채움) */
    @Volatile var takeBackFragment: () -> Boolean = { false }
    /** 보드가 물은 것의 대답을 기다리는 중이면 true. 이때는 "다리를", "삼십"도 완전한 대답이라 기다리지 않는다 */
    @Volatile var expectAnswer: () -> Boolean = { false }
    private var heldStart = -1L; private var heldEnd = -1L; private var heldStartWall = 0L; private var heldUntil = 0L
    private var heldText = ""; private var heldMs = 0L; private var heldAudio: FloatArray? = null; private var heldRaw: FloatArray? = null

    /** 보류한 말을 그대로 넘긴다(이어지는 말이 없을 때) */
    private fun flushHeld(why: String) {
        val a = heldAudio ?: return
        Log.i(TAG, "덜 끝난 말 \"$heldText\"를 그대로 넘겨요($why)")
        val nm = scoreName(a)
        saveWav(a, heldText + (nm?.let { "\t[이름 ${it.fruit ?: "-"} 1등 ${it.top} 차이 %.1f 격차 %.1f 앞 ${it.before}]".format(it.diff, it.margin) } ?: ""), heldRaw)
        val t = heldText; val ms = heldMs; val heldRaw0 = heldRaw
        heldStart = -1; heldAudio = null; heldRaw = null; busy = false
        lastStartWall = heldStartWall
        flushedAudio = a; flushedRaw = heldRaw0; flushedText = t; flushedStartWall = heldStartWall; flushedPlainEndWall = 0L
        if (t.isNotBlank() || nm?.fruit != null) onText(t, ms, nm, if (nm?.fruit != null) PLAIN else FRAGMENT)
    }

    private fun join(parts: List<FloatArray>): FloatArray { val out = FloatArray(parts.sumOf { it.size }); var o = 0; for (p in parts) { p.copyInto(out, o); o += p.size }; return out }

    private val asr = OfflineRecognizer(assets, OfflineRecognizerConfig(
        featConfig = FeatureConfig(sampleRate = sampleRate, featureDim = 80),
        modelConfig = OfflineModelConfig(
            senseVoice = OfflineSenseVoiceModelConfig(model = "models/asr/model.int8.onnx", language = "ko", useInverseTextNormalization = false),
            tokens = "models/asr/tokens.txt", numThreads = 4,
        ),
    ))

    // 11/14: 숫자 자리만 다시 읽는 두 번째 받아쓰기(Dolphin small). SenseVoice 결과에 아라비아 숫자가 있을 때만 쓴다(NumSplice)
    private val numAsr: OfflineRecognizer? = try {
        OfflineRecognizer(assets, OfflineRecognizerConfig(
            featConfig = FeatureConfig(sampleRate = sampleRate, featureDim = 80),
            modelConfig = OfflineModelConfig(dolphin = OfflineDolphinModelConfig(model = "models/dolphin/model.int8.onnx"),
                tokens = "models/dolphin/tokens.txt", numThreads = 4),
        ))
    } catch (e: Exception) { Log.w(TAG, "숫자용 받아쓰기를 못 불러왔어요", e); null }

    private fun numFix(audio: FloatArray, sv0: String): String {
        val ns = com.jaljayo.board.brain.NumSplice
        val sv = ns.fixSip(sv0)
        val r = numAsr ?: return ns.fixMixed(sv)
        if (!ns.hasDigit(sv)) return sv
        val t0 = System.currentTimeMillis()
        val st = r.createStream(); st.acceptWaveform(audio, sampleRate); r.decode(st)
        val dol = r.getResult(st).text; st.release()
        val out = ns.fixMixed(ns.splice(sv, dol))
        Log.i(TAG, "숫자 다시 읽음(${System.currentTimeMillis() - t0}ms): \"$sv0\" + \"$dol\" → \"$out\"")
        return out
    }

    private var thread: Thread? = null
    // 11/21 에코 제거(EchoCanceller.kt). 켜지면 보드가 말하는 중·알람 소리 중에도 평소 판정기로 듣는다. 못 켜면 null(예전 방식)
    @Volatile var aecOn = false; private set
    /** 11/26: 다음 마이크 조각부터 에코 제거를 처음 상태로 되돌린다(알람이 꺼질 때 BoardService가 켬) */
    @Volatile var resetAecWanted = false

    /** 11/21 에코 제거 시험: 마이크를 놓을 때까지 기다린다(시험이 마이크를 따로 열기 전에) */
    fun stopAndWait() { running = false; thread?.join(3000); thread = null }

    @SuppressLint("MissingPermission")
    fun start() {
        if (running) return
        running = true
        thread = Thread({
            val min = AudioRecord.getMinBufferSize(sampleRate, AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT)
            val rec = AudioRecord(MediaRecorder.AudioSource.VOICE_RECOGNITION, sampleRate, AudioFormat.CHANNEL_IN_MONO,
                AudioFormat.ENCODING_PCM_16BIT, maxOf(min, 512 * 8))
            var aec = EchoCanceller.create()
            aecOn = aec != null; EchoRef.enabled = aecOn
            rec.startRecording()
            Log.i(TAG, "마이크 듣기 시작" + if (aecOn) "(에코 제거 켬)" else "(에코 제거 없음)")
            // 11/21: 에코 제거는 10ms(160개) 단위라 30ms씩 읽는다
            val buf = ShortArray(if (aecOn) 480 else 512)
            val refBuf = ShortArray(buf.size)
            var readN = 0L; var recFp = -1L; var recNs = 0L; var tsAtN = -1_000_000L
            val rts = android.media.AudioTimestamp()
            var statAt = 0L
            // 11/21 보드 시험: 켠 직후 첫 말은 에코 제거가 아직 맞추는 중이라 보드 목소리가 새었다("예", "침예요").
            // 보드 소리가 난 시간이 4초 쌓이고 그동안 에코가 15dB 넘게 줄었을 때부터 에코 뺀 소리로 듣는다(그 전엔 예전 방식)
            var warm = 0L; var eMic = 0.0; var eOut = 0.0; var trusted = false
            var lastRefLoudNs = 0L
            while (running) {
                val n = rec.read(buf, 0, buf.size)
                if (n <= 0) continue
                try { contWrite(buf, n) } catch (e: Exception) { Log.w(TAG, "통째 녹음 실패", e); contWant = false }
                // 11/21 에코 제거: 이 소리가 잡힌 시각(마이크 시각 기록)에 스피커에서 나던 소리를 빼 준다
                var useAec = false
                // 11/26 "알람이 몇 분 울린 뒤 잘자요가 나·아·안으로": 에코 제거가 틀어져 목소리까지 지웠다(저장된 소리 최고 크기 0.3 → 0.001). 알람이 끝나면 처음 상태로
                if (resetAecWanted && aec != null) {
                    resetAecWanted = false
                    aec?.release(); aec = EchoCanceller.create(); warm = 0L; eMic = 0.0; eOut = 0.0; trusted = false
                    if (aec == null) { aecOn = false; EchoRef.enabled = false; Log.e(TAG, "에코 제거를 다시 만들지 못해 예전 방식으로 들어요") } else Log.i(TAG, "에코 제거를 처음 상태로 되돌렸어요")
                }
                val a = aec
                if (a != null && n % 160 == 0) {
                    val nowNs = System.nanoTime()
                    if (readN - tsAtN >= sampleRate / 2) { tsAtN = readN; try { if (rec.getTimestamp(rts, android.media.AudioTimestamp.TIMEBASE_MONOTONIC) == AudioRecord.SUCCESS &&
                        (recFp < 0 || kotlin.math.abs(rts.nanoTime - (recNs + (rts.framePosition - recFp) * 62_500L)) > 2_000_000L)) { recFp = rts.framePosition; recNs = rts.nanoTime } } catch (_: Exception) {} }   // 2ms 넘게 어긋날 때만 다시 맞춘다(EchoRef.Source.refresh와 같은 까닭)
                    // 읽은 순서 = 녹음 프레임 번호(보드 시험: 차이 8ms 안팎). 시각 기록이 없으면 지금 시각에서 거꾸로 센다
                    val t0 = if (recFp >= 0) recNs + (readN - recFp) * 62_500L else nowNs - n * 62_500L
                    EchoRef.render(refBuf, n, t0)
                    var er = 0.0; var em = 0.0
                    for (i in 0 until n) { er += refBuf[i] * refBuf[i].toDouble(); em += buf[i] * buf[i].toDouble() }
                    val micCopy = buf.copyOf(n)
                    val rc = a.process(refBuf, buf, n)
                    // 11/26: 보드가 소리를 안 낸 지 0.5초가 넘었으면 지울 메아리가 없으니 마이크 소리를 그대로 쓴다(틀어진 에코 제거가 목소리를 깎지 못하게)
                    if (er / n > 1075.0) lastRefLoudNs = nowNs
                    else if (nowNs - lastRefLoudNs > 500_000_000L) System.arraycopy(micCopy, 0, buf, 0, n)
                    if (!trusted && er / n > 1075.0) {   // 기준 소리가 -60dBFS(약 33/32768)보다 클 때만 센다
                        var eo = 0.0; for (i in 0 until n) eo += buf[i] * buf[i].toDouble()
                        warm += n; eMic = eMic * 0.995 + em; eOut = eOut * 0.995 + eo
                        if (warm >= sampleRate * 4L && eMic > 31.6 * eOut) { trusted = true; Log.i(TAG, "에코 제거가 맞춰져 이제 보드 말 중에도 들어요(%.1fdB 줄임)".format(10 * Math.log10(eMic / maxOf(eOut, 1.0)))) }
                    }
                    if (rc != 0) { Log.e(TAG, "에코 제거 실패($rc), 예전 방식으로 들어요"); a.release(); aec = null; aecOn = false; EchoRef.enabled = false }
                    else {
                        useAec = trusted && !EchoRef.untimed()
                        try { contRef?.write(pcmBytes(refBuf, n)); contAec?.write(pcmBytes(buf, n)) } catch (_: Exception) {}
                        if (nowNs - statAt > 30_000_000_000L && (speaking || EchoRef.active)) { statAt = nowNs; val st = a.stats(); Log.i(TAG, "에코 제거: 지연 %.0fms ERL %.1fdB ERLE %.1fdB".format(st[0], st[1], st[2])) }
                    }
                }
                readN += n
                // 11/26: 알람 소리가 나는 동안은 에코 제거가 맞춰져 있어도 마이크를 막는다(겹친 말은 "람꺼"처럼 깎여 잘못 받았다). 쉬는 5초에만 받는다
                if (muted) {
                    if (heldAudio != null) flushHeld("마이크 막음")
                    flushedAudio = null; vad.reset(); answerVad.reset(); fastVad.reset(); preroll.reset(); rawPre.reset(); probing = false; heldTail = null; probeX.clear(); probeRaw.clear(); probeLen = 0; continue   // 11/26: 원래 소리 보관함(rawPre)도 비운다. 안 비우면 다시 열린 뒤 말 구간을 엉뚱한 위치(막혀 있던 조용한 부분)에서 잘라 "틀·안"으로 받아썼다
                }
                if (useAec) {
                    // 에코를 뺀 소리라 보드가 말하는 중·알람 중에도 평소처럼 듣는다(말 끝 0.25초 막기·끝 1초 붙이기 없음)
                    if (wasSpeaking) { fastVad.reset(); wasSpeaking = false; probing = false; heldTail = null; probeX.clear(); probeRaw.clear(); probeLen = 0; tailN = 0 }
                } else {
                if ((muted || speaking) && heldAudio != null) flushHeld(if (muted) "마이크 막음" else "보드가 말함")
                if (muted) { flushedAudio = null; vad.reset(); answerVad.reset(); fastVad.reset(); preroll.reset(); rawPre.reset(); probing = false; heldTail = null; probeX.clear(); probeRaw.clear(); probeLen = 0; continue }   // 11/26: 원래 소리 보관함(rawPre)도 비운다. 안 비우면 다시 열린 뒤 말 구간을 엉뚱한 위치(막혀 있던 조용한 부분)에서 잘라 "틀·안"으로 받아썼다
                }
                val raw = FloatArray(n) { buf[it] / 32768f }
                val x = raw.copyOf()
                boost(x)
                if (!useAec && speaking) {
                    flushedAudio = null
                    if (!wasSpeaking) { vad.reset(); answerVad.reset(); preroll.reset(); rawPre.reset(); wasSpeaking = true; probing = false; heldTail = null; probeX.clear(); probeRaw.clear(); probeLen = 0 }
                    for (i in x.indices) { val k = (tailN % tail.size).toInt(); tail[k] = x[i]; tailRaw[k] = raw[i]; tailN++ }
                    fastVad.acceptWaveform(x)
                    while (!fastVad.empty()) {
                        val seg = fastVad.front(); fastVad.pop()
                        val stream = asr.createStream(); stream.acceptWaveform(seg.samples, sampleRate); asr.decode(stream)
                        val text = asr.getResult(stream).text; stream.release()
                        val nm = scoreName(seg.samples)
                        Log.i(TAG, "말하는 중 들음: $text${nm?.let { " | " + nameLog(it) } ?: ""}")
                        if (text.isNotBlank() || nm?.fruit != null) onBarge?.invoke(text, nm)
                    }
                    continue
                }
                if (!useAec && wasSpeaking) {
                    fastVad.reset(); wasSpeaking = false
                    // 11/14 보드 시험: 보드 말이 끝나는 순간 걸쳐 말한 "잘자요"가 "자요"로 잘렸다. 말하는 동안의 마지막 1초(11/17 전에는 0.4초)를 남겨 둔다.
                    // 11/15: 무조건 붙이면 보드 자기 목소리("…요")가 섞인다. 말이 끝난 뒤 0.25초에 목소리가 이어질 때만 붙인다
                    val m = minOf(tailN, tail.size.toLong()).toInt()
                    heldTail = if (m > 0) Pair(FloatArray(m) { tail[((tailN - m + it) % tail.size).toInt()] }, FloatArray(m) { tailRaw[((tailN - m + it) % tail.size).toInt()] }) else null
                    tailN = 0
                    probing = true; probeX.clear(); probeRaw.clear(); probeLen = 0
                }
                var fx = x; var fr = raw
                if (probing) {
                    probeX += x; probeRaw += raw; probeLen += x.size
                    if (probeLen < probeSamples) continue
                    probing = false
                    val px = join(probeX); val pr = join(probeRaw); probeX.clear(); probeRaw.clear(); probeLen = 0
                    probeVad.reset(); probeVad.acceptWaveform(px)
                    val t = heldTail; heldTail = null
                    if (probeVad.isSpeechDetected() && t != null) { fx = t.first + px; fr = t.second + pr; Log.i(TAG, "보드 말 끝에 목소리가 이어져 끝 1초를 붙였어요") }
                    else { fx = px; fr = pr }
                }
                preroll.add(fx); rawPre.add(fr)
                // 두 판정기에 같은 소리를 넣고, 답을 기다리는 동안엔 짧은 말도 받는 쪽의 구간을 쓴다. 안 쓰는 쪽 구간은 버린다
                vad.acceptWaveform(fx); answerVad.acceptWaveform(fx)
                val answering = expectAnswer()
                val vad = if (answering) answerVad else this@Listener.vad
                val unused = if (answering) this@Listener.vad else answerVad
                while (!unused.empty()) unused.pop()
                if (!vad.empty()) busy = true   // 11/15 보드 시험: 말이 끝난 순간과 받아 적기 시작 사이 틈에 알람 소리가 다시 켜졌다. 끝난 구간이 있으면 먼저 바쁨으로 둔다
                inSpeech = vad.isSpeechDetected()
                if (heldAudio != null && !inSpeech && System.currentTimeMillis() > heldUntil && vad.empty()) flushHeld("2.5초 동안 이어지는 말 없음")
                while (!vad.empty()) {
                    val seg = vad.front(); vad.pop()
                    busy = true
                    var holding = false
                    try {
                    val t0 = System.currentTimeMillis()
                    lastStartWall = t0 - (preroll.total - seg.start) * 1000L / sampleRate
                    val stream = asr.createStream()
                    // 11/16: 보류한 말이 있고 이 구간이 기한 안에 시작했으면 보류한 구간 시작부터 이 구간 끝까지 한 번에 받아쓴다
                    // 맥 시험과 같은 기준: 보류한 구간 끝에서 다음 구간 시작까지 1.6초 이내일 때만 합친다
                    // 11/16 보드 시험: 2.5초가 끝날 때 이미 말하는 중이면 들고 기다린다. 그 말이 들어오면 몇 초 뒤에 시작했든 합친다
                    // (예전에는 여기서 "2.5초 뒤에 시작"이라며 먼저 넘겨 "머리를"과 "이십도 내려줘"가 따로 처리됐다)
                    // 11/25: "머리" 하고 한참 쉰 뒤 "잘자요"가 "머리 잘 자요"로 합쳐졌다. 앞말이 끝나고 2.5초가 지난 뒤 시작한 말은 합치지 않고, 앞말은 따로 넘긴다
                    if (heldAudio != null && heldStart >= 0 && seg.start.toLong() - heldEnd > sampleRate * HOLD_MS / 1000) {
                        flushHeld("2.5초 넘게 쉰 뒤의 말이라 합치지 않음"); flushedAudio = null; flushedRaw = null
                    }
                    val merge = heldAudio != null && heldStart >= 0
                    val heldText0 = heldText
                    val segStart = if (merge) heldStart else seg.start.toLong()
                    val segEnd = seg.start.toLong() + seg.samples.size
                    if (merge) { Log.i(TAG, "덜 끝난 말 \"$heldText\"에 이어진 말을 합쳐 다시 받아써요"); lastStartWall = heldStartWall }
                    val boosted = if (merge) rawPre.withPreroll(segEnd, FloatArray(0), (segEnd - segStart).toInt() + prerollSamples) else preroll.withPreroll(seg.start.toLong(), seg.samples, prerollSamples)
                    // 같은 구간의 원래 소리: 구간 끝 위치에서 받아쓰기에 넘길 길이만큼 앞
                    val rawAudio = if (merge) boosted else rawPre.withPreroll(seg.start.toLong() + seg.samples.size, FloatArray(0), boosted.size)
                    if (merge) { heldAudio = null; heldRaw = null; heldStart = -1 }
                    // 11/14: 조각마다 배수가 달라지는 키운 소리 대신, 원래 소리를 구간 전체 한 배수로 고르게 키워 받아쓰기에 넘긴다
                    // (같은 녹음에서 "모전"→"오전"으로 바로 읽힘). 키운 소리는 말 구간을 찾는 데만 쓴다
                    var audio = if (rawAudio.size == boosted.size) evenGain(rawAudio) else boosted
                    var rawOut = rawAudio
                    // 11/16 보드 시험: "머리를"을 넘긴 뒤 보드가 처리하는 동안 "삼십 도 올려"가 와서 따로 버려졌다.
                    // 넘긴 말을 아직 처리하는 중이면 그 처리를 멈추고, 넘긴 말 소리 + 0.3초 쉼 + 이번 소리를 한 번에 다시 받아쓴다
                    val fa = flushedAudio; val fr0 = flushedRaw; flushedAudio = null; flushedRaw = null
                    val withinGap = flushedPlainEndWall == 0L || lastStartWall - flushedPlainEndWall <= 1500
                    val late = !merge && fa != null && withinGap && takeBackFragment()
                    if (late) {
                        Log.i(TAG, "넘긴 말 \"$flushedText\"를 아직 처리하는 중이라 멈추고 이번 말과 합쳐 다시 받아써요")
                        val gap = FloatArray(sampleRate * 3 / 10)
                        audio = fa!! + gap + audio
                        rawOut = (fr0 ?: fa) + gap + rawAudio
                        lastStartWall = flushedStartWall
                    }
                    stream.acceptWaveform(audio, sampleRate)
                    asr.decode(stream)
                    val text0 = asr.getResult(stream).text
                    stream.release()
                    var text = numFix(audio, text0)
                    // 11/25: 합친 뒷말이 부르는 말 하나뿐이면("잘자요", "사과 침대") 앞말은 버리고 부르는 말만 넘긴다
                    if (merge || late) {
                        val prev = if (merge) heldText0 else flushedText
                        val bare = text.replace(" ", "").trimEnd('.', '?', '!'); val pb = prev.replace(" ", "").trimEnd('.', '?', '!')
                        val rest = if (pb.isNotEmpty() && bare.startsWith(pb)) bare.substring(pb.length) else null
                        if (rest != null && rest.isNotEmpty() && (com.jaljayo.board.brain.Hearing.wakeOnly(rest) || Regex("^[가-힣]{1,4}침대$").matches(rest))) {
                            Log.i(TAG, "합친 말 \"$text\"의 뒷말이 부르는 말이라 앞말 \"$prev\"는 버리고 부르는 말만 넘겨요")
                            text = if (rest.endsWith("침대")) rest.removeSuffix("침대") + " 침대" else rest
                            val only = preroll.withPreroll(seg.start.toLong(), seg.samples, prerollSamples)
                            audio = only; rawOut = only
                        }
                    }
                    val ms = System.currentTimeMillis() - t0
                    // 위치 기준 확인용: 구간 끝 뒤 남은 샘플(말 끝 침묵 0.4초 언저리면 기준이 맞음)
                    Log.d(TAG, "구간 start=${seg.start} len=${seg.samples.size} 받은 샘플=${preroll.total} 끝 뒤=${preroll.total - seg.start - seg.samples.size}")
                    Log.i(TAG, "들음(${ms}ms): $text")
                    // 11/21 에코 제거 중: 보드 말과 거의 같은 글이면 자기 목소리로 보고 버린다(EchoRef.selfEcho)
                    if (useAec && !merge && !late) EchoRef.selfEcho(text, lastStartWall)?.let { said ->
                        Log.i(TAG, "보드 자기 목소리로 보고 버렸어요: \"$text\" (보드 말 \"$said\")"); contNote("자기 목소리로 버림 \"$text\"")
                        continue
                    }
                    if (!merge && !late && incomplete(text) && (useAec || !speaking) && !expectAnswer()) {
                        heldStart = segStart; heldEnd = segEnd; heldStartWall = lastStartWall; heldUntil = System.currentTimeMillis() + HOLD_MS
                        heldText = text; heldMs = ms; heldAudio = audio; heldRaw = rawOut; holding = true
                        Log.i(TAG, "덜 끝난 말 \"$text\" — 2.5초 동안 이어지는 말을 기다려요")
                        continue
                    }
                    val nm = scoreName(audio)
                    if (nm != null) Log.i(TAG, nameLog(nm))
                    saveWav(audio, (if (text == text0) text else "$text0\t$text") + (nm?.let { "\t[이름 ${it.fruit ?: "-"} 1등 ${it.top} 차이 %.1f 격차 %.1f 앞 ${it.before}]".format(it.diff, it.margin) } ?: ""), rawOut)
                    if (text.isNotBlank() || nm?.fruit != null) {
                        // 11/26: 온전한 말도 1.5초 동안은 이어진 말과 합칠 수 있게 소리를 남겨 둔다(보드가 처리하는 중일 때만 합침)
                        if (!late) { flushedAudio = audio; flushedRaw = rawOut; flushedText = text; flushedStartWall = lastStartWall; flushedPlainEndWall = lastStartWall + audio.size * 1000L / sampleRate }
                        onText(text, ms, nm, if (late) MERGED else PLAIN)
                    }
                    } finally { busy = holding }
                }
            }
            rec.stop(); rec.release()
            aec?.release(); aecOn = false; EchoRef.enabled = false
        }, "listener").also { it.start() }
    }

    fun stop() { running = false }

    private fun scoreName(a: FloatArray): NameScorer.Result? = nameScorer?.let { s ->
        try { s.score(a) } catch (e: Throwable) { Log.w(TAG, "이름 점수 실패", e); null }
    }
    private fun nameLog(r: NameScorer.Result) =
        "이름 점수(${r.ms}ms): 1등 ${r.top} 차이 %.1f 격차 %.1f 앞 ${r.before} 뒤 ${r.after} → ${r.fruit ?: "이름 아님"}".format(r.diff, r.margin)

    companion object {
        const val PLAIN = 0; const val FRAGMENT = 1; const val MERGED = 2
        const val TAG = "JaljayoListen"
        private const val TARGET = 0.7f     // 말소리를 맞출 크기
        private const val MAX_GAIN = 20f    // 최대로 키우는 배수
        private const val NEAR_MAX_GAIN = 2f   // 11/26: 가까이 듣기일 때 최대 배수
        const val NEAR_MIN = 0.08f            // 11/26: 가까이 듣기일 때 말로 볼 원래 소리 최고 크기(가까이서 말하면 0.2 안팎, 현장 잡음 0.05 안팎)
        private const val CEIL = 0.9f       // 키운 소리가 넘지 않을 크기(넘으면 찌그러진다)
    }
}

/** 11/16: 덜 끝난 말 판정(조사로 끝남·부위 이름만·숫자만). 시험에서 같은 함수를 쓴다 */
object Incomplete {
    private val PARTICLE_END = Regex("(을|를|은|는|이|가|에|에서|로|으로|랑|하고|까지)$")
    private val HEAD_ONLY = setOf("머리", "다리", "알람", "자세", "예약", "등", "둘 다", "전부", "머리랑", "다리랑")
    // 11/16 보드 시험: "삼십 (쉼) 이십 해 줘"에서 "삼십"만 먼저 처리됐다. 숫자만 있는 말도 덜 끝난 말로 본다(보드가 물은 게 없을 때만)
    private val NUM_ONLY = Regex("(?=.*[0-9십백])[0-9영일이삼사오육칠팔구십백 ]+도?")
    fun check(t: String): Boolean {
        val x = t.trim().trimEnd('.', '?', '!', ',', ' ')
        if (x.isEmpty()) return false
        return x in HEAD_ONLY || PARTICLE_END.containsMatchIn(x) || NUM_ONLY.matches(x)
    }
}
