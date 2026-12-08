package com.jaljayo.board.model

import android.util.Log
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.net.HttpURLConnection
import java.net.URL

// 문장을 넣으면 모델 출력 <maum_N>(...)<maum_end>를 돌려주는 자리.
// 지금은 llama.cpp(CPU)로 돌리고, 마음AI 양자화 모델이 오면 이 자리만 Genie(NPU)로 바꾼다.
interface CommandModel {
    fun start()
    /** asked: 지금 대답을 기다리는 질문(두뇌가 실제로 말한 문장), 없으면 null.
     *  reply: 보드가 직전에 한 대답(모델 입력의 [앞 대답], Prompt.PREV_REPLY_IN_PROMPT가 켜졌을 때만 들어감), 없으면 null */
    fun infer(text: String, asked: String? = null, status: String? = null, reply: String? = null): String
    fun stop()
}

class LlamaServerModel(
    private val binary: File,       // 앱 lib 폴더에 풀린 libllama_server.so
    private val modelPath: String,  // /data/local/tmp/jaljayo_llm/*.gguf
    private val port: Int = 8090,
    private val threads: Int = 4,
) : CommandModel {
    private var proc: Process? = null

    override fun start() {
        if (healthy()) return
        val cmd = listOf(binary.absolutePath, "-m", modelPath, "--host", "127.0.0.1", "--port", "$port",
            "-c", "512", "-t", "$threads", "-sp", "--no-webui")
        Log.i(TAG, "모델 서버 시작: $cmd")
        proc = ProcessBuilder(cmd).redirectErrorStream(true).start()
        Thread { proc?.inputStream?.bufferedReader()?.forEachLine { Log.d(TAG, it) } }.apply { isDaemon = true }.start()
        val until = System.currentTimeMillis() + 120_000
        while (System.currentTimeMillis() < until) {
            if (healthy()) { Log.i(TAG, "모델 서버 준비됨"); return }
            Thread.sleep(500)
        }
        error("모델 서버가 2분 안에 준비되지 않았어요")
    }

    private fun healthy(): Boolean = try {
        val c = URL("http://127.0.0.1:$port/health").openConnection() as HttpURLConnection
        c.connectTimeout = 500; c.readTimeout = 500
        c.responseCode == 200
    } catch (e: Exception) { false }

    override fun infer(text: String, asked: String?, status: String?, reply: String?): String {
        val body = JSONObject()
            .put("prompt", Prompt.build(text, asked, status, reply = reply))
            .put("n_predict", 96).put("temperature", 0).put("top_k", 1)
            .put("stop", JSONArray().put("<maum_end>"))
            // 11/11 보드 측정: 앞부분 설명 문장을 다시 읽지 않게 하면 답은 그대로(12/12)이고 한 번에 약 0.4초 빨라진다
            .put("cache_prompt", true)
        val c = URL("http://127.0.0.1:$port/completion").openConnection() as HttpURLConnection
        c.requestMethod = "POST"; c.doOutput = true; c.connectTimeout = 2000; c.readTimeout = 30_000
        c.setRequestProperty("Content-Type", "application/json")
        c.outputStream.use { it.write(body.toString().toByteArray()) }
        val res = JSONObject(c.inputStream.bufferedReader().readText())
        val content = res.getString("content").trim()
        val stoppedByWord = res.optString("stop_type") == "word" || res.optString("stopping_word").isNotEmpty()
        return if (stoppedByWord && !content.endsWith("<maum_end>")) "$content<maum_end>" else content
    }

    override fun stop() { proc?.destroy(); proc = null }

    companion object { const val TAG = "JaljayoModel" }
}

/** 11/26 "NPU로 실제로 돌 수 있게": 마음AI 양자화 묶음(dir)을 NPU로 돌린다.
 *  앱 lib 폴더의 libgenie_server.so(tools/genie_server, libGenie.so를 dlopen)가 모델을 한 번만 불러 두고,
 *  표준 입력 한 줄(모델 입력)마다 대답 글 뒤에 "<<END>>" 줄을 돌려준다. 시작이 끝나면 "<<READY>>" */
class GenieNpuModel(
    private val binary: File,       // 앱 lib 폴더에 풀린 libgenie_server.so
    private val dir: String,        // /data/local/tmp/npu24(마음AI 묶음 폴더)
) : CommandModel {
    private var proc: Process? = null
    private var out: java.io.BufferedWriter? = null
    private var inp: java.io.BufferedReader? = null

    override fun start() {
        // 11/26 보드 측정: poll을 끈 설정은 속도가 같고(알람 명령 4.3~4.6초) CPU를 294%가 아니라 90%만 쓴다. 있으면 그 설정으로
        val cfg = if (File(dir, "genie_config_nopoll.json").exists()) "genie_config_nopoll.json" else "genie_config_npu.json"
        val pb = ProcessBuilder(listOf(binary.absolutePath, cfg)).directory(File(dir))
        pb.environment()["LD_LIBRARY_PATH"] = "$dir:/vendor/lib64"
        pb.environment()["ADSP_LIBRARY_PATH"] = "$dir;/vendor/lib/rfsa/adsp;/system/lib/rfsa/adsp;/dsp"
        Log.i(TAG, "NPU 모델 시작: $dir")
        val p = pb.start(); proc = p
        Thread { p.errorStream.bufferedReader().forEachLine { Log.d(TAG, "NPU: $it") } }.apply { isDaemon = true }.start()
        out = p.outputStream.bufferedWriter(); inp = p.inputStream.bufferedReader()
        val t0 = System.currentTimeMillis()
        while (true) {
            val line = inp!!.readLine() ?: error("NPU 모델이 시작하다 멈췄어요(종료 코드 ${try { p.exitValue() } catch (e: Exception) { "?" }})")
            if (line.trim() == "<<READY>>") { Log.i(TAG, "모델 서버 준비됨(NPU, ${System.currentTimeMillis() - t0}ms)"); return }
            if (System.currentTimeMillis() - t0 > 120_000) error("NPU 모델이 2분 안에 준비되지 않았어요")
        }
    }

    @Synchronized override fun infer(text: String, asked: String?, status: String?, reply: String?): String {
        val prompt = Prompt.build(text, asked, status, reply = reply).replace('\n', ' ').replace('\r', ' ')
        val t0 = System.currentTimeMillis()
        out!!.write(prompt); out!!.write("\n"); out!!.flush()
        val sb = StringBuilder()
        while (true) {
            val line = inp!!.readLine() ?: error("NPU 모델이 멈췄어요")
            if (line.trim() == "<<END>>") break
            sb.append(line)
        }
        val content = sb.toString().trim().substringBefore("<maum_end>").trim()
        Log.i(TAG, "NPU 대답 ${System.currentTimeMillis() - t0}ms")
        return if (content.isEmpty()) content else "$content<maum_end>"
    }

    override fun stop() { try { out?.close() } catch (_: Exception) {}; proc?.destroy(); proc = null }

    companion object { const val TAG = "JaljayoModel" }
}
