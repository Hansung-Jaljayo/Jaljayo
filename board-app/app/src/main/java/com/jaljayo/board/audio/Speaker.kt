package com.jaljayo.board.audio

import android.content.Context
import android.media.AudioAttributes
import android.media.AudioFormat
import android.media.AudioTrack
import android.util.Log
import com.k2fsa.sherpa.onnx.OfflineTts
import com.k2fsa.sherpa.onnx.OfflineTtsConfig
import com.k2fsa.sherpa.onnx.GenerationConfig
import com.k2fsa.sherpa.onnx.OfflineTtsModelConfig
import com.k2fsa.sherpa.onnx.OfflineTtsSupertonicModelConfig
import java.io.File
import java.util.concurrent.Executors

// 대답 문장을 소리로 낸다. 11/11 결정: 수퍼토닉 3 여자3 목소리(F3), 원래 속도, 쉼표 자리만 0.4초.
// sherpa-onnx 8비트 판(sherpa-onnx-supertonic-3-tts-int8-2026-05-11). 모델 파일은 경로가 필요해 처음 켤 때 앱 저장 공간으로 복사한다.
// 11/18: 우리가 학습한 목소리(VitsVoice)를 먼저 쓴다. 순서: 미리 만든 소리(tts_fixed) → 새 목소리 → (새 목소리를 못 불러오거나 실패하면) 수퍼토닉.
// USE_VITS를 false로 두면 예전처럼 수퍼토닉만 쓴다.
class Speaker(private val context: Context, private val onSpeaking: (Boolean) -> Unit) {
    private val queue = Executors.newSingleThreadExecutor()
    @Volatile private var gen = 0               // cancel()이 올리면 줄 서 있던 말과 지금 말을 버린다
    @Volatile private var track: AudioTrack? = null
    @Volatile var gain = 1f                     // 11/12: 말소리 크기(0..1). 재생할 때마다 읽는다
    @Volatile var text = ""; private set          // 지금 말하고 있는 문장(없으면 빈칸)

    /** 지금 말과 줄 서 있는 말을 모두 멈춘다 */
    // 11/26 "말하려던 찰나 알람 시각이면 몇 초 안 울림": 취소하면 소리를 만들던 중이어도 바로 "말하는 중"을 내린다(전에는 만들기가 끝날 때까지 2초쯤 말하는 중으로 남았다)
    fun cancel() { gen++; try { track?.stop() } catch (_: Exception) {}; AudioOut.stop(clip); onSpeaking(false) }
    @Volatile private var clip: AudioOut.Clip? = null   // 11/21: 소리 길 하나(AudioOut)로 내는 중인 소리
    // 11/18: 새 목소리를 쓰면 수퍼토닉은 대신 쓸 때만 필요해서, 처음 쓸 때 불러온다(새 목소리를 못 불러오면 불러오기 줄에서 미리 불러 둔다)
    private val tts: OfflineTts by lazy {
        val dir = File(context.filesDir, "tts_st")
        // 11/23: 앱을 새로 깔 때마다(lastUpdateTime이 바뀌면) 다시 옮긴다. 목소리 파일(voice15.bin)을 바꿔 넣어도 예전 파일을 쓰지 않게
        val stamp = context.packageManager.getPackageInfo(context.packageName, 0).lastUpdateTime.toString()
        val mark = File(dir, ".ready")
        if (!mark.exists() || mark.readText() != stamp) {
            dir.deleteRecursively(); copyAssets("models/tts_st", dir)
            mark.writeText(stamp)
        }
        OfflineTts(null, OfflineTtsConfig(model = OfflineTtsModelConfig(
            supertonic = OfflineTtsSupertonicModelConfig(
                durationPredictor = "$dir/duration_predictor.int8.onnx", textEncoder = "$dir/text_encoder.int8.onnx",
                vectorEstimator = "$dir/vector_estimator.int8.onnx", vocoder = "$dir/vocoder.int8.onnx",
                ttsJson = "$dir/tts.json", unicodeIndexer = "$dir/unicode_indexer.bin", voiceStyle = "$dir/$VOICE_FILE"),
            numThreads = 2,   // 11/23: 4개를 쓰면 말소리 내보내기가 밀려 끊겼다(underrun). 2개로 줄여 CPU를 남긴다
        )))
    }

    /** 소리와 그 소리의 표본 빠르기. 미리 만든 소리(24000), 새 목소리(22050), 수퍼토닉(44100)이 한 대답 안에 섞여도 문장마다 맞는 빠르기로 낸다 */
    private class Clip(val pcm: ShortArray, val rate: Int)

    // ---------- 11/18 새 목소리(VITS) ----------
    // 켤 때 뒤쪽 줄에서 한 번 불러와 계속 쓴다. 못 불러오면 null(수퍼토닉을 쓴다)
    @Volatile private var vitsCache: File? = null
    private val vits: java.util.concurrent.Future<VitsVoice?> = Executors.newSingleThreadExecutor().let { ex ->
        ex.submit<VitsVoice?> {
            val v = if (USE_VITS) try { loadVits() } catch (e: Throwable) { Log.e(TAG, "새 목소리 불러오기 실패, 수퍼토닉을 써요", e); null } else null
            if (v == null) try { tts } catch (e: Throwable) { Log.e(TAG, "수퍼토닉 불러오기 실패", e) }
            v
        }.also { ex.shutdown() }
    }

    /** assets/models/vits/의 두 파일을 앱 저장 공간(files/vits/)으로 옮겨 경로로 연다(115MB를 자바 메모리에 올리지 않으려고).
     *  앱을 새로 깔 때마다(lastUpdateTime이 바뀌면) 다시 옮기며, 그때 두 파일의 SHA-1을 재어 둔다.
     *  저장해 두는 소리(tts_cache_vits_<SHA-1 앞 8자>_<설정 4자>)도 이 값으로 나눠서, 모델 파일만 바꿔 넣어도 예전 소리가 다시 나오지 않는다 */
    private fun loadVits(): VitsVoice {
        val t0 = System.currentTimeMillis()
        val dir = File(context.filesDir, "vits")
        val stamp = context.packageManager.getPackageInfo(context.packageName, 0).lastUpdateTime.toString()
        val mark = File(dir, ".ready")
        val names = listOf(VitsVoice.FRONT, VitsVoice.BACK)
        val lines = if (mark.exists()) mark.readLines() else emptyList()
        val sha = if (lines.size == 2 && lines[0] == stamp && names.all { File(dir, it).exists() }) lines[1] else {
            dir.mkdirs(); mark.delete()
            val md = java.security.MessageDigest.getInstance("SHA-1")
            for (n in names) {
                val tmp = File(dir, "$n.tmp")
                context.assets.open("${VitsVoice.ASSET_DIR}/$n").use { i -> tmp.outputStream().use { o ->
                    val buf = ByteArray(1 shl 16); while (true) { val k = i.read(buf); if (k < 0) break; md.update(buf, 0, k); o.write(buf, 0, k) }
                } }
                if (!tmp.renameTo(File(dir, n))) error("$n 옮기기 실패")
            }
            md.digest().joinToString("") { "%02x".format(it) }.also { mark.writeText("$stamp\n$it") }
        }
        // 잡음 크기·씨앗·쉼표 길이를 바꿔도 예전 저장본을 쓰지 않게 이름에 함께 넣는다
        val cfg = key("${VitsVoice.NOISE_SCALE}/${VitsVoice.NOISE_SCALE_W}/${VitsVoice.SEED}/${VitsVoice.COMMA_FRAMES}/${VitsVoice.LENGTH_SCALE}/nocomma")   // 11/25: 쉼표를 빼고 읽게 바꿔 예전 저장본을 쓰지 않게.take(4)
        val cache = File(context.filesDir, "tts_cache_vits_" + sha.take(8) + "_" + cfg)
        context.filesDir.listFiles { f -> f.name.startsWith("tts_cache_vits_") && f != cache }?.forEach { it.deleteRecursively() }   // 예전 모델로 만든 소리
        cache.mkdirs(); vitsCache = cache
        val v = VitsVoice(File(dir, VitsVoice.FRONT), File(dir, VitsVoice.BACK), VitsVoice.THREADS)
        Log.i(TAG, "새 목소리 불러옴 ${System.currentTimeMillis() - t0}ms (모델 ${sha.take(8)})")
        return v
    }

    /** 새 목소리로 만든 문장. 저장본이 있으면 그것, 없으면 만들어 저장한다(씨앗이 같아 같은 문장은 늘 같은 소리) */
    private fun vitsSynth(v: VitsVoice, t: String): Clip {
        val dir = vitsCache!!
        cached(dir, t)?.let { return it }
        return synchronized(ttsLock) {
            cached(dir, t) ?: run {
                val t0 = System.currentTimeMillis()
                // 11/25 "머리, 다리처럼… 머리 다음에 텀이 너무 길다": 화면 글은 쉼표를 두고, 소리로 바꿀 때만 쉼표를 빼 쉬지 않고 읽는다
                val out = VitsVoice.toPcm16(v.synth(t.replace(",", "")))
                save(dir, t, out, VitsVoice.SR)
                Log.i(TAG, "새 목소리: %.2f초 걸림, 소리 %.2f초: %s".format((System.currentTimeMillis() - t0) / 1000f, out.size.toFloat() / VitsVoice.SR, t))
                Clip(out, VitsVoice.SR)
            }
        }
    }

    private fun copyAssets(path: String, to: File) {
        val list = context.assets.list(path) ?: emptyArray()
        if (list.isEmpty()) {
            to.parentFile?.mkdirs()
            context.assets.open(path).use { i -> to.outputStream().use { o -> i.copyTo(o) } }
            return
        }
        to.mkdirs()
        for (name in list) copyAssets("$path/$name", File(to, name))
    }

    // ---------- 11/11: 정해진 문장은 미리 만들어 저장, 두 문장 이상은 첫 문장부터 바로 말하기 ----------
    // 같은 문장은 seed를 고정해 늘 같은 소리라, 한 번 만든 소리를 파일로 남겨 다시 쓴다(소리가 바뀌지 않는다)
    // 11/23: 15번 목소리(voice15.bin)·단계·속도가 바뀌면 예전 저장본을 쓰지 않게 이름에 넣는다
    private val cacheDir = File(context.filesDir, "tts_cache_v15_s${STEPS}_sp${(SPEED_LONG * 100).toInt()}_${(SPEED_SHORT * 100).toInt()}")   // p2: 쉼표 여러 개는 짧게(11/11). p3: 쉼을 쉼표 글자 위치에(11/17). p4: 쉼 0.2초(11/17). p5: "네,"는 따로 읽기, p6: 그 간격 0.08초, p7: "네. ..." 한 번에 읽기(11/17).also { it.mkdirs() }
    private val genQueue = Executors.newSingleThreadExecutor()   // 말할 소리 만들기(말하는 순서대로). 11/23: 대답은 늦으면 안 되어 낮은 우선순위를 되돌림(미리 만들기만 낮춤)
    private val ttsLock = Any()

    private fun key(t: String) = java.security.MessageDigest.getInstance("SHA-1").digest(t.toByteArray()).joinToString("") { "%02x".format(it) }

    private fun cached(dir: File, t: String): Clip? {
        val f = File(dir, key(t) + ".pcm"); if (!f.exists()) return null
        val b = java.nio.ByteBuffer.wrap(f.readBytes()).order(java.nio.ByteOrder.LITTLE_ENDIAN)
        val sr = b.getInt(); return Clip(ShortArray((b.remaining()) / 2) { b.getShort() }, sr)
    }

    /** 앞 4바이트 표본 빠르기 + 16비트 소리. 임시 파일에 쓴 뒤 이름을 바꿔, 덜 쓴 파일을 읽는 일이 없게 한다 */
    private fun save(dir: File, t: String, out: ShortArray, sr: Int) {
        try {
            val b = java.nio.ByteBuffer.allocate(4 + out.size * 2).order(java.nio.ByteOrder.LITTLE_ENDIAN)
            b.putInt(sr); out.forEach { b.putShort(it) }
            dir.mkdirs()
            val tmp = File(dir, key(t) + ".tmp"); tmp.writeBytes(b.array()); tmp.renameTo(File(dir, key(t) + ".pcm"))
        } catch (e: Exception) { Log.w(TAG, "저장 실패", e) }
    }

    // 11/17: 맥에서 미리 만든 목소리(07번 Serena)를 쓰는 문장. assets/tts_fixed/<문장 SHA-1>.wav(16비트 모노)가 있으면 수퍼토닉 대신 그 소리를 낸다.
    // 처음엔 "네, 사과 침대예요" 하나로 보드 스피커 소리를 들어 보고, 정해지면 같은 자리에 다른 문장을 늘린다
    private val fixedNames: Set<String> by lazy { try { context.assets.list("tts_fixed")?.toSet() ?: emptySet() } catch (e: Exception) { emptySet() } }

    private fun fixed(t: String): Clip? {
        // 11/23: 대답을 문장으로 나누면 "네, 사과 침대예요."처럼 끝에 문장부호가 붙어 정해 둔 녹음을 못 찾았다 → 문장부호를 뗀 것도 찾는다
        val name = listOf(t, t.trimEnd('.', '?', '!', ' ')).map { key(it) + ".wav" }.firstOrNull { it in fixedNames } ?: return null
        return try {
            val b = java.nio.ByteBuffer.wrap(context.assets.open("tts_fixed/$name").readBytes()).order(java.nio.ByteOrder.LITTLE_ENDIAN)
            var p = 12; var sr = 0; var bits = 0
            while (p + 8 <= b.limit()) {
                val id = String(ByteArray(4) { b.get(p + it) }); val len = b.getInt(p + 4)
                if (id == "fmt ") { sr = b.getInt(p + 12); bits = b.getShort(p + 22).toInt() }
                if (id == "data" && bits == 16 && sr > 0) return Clip(ShortArray(len / 2) { b.getShort(p + 8 + it * 2) }, sr)
                p += 8 + len + (len and 1)
            }
            null
        } catch (e: Exception) { Log.w(TAG, "미리 만든 소리 읽기 실패: $t", e); null }
    }

    /** 문장 하나의 소리. 미리 만든 목소리 → 새 목소리(저장본 → 새로 만들어 저장) → 수퍼토닉(저장본 → 새로 만들어 저장) 순서 */
    private fun synth(t: String): Clip {
        fixed(t)?.let { Log.i(TAG, "미리 만든 목소리: $t"); return it }
        val v = try { vits.get() } catch (e: Exception) { null }
        if (v != null) try { return vitsSynth(v, t) } catch (e: Throwable) { Log.e(TAG, "새 목소리 만들기 실패, 수퍼토닉으로 말해요: $t", e) }
        cached(cacheDir, t)?.let { return it }
        val t0 = System.currentTimeMillis()
        val pcm = synchronized(ttsLock) {
            cached(cacheDir, t) ?: run {
                // 11/23: 15번 목소리(F1 70%+F3 30% 목소리 색, F2 말투를 섞은 voice15.bin, sid 0). 짧은 말(한글 8글자 이하)은 0.7, 나머지는 0.8로 천천히.
                // 단계 STEPS. seed를 고정해 같은 문장은 늘 같은 소리. 짧은 정해진 말은 맥에서 골라 둔 소리(tts_fixed)가 먼저 나온다
                fun gen(s: String, sp: Float = speedOf(s)) = tts.generateWithConfig(s, GenerationConfig(sid = VOICE, speed = sp, numSteps = STEPS, extra = mapOf("lang" to "ko", "seed" to "7")))
                // 11/17: "네, 사과 침대예요"는 쉼표를 마침표로 바꿔 "네. 사과 침대예요"로 한 번에 읽는다(맥에서 들어 본 2번). 목소리 모델이 "네" 뒤를 스스로 쉰다.
                // "네."와 뒷말을 따로 읽는 4번은 억양은 좋았지만 뒷말을 혼자 읽으면 첫 단어가 빠지거나 끝이 뭉개졌다(과일 12개 중 5개: 포도 빠짐, "딸기침투" 등).
                // 한 번에 읽으면 12개 중 11개가 온전했다(나머지 "참외"는 받아쓰기가 "참의"로 적음)
                val say = YES_HEAD.find(t)?.let { "네. " + it.groupValues[1].trim() } ?: t
                var audio = gen(say)
                // 11/23 "꺼 둔 알람… 이 문장만 슬로우 모션": 수퍼토닉은 같은 속도 값에서도 문장마다 빠르기가 다르다(긴 문장 1초에 4.0~7.5글자).
                // 긴 말은 만든 뒤 1초에 말한 한글 글자 수를 재서 RATE_LO보다 느리면 RATE_TARGET이 되게 속도를 올려 한 번 더 만든다
                // 쉼표로 늘어놓는 문장(일부러 쉼)이나 한글이 아닌 글자(TV, 숫자)가 섞인 문장은 글자 수로 빠르기를 잴 수 없어 뺀다(11/23 "독서, TV, 휴식, 잠…"이 느리다고 잘못 재짐)
                if (speedOf(say) == SPEED_LONG && say.none { it == ',' || it.isLetterOrDigit() && it !in '가'..'힣' }) {
                    val r = rateOf(audio.samples, audio.sampleRate, say)
                    if (r > 0f && (r < RATE_LO || r > RATE_HI)) {
                        val sp = (SPEED_LONG * RATE_TARGET / r).coerceIn(0.6f, 1.3f)
                        Log.i(TAG, "빠르기 맞춤: 1초에 %.1f글자 → 속도 %.2f로 다시".format(r, sp))
                        audio = gen(say, sp)
                    }
                }
                val wave = commaPause(audio.samples, audio.sampleRate, say)
                val out = ShortArray(wave.size) { (wave[it].coerceIn(-1f, 1f) * 32767).toInt().toShort() }
                save(cacheDir, t, out, audio.sampleRate)
                Log.i(TAG, "말 만들기 ${System.currentTimeMillis() - t0}ms, 소리 ${out.size * 1000L / audio.sampleRate}ms: $t")
                Clip(out, audio.sampleRate)
            }
        }
        return pcm
    }

    /** 11/26 "15 20 올라갔는데 맞췄어요까지 텀이 길다": 다 움직인 뒤 말할 문장(숫자가 들어가 매번 다름)을 움직이기 시작할 때 미리 만들어 둔다.
     *  만든 소리는 저장본에 들어가므로 다 움직인 뒤 say()가 바로 꺼내 쓴다(전에는 멈춘 뒤에야 만들기 시작해 2초쯤 조용했다) */
    private val prefetchQ = Executors.newSingleThreadExecutor()
    fun prefetch(text: String) {
        val parts = text.trim().split(Regex("(?<=[.?!])\\s+")).filter { it.isNotBlank() }
        prefetchQ.execute { for (p in parts) try { synth(p) } catch (e: Exception) { Log.w(TAG, "미리 만들기 실패: $p", e) } }
    }

    /** 11/26: 이 문장 소리가 이미 있는지(미리 만든 소리나 저장본). 있으면 나누지 않고 통째로 낸다 */
    private fun ready(t: String): Boolean = fixed(t) != null || (vitsCache?.let { cached(it, t) } != null) || cached(cacheDir, t) != null

    /** 11/21 에코 제거 시험(AecTest): 문장 하나의 소리와 표본 빠르기(말하는 것과 같은 소리) */
    fun clip(t: String): Pair<ShortArray, Int> = synth(t).let { Pair(it.pcm, it.rate) }

    /** 보드가 한가할 때 정해진 문장을 미리 만들어 둔다(assets/tts_warm.txt). idle()이 false면 기다린다 */
    fun warmUp(idle: () -> Boolean) {
        val list = try { context.assets.open("tts_warm.txt").bufferedReader().readLines().map { it.trim() }.filter { it.isNotEmpty() } } catch (e: Exception) { emptyList() }
        Thread({
            android.os.Process.setThreadPriority(android.os.Process.THREAD_PRIORITY_BACKGROUND)   // 11/23: 미리 만들기가 소리 내보내기를 밀어내지 않게
            var made = 0
            val dir = (try { vits.get() } catch (e: Exception) { null })?.let { vitsCache } ?: cacheDir   // 새 목소리를 쓰면 그 저장 폴더
            for (t in list) {
                if (File(dir, key(t) + ".pcm").exists()) continue
                while (!idle()) Thread.sleep(500)
                try { synth(t); made++ } catch (e: Exception) { Log.w(TAG, "미리 만들기 실패: $t", e) }
            }
            Log.i(TAG, "정해진 문장 미리 만들기 끝(${list.size}개 중 새로 $made 개)")
        }, "tts-warm").apply { priority = Thread.MIN_PRIORITY; isDaemon = true }.start()
    }

    /** 말할 문장을 차례로 낸다. 문장이 여럿이면 첫 문장을 내는 동안 다음 문장을 만든다. 다 말하면 done을 부른다 */
    fun say(text: String, notBefore: Long = 0L, onFirstReady: (Long) -> Unit = {}, done: () -> Unit = {}) {
        if (text.isBlank()) { done(); return }
        val my = gen
        val sentences = text.trim().split(Regex("(?<=[.?!])\\s+")).filter { it.isNotBlank() }
        // 11/26 "응답이 왜 이렇게 느려": 숫자가 들어가 미리 만든 소리가 없는 긴 한 문장("오늘 오전 네 시 이십팔 분, 기본 알람으로 맞췄어요")은
        // 첫 쉼표에서 나눠 앞부분부터 말하기 시작하고, 그동안 뒷부분을 만든다(전에는 다 만든 뒤 말해 4초쯤 조용했다)
        val split = sentences.size == 1 && sentences[0].count { it in '가'..'힣' } > 14 && sentences[0].contains(", ") && !ready(sentences[0])
        val parts = if (split) sentences[0].split(", ", limit = 2).let { listOf(it[0] + ",", it[1]) } else sentences
        queue.execute {
            if (my != gen) return@execute   // 11/26: 취소된 말에는 "말 끝난 뒤 할 일"을 하지 않는다
            try {
                this.text = text
                EchoRef.sayStart(text)   // 11/21 에코 제거 중 자기 목소리 거르기용
                onSpeaking(true)
                val jobs = parts.map { p -> genQueue.submit<Clip> { if (my != gen) Clip(ShortArray(0), 1) else synth(p) } }
                // 11/23 "알람이 멈춰 있어요. 스마트폰… 텀 ㅈㄴ 기네": 뒷문장 만들기가 앞문장 말하기보다 늦어 문장 사이가 길게 비었다. 다 만든 뒤 이어서 말한다
                if (jobs.size > 1 && !split) jobs.forEach { it.get() }
                // 11/14 보드 시험: 한 장치에 이어 보내는 방식(Stream)에서 말 중간에 소리 데이터가 끊겨(underrun) 묵음이 생겼다.
                // 문장마다 한 번에 넣는 원래 방식으로 되돌리고, 끝 잘림은 play()가 실제 재생 위치로 끝을 확인해 막는다
                for ((i, job) in jobs.withIndex()) {
                    val clip = job.get()
                    if (my != gen || clip.pcm.isEmpty()) break
                    if (i == 0) {   // 첫 소리는 정해 준 때(notBefore)보다 먼저 내지 않는다
                        onFirstReady(System.currentTimeMillis())
                        while (System.currentTimeMillis() < notBefore && my == gen) Thread.sleep(20)
                        if (my != gen) break
                    }
                    // 11/11: 문장 사이가 문장 안처럼 이어지게, 문장 앞뒤의 빈 소리를 잘라 내고 0.15초만 쉰다
                    play(trimEdges(clip.pcm, clip.rate, head = true, tail = i < jobs.size - 1), clip.rate, my)   // 11/23: 수퍼토닉 소리는 앞에 무음이 0.5초쯤 있어 첫 문장도 앞을 자른다(앞 0.15초 작은 소리는 play가 붙임)
                    if (i < jobs.size - 1 && my == gen) Thread.sleep(if (split) 60 else 150)
                }
            } catch (e: Exception) {
                Log.e(TAG, "말하기 실패", e)
            } finally {
                // 스피커 잔향이 마이크로 들어가지 않게 조금 더 막는다. 11/21: 에코 제거가 켜져 있으면 잔향도 빼므로 막지 않는다(말 끝에 바로 한 대답을 버리지 않게)
                if (my == gen && !EchoRef.enabled) Thread.sleep(250)
                EchoRef.sayEnd()
                this.text = ""
                onSpeaking(false)
                // 11/26: 취소된 말에는 "말 끝난 뒤 할 일"(듣는 창 열기 등)을 하지 않는다. 알람이 그 창 때문에 6초 더 멈춰 있었다
                if (my == gen) done()
            }
        }
    }

    /** 앞(head)·뒤(tail)의 조용한 부분을 잘라 낸다. 말소리 가장자리는 0.02초 남긴다 */
    private fun trimEdges(pcm: ShortArray, sampleRate: Int, head: Boolean, tail: Boolean): ShortArray {
        if (pcm.isEmpty() || (!head && !tail)) return pcm
        val th = (pcm.maxOf { kotlin.math.abs(it.toInt()) } * 0.03).toInt()
        val keep = sampleRate / 50
        val a = if (head) maxOf(0, pcm.indexOfFirst { kotlin.math.abs(it.toInt()) > th } - keep) else 0
        val b = if (tail) minOf(pcm.size, pcm.indexOfLast { kotlin.math.abs(it.toInt()) > th } + keep) else pcm.size
        return if (a < b) pcm.copyOfRange(a, b) else pcm
    }

    /** 11/17 "네 (묵음) 과 침대예요": 보드가 만든 소리에는 "사"가 들어 있었다(맥에서 받아쓰기로 확인). USB 소리 장치가 완전한 무음(0)이 이어지면
     *  출력을 꺼 두었다가 다음 소리 앞부분을 삼키는 것으로 보고, 0에 가까운 칸을 귀에 안 들리는 아주 작은 잡음(최대 6/32768, 약 -75dB)으로 채운다 */
    private fun dither(pcm: ShortArray): ShortArray {
        val r = java.util.Random(7)
        for (i in pcm.indices) if (kotlin.math.abs(pcm[i].toInt()) <= 4) pcm[i] = (if (r.nextBoolean()) 3 + r.nextInt(4) else -3 - r.nextInt(4)).toShort()
        return pcm
    }

    private fun play(pcm0: ShortArray, sampleRate: Int, my: Int) {
        // 11/14 보드 시험: 소리 길이만큼만 기다리고 끄면 USB 스피커 지연으로 끝("주세요")이 잘렸다. 꼬리 0.2초를 붙이고 재생 위치가 끝에 닿을 때까지 기다린다
        // 11/19 보드 시험: 알람 소리가 꺼지자마자 "좋은 아침이에요"를 틀었더니 "좋"이 잘렸다. USB 스피커가 소리 길을 다시 여는 동안 앞부분을 삼키는 것으로 보고,
        // 말 앞에 귀에 안 들리는 아주 작은 소리 0.15초를 붙여 그 부분이 대신 삼켜지게 한다
        // 11/23 "띠링은 큰데 목소리는 너무 작다": 띠링(Chime)처럼 가장 큰 소리가 최대의 90%가 되게 키운 뒤 말소리 크기 단계(gain)를 곱한다
        // 11/23 "목소리 왜 이렇게 작아": 가장 큰 소리만 맞추면 평균 크기는 띠링보다 작았다. 말소리 부분의 평균 크기(RMS)를 띠링과 같게(소리 크기 단계 8에서) 맞추고,
        // 0.8을 넘는 튀는 소리만 부드럽게 눌러 깨지지 않게 한다
        // 11/26 "시연해야 돼, 좀 크게": 가장 큰 단계(10)에서는 평균 크기를 1.8배로 더 키운다. 튀는 소리는 아래 부드러운 누름이 받아 깨지지 않는다
        val loud = loudness(pcm0, if (gain >= 0.999f) 1.8f else 1f)
        val pcm = dither(ShortArray(sampleRate * 15 / 100) + loud + ShortArray(sampleRate / 5))
        // 11/15 보드 시험: USB 스피커를 다시 꽂으면 기기 음량이 15 중 3으로 돌아가 말이 안 들렸다. 말할 때마다 기기 음량을 최대로 맞춘다(말소리 크기는 gain으로만 조절)
        try {
            val am = context.getSystemService(android.media.AudioManager::class.java)
            val max = am.getStreamMaxVolume(android.media.AudioManager.STREAM_MUSIC)
            if (am.getStreamVolume(android.media.AudioManager.STREAM_MUSIC) < max) am.setStreamVolume(android.media.AudioManager.STREAM_MUSIC, max, 0)
        } catch (e: Exception) { Log.w(TAG, "음량 맞추기 실패: ${e.message}") }
        // 11/21 에코 제거: 소리 길이 열려 있으면 거기로 섞어 낸다(에코 제거 기준 소리가 같이 만들어진다)
        if (AudioOut.ok) {
            val c = AudioOut.play(pcm, sampleRate, gain.coerceIn(0f, 1f)); clip = c
            try { AudioOut.waitDone(c) { my != gen } } finally { clip = null }
            return
        }
        val t = AudioTrack.Builder()
            .setAudioAttributes(AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_ASSISTANT).setContentType(AudioAttributes.CONTENT_TYPE_SPEECH).build())
            .setAudioFormat(AudioFormat.Builder().setSampleRate(sampleRate).setEncoding(AudioFormat.ENCODING_PCM_16BIT).setChannelMask(AudioFormat.CHANNEL_OUT_MONO).build())
            .setTransferMode(AudioTrack.MODE_STATIC).setBufferSizeInBytes(pcm.size * 2).build()
        track = t
        try {
            t.write(pcm, 0, pcm.size); t.setVolume(gain.coerceIn(0f, 1f)); t.play()
            val limit = System.currentTimeMillis() + pcm.size * 1000L / sampleRate + 3000
            while (my == gen && System.currentTimeMillis() < limit && t.playbackHeadPosition < pcm.size) Thread.sleep(20)
        } finally {
            track = null
            try { t.stop() } catch (_: Exception) {}
            t.release()
        }
    }

    companion object {
        const val TAG = "JaljayoSpeak"
        // 11/23: 우리가 학습한 목소리(VITS)는 발음·기계음 문제로 쓰지 않고, 수퍼토닉 15번 목소리를 쓴다
        private const val VOICE = 0
        private const val VOICE_FILE = "voice15.bin"
        const val STEPS = 16
        const val SPEED_LONG = 0.9f   // 11/23: 0.8은 느림, 0.9가 맞음
        // 11/23: 긴 말의 빠르기 기준(1초에 말하는 한글 글자 수). "딱 맞다"고 한 "꺼 둔 알람을…"(0.9)이 5.5, 같은 속도의 다른 문장들이 6.0~6.7
        const val RATE_TARGET = 5.8f
        const val RATE_LO = 5.2f
        // 11/23 보드 시험: 0.9로 만든 문장 대부분이 1초에 6.4~7.5글자라, 빠른 쪽을 늦추면 다시 느려진다("너무 느린데"). 느리게 나온 문장만 올린다
        const val RATE_HI = Float.MAX_VALUE
        /** 말소리 구간(가장 큰 소리의 2% 넘는 첫 칸~끝 칸) 동안 1초에 말한 한글 글자 수. 잴 수 없으면 0 */
        fun rateOf(w: FloatArray, sr: Int, text: String): Float {
            val n = text.count { it in '가'..'힣' }; val hop = sr / 100
            if (n == 0 || w.size < hop * 3) return 0f
            val e = FloatArray(w.size / hop) { i -> var x = 0f; for (j in i * hop until (i + 1) * hop) x += w[j] * w[j]; kotlin.math.sqrt(x / hop) }
            val th = 0.02f * (e.maxOrNull() ?: 0f)
            val a = e.indexOfFirst { it > th }; val b = e.indexOfLast { it > th }
            return if (a < 0 || b <= a) 0f else n / ((b - a) * 0.01f)
        }
        const val SPEED_SHORT = 0.7f
        /** 한글 8글자 이하는 짧은 말(11/23: 짧은 말은 더 천천히) */
        fun speedOf(s: String): Float = if (s.count { it in '가'..'힣' } <= 8) SPEED_SHORT else SPEED_LONG
        /** 11/18: true면 새 목소리(VitsVoice)를 먼저 쓴다. false면 수퍼토닉만. 11/23 false */
        const val USE_VITS = true   // 11/23: 수퍼토닉 목소리 싫음 → 우리 목소리(46,260 판)로 되돌림
        private const val PAUSE_S = 0.2f        // 쉼표가 하나인 문장. 11/17: 0.4초면 "네 (묵음) ㅅ과"처럼 쉼 뒤 첫소리가 잘려 0.2초로 줄임(USB 스피커가 긴 무음 뒤 앞소리를 삼키는 것으로 봄)
        private val YES_HEAD = Regex("^네\\s*,\\s*(.+)$")

        private const val SPEECH_RMS = 0.26f / 0.78f   // 띠링(가장 큰 소리 0.9로 맞춘 wake.wav)의 평균 크기 0.26을 소리 크기 단계 8(0.78)에서 같게
        fun loudness(pcm: ShortArray, extra: Float = 1f): ShortArray {
            var sum = 0.0; var n = 0
            for (v in pcm) if (kotlin.math.abs(v.toInt()) > 330) { sum += (v / 32768.0) * (v / 32768.0); n++ }
            if (n < 100) return pcm
            val k = SPEECH_RMS * extra / kotlin.math.sqrt(sum / n).toFloat()
            return ShortArray(pcm.size) {
                val x = pcm[it] / 32768f * k; val a = kotlin.math.abs(x)
                val y = if (a <= 0.8f) a else 0.8f + 0.2f * kotlin.math.tanh((a - 0.8f) / 0.2f)
                (kotlin.math.sign(x) * y * 32767).toInt().toShort()
            }
        }
        private const val PAUSE_LIST_S = 0.15f  // 11/11: 쉼표가 둘 이상(늘어놓는 문장)이면 쉼표마다 짧게

        /** 쉼표마다 쉼을 PAUSE_S초로 늘린다(쉼표가 둘 이상이면 PAUSE_LIST_S초). 문장을 쉼표에서 쪼개 읽으면 억양이 바뀌어서, 한 번에 읽은 소리에 쉼만 넣는다.
         * 11/17 "사 (묵음) 과 침대예요": 전에는 말 안쪽의 가장 긴 조용한 틈에 넣었다. 수퍼토닉이 "네," 뒤를 쉬지 않고 읽으면
         *  "사과"의 "ㅅ" 앞뒤 틈이 가장 길어 거기 들어갔다. 이제 쉼표가 글자 몇 번째에 있는지로 소리 안의 자리를 어림하고,
         *  그 근처의 조용한 틈을 쓰거나(없으면) 그 근처에서 소리가 가장 작은 칸에 넣는다 */
        fun commaPause(w: FloatArray, sr: Int, text: String): FloatArray {
            val commas = text.indices.filter { text[it] == ',' }
            if (commas.isEmpty() || w.isEmpty()) return w
            val hop = sr / 100; val n = w.size / hop
            if (n < 3) return w
            val e = FloatArray(n) { i -> var s = 0f; for (j in i * hop until (i + 1) * hop) s += w[j] * w[j]; kotlin.math.sqrt(s / hop) }
            val th = 0.03f * (e.maxOrNull() ?: 0f)
            val first = e.indexOfFirst { it > th }; val last = e.indexOfLast { it > th }
            if (first < 0 || last - first < 3) return w
            val runs = mutableListOf<IntArray>(); var i = first
            while (i <= last) {
                if (e[i] <= th) { var j = i; while (j <= last && e[j] <= th) j++; runs += intArrayOf(i, j); i = j } else i++
            }
            val letters = text.count { it.isLetterOrDigit() }.coerceAtLeast(1)
            val span = last - first
            val win = maxOf(span * 0.16f, 12f)   // 어림한 자리에서 앞뒤로 볼 칸 수(10ms 칸)
            val sm = FloatArray(n) { k -> var t = 0f; var c = 0; for (d in -2..2) { val q = k + d; if (q in 0 until n) { t += e[q]; c++ } }; t / c }
            val smMax = sm.maxOrNull() ?: 0f
            val used = HashSet<IntArray>()
            // 자를 곳(샘플)과 이미 있던 틈의 길이(칸). 쉼은 틈의 맨 앞(앞 글자가 끝난 곳)에 넣어, 뒤 글자의 첫 소리("ㅅ" 같은 약한 소리)가 쉼 앞으로 떨어지지 않게 한다
            val cuts = commas.mapNotNull { ci ->
                val pos = first + span * text.substring(0, ci).count { it.isLetterOrDigit() } / letters.toFloat()
                val run = runs.filter { it !in used && kotlin.math.abs((it[0] + it[1]) / 2f - pos) <= win }.minByOrNull { kotlin.math.abs((it[0] + it[1]) / 2f - pos) }
                if (run != null) { used += run; Pair(minOf(run[0] + 2, run[1]) * hop, run[1] - run[0]) }
                else {
                    // 틈이 없으면 아주 가까이(전체의 5%, 최소 60ms)에서 소리가 확 작아지는 곳만 쓴다. 그런 곳도 없으면 쉼을 넣지 않는다(이어 읽는 편이 낫다: "올릴까요, 내릴까요")
                    val w2 = maxOf(span * 0.05f, 6f); val lo = maxOf(first + 1, (pos - w2).toInt()); val hi = minOf(last - 1, (pos + w2).toInt())
                    (lo..hi).filter { k -> sm[k] <= sm[k - 1] && sm[k] <= sm[k + 1] && sm[k] < 0.25f * smMax }.minByOrNull { sm[it] }?.let { Pair(it * hop, 0) }
                }
            }.sortedBy { it.first }
            if (cuts.isEmpty()) return w
            val pauseS = if (commas.size == 1) PAUSE_S else PAUSE_LIST_S
            val out = ArrayList<Float>(w.size + commas.size * sr / 2); var from = 0
            for ((at, gapFrames) in cuts) {
                val need = (sr * pauseS).toInt() - gapFrames * hop
                for (x in from until at) out += w[x]
                repeat(maxOf(need, 0)) { out += 0f }
                from = at
            }
            for (x in from until w.size) out += w[x]
            return out.toFloatArray()
        }
    }
}
