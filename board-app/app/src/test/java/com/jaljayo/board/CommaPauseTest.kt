package com.jaljayo.board

import com.jaljayo.board.audio.Speaker
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import java.nio.ByteBuffer
import java.nio.ByteOrder

// 11/17 "사 (묵음) 과 침대예요": 쉼표 쉼이 쉼표 글자 자리에 들어가는지, 보드와 같은 수퍼토닉 소리(맥에서 만든 것)로 본다.
// 글자 시각은 맥에서 받아쓰기 시각으로 잰 값: "네, 사과 침대예요"는 "사"가 약 0.54초, "올릴까요, 내릴까요"는 끊을 틈이 없음
class CommaPauseTest {
    private fun wav(name: String): Pair<FloatArray, Int> {
        val b = ByteBuffer.wrap(javaClass.classLoader!!.getResource("tts/$name.wav")!!.readBytes()).order(ByteOrder.LITTLE_ENDIAN)
        var p = 12; var sr = 0
        while (p + 8 <= b.limit()) {
            val id = String(ByteArray(4) { b.get(p + it) }); val len = b.getInt(p + 4)
            if (id == "fmt ") sr = b.getInt(p + 12)
            if (id == "data") return FloatArray(len / 4) { b.getFloat(p + 8 + it * 4) } to sr
            p += 8 + len + (len and 1)
        }
        error("data 없음")
    }

    /** 0.2초 넘게 이어지는 완전한 0(넣은 쉼)의 시작 시각들(ms) */
    private fun pauses(w: FloatArray, sr: Int, minS: Float = 0.2f): List<Int> {
        val out = ArrayList<Int>(); var i = 0
        while (i < w.size) {
            if (w[i] == 0f) { var j = i; while (j < w.size && w[j] == 0f) j++; if (j - i > sr * minS) out += i * 1000 / sr; i = j } else i++
        }
        return out
    }

    @Test fun nameAck() {
        val (w, sr) = wav("ack_sagwa")
        val p = pauses(Speaker.commaPause(w, sr, "네, 사과 침대예요"), sr, 0.1f)
        assertEquals(1, p.size)
        assertTrue("쉼은 \"네\"와 \"사\" 사이(0.45~0.56초)여야 함: ${p[0]}ms", p[0] in 450..560)
    }

    @Test fun noGapNoPause() {
        val (w, sr) = wav("ask_head")
        val out = Speaker.commaPause(w, sr, "머리 올릴까요, 내릴까요?")
        assertEquals("끊을 틈이 없으면 쉼을 넣지 않는다", w.size, out.size)
    }

    @Test fun listTwoCommas() {
        // 늘어놓는 문장은 쉼표마다 0.15초. 원래 틈이 이미 그보다 길면 넣지 않는다(둘째 쉼표 자리는 원래 0.21초 틈)
        val (w, sr) = wav("list3")
        val p = pauses(Speaker.commaPause(w, sr, "알람은 오전 일곱 시, 여덟 시, 아홉 시에 있어요"), sr, 0.03f)
        assertTrue("넣은 쉼이 있어야 함", p.isNotEmpty())
        for (t in p) assertTrue("쉼은 \"시\"와 \"여덟\" 사이(2.0~2.35초)나 \"시\"와 \"아홉\" 사이(2.7~3.05초): ${t}ms", t in 2000..2350 || t in 2700..3050)
    }
}
