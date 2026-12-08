package com.jaljayo.board

import com.jaljayo.board.audio.AecTest
import com.jaljayo.board.audio.EchoRef
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import kotlin.math.PI
import kotlin.math.sin

// 11/21 에코 제거: 자기 목소리 거르기(보드 말과 거의 같은 글만 버림)와 기준 소리 빠르기 바꾸기
class EchoRefTest {
    private fun saying(text: String, block: () -> Unit) { EchoRef.sayStart(text); try { block() } finally { EchoRef.sayEnd() } }

    @Test fun boardDigitsDuringQuestionAreSelfEcho() = saying("구 더하기 오는 얼마예요?") {
        val now = System.currentTimeMillis()
        assertNotNull(EchoRef.selfEcho("구", now))
        assertNotNull(EchoRef.selfEcho("오는 얼마예요", now))
        assertNotNull(EchoRef.selfEcho("라기 오는 없어", now))   // 맥 시험에서 켠 직후 새어 나온 조각
        assertNotNull(EchoRef.selfEcho("요", now))
    }

    @Test fun answerIsNotSelfEcho() = saying("구 더하기 오는 얼마예요?") {
        val now = System.currentTimeMillis()
        assertNull(EchoRef.selfEcho("십사", now))
        assertNull(EchoRef.selfEcho("요 십사", now))
        assertNull(EchoRef.selfEcho("사과 침대", now))
        assertNull(EchoRef.selfEcho("", now))
    }

    @Test fun onlyNearTheBoardSpeech() {
        EchoRef.sayStart("칠 더하기 육은 얼마예요?"); EchoRef.sayEnd()
        val end = System.currentTimeMillis()
        assertNotNull(EchoRef.selfEcho("육", end + 300))
        assertNull(EchoRef.selfEcho("육", end + 2000))   // 보드 말이 끝나고 0.5초 넘어 시작한 말은 그대로 받는다
    }

    // 11/21 보드 시험: 보드가 아직 말하는 중(끝난 때 모름)일 때 끝 시각 + 0.5초가 넘쳐 거르지 못했다
    @Test fun whileStillSpeaking() {
        EchoRef.sayStart("내일 오전 여섯 시 사십일 분, 문제를 풀어야 꺼지는 알람으로 맞췄어요")
        try { assertNotNull(EchoRef.selfEcho("내일 오전 여섯 시", System.currentTimeMillis())) } finally { EchoRef.sayEnd() }
    }

    @Test fun common() {
        assertEquals(3, EchoRef.common("라기오는없어", "구더하기오는얼마예요"))
        assertEquals(1, EchoRef.common("요육", "칠더하기육은얼마예요"))
    }

    // 두 자리 문제: 맞는 답이 문제 글과 몇 글자 겹쳐도 버리지 않는다
    @Test fun twoDigitAnswerKept() = saying("삼십칠 더하기 사십은 얼마예요?") {
        val now = System.currentTimeMillis()
        assertNull(EchoRef.selfEcho("칠십칠", now))
        assertNotNull(EchoRef.selfEcho("삼십칠", now))
    }

    @Test fun resampleKeepsToneAndLength() {
        val sr = 22050; val x = FloatArray(sr) { (0.5 * sin(2 * PI * 440 * it / sr)).toFloat() }
        val y = AecTest.resample(x, sr, 16000)
        assertEquals(16000, y.size)
        val expect = FloatArray(16000) { (0.5 * sin(2 * PI * 440 * it / 16000)).toFloat() }
        var err = 0.0; for (i in 100 until 15900) err = maxOf(err, Math.abs((y[i] - expect[i]).toDouble()))
        assertTrue("최대 차이 $err", err < 0.02)
    }
}
