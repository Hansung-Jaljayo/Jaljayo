package com.jaljayo.board

import com.jaljayo.board.audio.VitsVoice
import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.File
import java.nio.ByteBuffer
import java.nio.ByteOrder
import kotlin.math.ceil
import kotlin.math.exp
import kotlin.math.sqrt

// 11/18 새 목소리(VITS). 기준 값은 맥의 ~/aihub/tts_train_1118/board_int/make_fixtures.py가 파이썬 기준 구현으로 만든 것이다.
class VitsVoiceTest {
    private fun res(name: String) = javaClass.classLoader!!.getResource("vits/$name")!!

    private fun f32(name: String): FloatArray {
        val b = ByteBuffer.wrap(res(name).readBytes()).order(ByteOrder.LITTLE_ENDIAN)
        return FloatArray(b.remaining() / 4) { b.getFloat() }
    }

    /** 글자 → 토큰이 파이썬(vits/text)과 568문장 모두 같은지. tts_warm.txt 전부, 학습 문장, 빈칸·문장부호·숫자·영어 같은 가장자리 문장 */
    @Test fun tokensMatchPython() {
        val rows = res("vits_tokens.jsonl").readText().lines().filter { it.isNotBlank() }.map { JSONObject(it) }
        assertTrue(rows.size >= 500)
        for (r in rows) {
            val want = r.getJSONArray("ids").let { a -> LongArray(a.length()) { a.getLong(it) } }
            assertArrayEquals("문장: ${r.getString("text")}", want, VitsVoice.tokens(r.getString("text")))
        }
    }

    @Test fun tokensBasics() {
        // "네, 가" → ㄴ ㅔ , ' ' ㄱ ㅏ, 사이사이 0
        val ids = VitsVoice.tokens("  네 ,가 1A ")
        assertEquals(listOf(0L, 8, 0, 30, 0, 1, 0, 2, 0, 6, 0, 25, 0, 1, 0), ids.toList())
        assertEquals(listOf(0L), VitsVoice.tokens("").toList())
    }

    /** 쉼표 토큰은 13프레임, 양옆 빈칸은 1프레임, 나머지는 ceil(exp(logw))이고 늘린 길이는 그 합계 */
    @Test fun commaDurationsAndExpand() {
        val ids = longArrayOf(0, 8, 0, 2, 0, 9, 0)                  // _ ㄴ _ , _ ㄷ _
        val logw = floatArrayOf(0.1f, 1.0f, 0.7f, 2.5f, 0.3f, 1.6f, -3f)
        val mask = FloatArray(7) { 1f }
        val w = VitsVoice.durations(logw, mask, ids, 1f)
        assertEquals(13, VitsVoice.COMMA_FRAMES)
        assertEquals(13, w[3]); assertEquals(1, w[2]); assertEquals(1, w[4])
        for (i in listOf(0, 1, 5, 6)) assertEquals(ceil(exp(logw[i])).toInt(), w[i])
        assertEquals(listOf(2, 3, 1, 13, 1, 5, 1), w.toList())
        // 쉼표가 없으면 바꾸지 않는다, 가림(mask 0)은 0프레임
        assertEquals(listOf(2, 3, 0), VitsVoice.durations(floatArrayOf(0.1f, 1.0f, 0.7f), floatArrayOf(1f, 1f, 0f), longArrayOf(0, 8, 0), 1f).toList())

        val t = 7
        val src = FloatArray(VitsVoice.CH * t) { c -> (c / t) * 100f + (c % t) }   // 채널 c·토큰 i 값 = c*100 + i
        val out = VitsVoice.expand(src, t, w)
        val f = w.sum()
        assertEquals(26, f); assertEquals(VitsVoice.CH * f, out.size)
        val tokOf = w.withIndex().flatMap { (i, n) -> List(n) { i } }
        for (c in listOf(0, 1, 191)) for (j in 0 until f) assertEquals(c * 100f + tokOf[j], out[c * f + j], 0f)
        assertEquals(VitsVoice.CH, VitsVoice.expand(FloatArray(VitsVoice.CH), 1, intArrayOf(0)).size)   // 합계 0이면 0 한 프레임
    }

    @Test fun pcmClips() {
        assertEquals(listOf<Short>(32767, -32767, 0, 16383), VitsVoice.toPcm16(floatArrayOf(1.7f, -2f, 0f, 0.5f)).toList())
    }

    /** 전체 경로: 파이썬이 쓴 잡음을 그대로 넣고 맥 onnxruntime(1.28, 보드와 같은 판)으로 돌려 파이썬 소리와 비교한다. 모델 파일이 이 맥에 있을 때만 돈다 */
    @Test fun fullPipelineMatchesPython() {
        val dir = File("src/main/assets/${VitsVoice.ASSET_DIR}")
        if (!File(dir, VitsVoice.BACK).exists()) return
        val meta = JSONArray(res("ref_meta.json").readText())
        VitsVoice(File(dir, VitsVoice.FRONT), File(dir, VitsVoice.BACK)).use { v ->
            for (k in 0 until meta.length()) {
                val m = meta.getJSONObject(k); val text = m.getString("text")
                val noises = ArrayDeque(listOf(f32("ref${k}_noise_w.f32"), f32("ref${k}_noise_z.f32")))
                val t0 = System.currentTimeMillis()
                val got = v.synth(text, VitsVoice.Noise { n -> noises.removeFirst().also { assertEquals(n, it.size) } }, lengthScale = 1f)   // 파이썬 기준값은 길이 1배로 만들었다
                val ms = System.currentTimeMillis() - t0
                val want = f32("ref${k}_audio.f32")
                assertEquals(text, want.size, got.size)
                var sab = 0.0; var saa = 0.0; var sbb = 0.0; var maxd = 0f
                for (i in want.indices) { sab += want[i] * got[i]; saa += want[i] * want[i]; sbb += got[i] * got[i]; maxd = maxOf(maxd, kotlin.math.abs(want[i] - got[i])) }
                val corr = sab / sqrt(saa * sbb)
                println("새 목소리 비교 \"$text\": 상관 %.7f, 최대 차 %.2e, %d ms, 소리 %.2f초".format(corr, maxd, ms, got.size.toFloat() / VitsVoice.SR))
                assertTrue("$text 상관 $corr", corr > 0.999)
            }
            // 기본 씨앗 잡음: 같은 문장은 늘 같은 소리
            assertArrayEquals(v.synth("네, 사과 침대예요"), v.synth("네, 사과 침대예요"), 0f)
        }
    }
}
