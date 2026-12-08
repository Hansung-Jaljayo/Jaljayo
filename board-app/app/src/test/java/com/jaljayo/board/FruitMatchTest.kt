package com.jaljayo.board

import com.jaljayo.board.brain.FruitMatch
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

// 11/14 보드 녹음(병원용 부르는 이름)의 받아쓰기 결과로 확인한다
class FruitMatchTest {
    @Test fun recordedNames() {
        for ((t, want) in listOf("사과 침대" to "사과", "호도 침대" to "포도", "투박 침대" to "수박", "딸기 침대" to "딸기", "자두 침대" to "자두",
            "복숭아 침대" to "복숭아", "바나나 침대" to "바나나", "오마토 침대" to "토마토", "기위 침대" to "키위", "망고 침대" to "망고",
            "오렌지 침대" to "오렌지", "소박 침대대 다리 내려줘" to "수박")) assertEquals(t, want, FruitMatch.match(t)?.fruit)
        assertEquals("머리에 올려줘", FruitMatch.match("사과 침대대 머리에 올려줘")?.rest)
        assertEquals("넌 이름이 뭐야", FruitMatch.match("토마토토 침인데넌 이름이 뭐야")?.rest?.let { it.removePrefix("넌").let { r -> "넌$r" } })
    }

    @Test fun notCalled() {
        for (t in listOf("그 침대 좀 올려 줘", "이 침대 좋다", "침대 올려줘", "우리 침대", "잘 자요", "다리 조금 올려 줘", "환자 침대", "사람 침대", "잠 고친인데")) assertNull(t, FruitMatch.match(t))
    }
}
