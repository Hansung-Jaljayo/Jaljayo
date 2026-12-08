package com.jaljayo.board

import com.jaljayo.board.audio.Pron
import com.jaljayo.board.audio.VitsVoice
import org.junit.Assert.assertEquals
import org.junit.Test
import java.io.File

/** 11/22 발음 변환: 대표 사례 확인 + PRON_IN이 있으면 그 파일 줄마다 "원문\t변환\t토큰"을 PRON_OUT에 쓴다(학습 자료 변환용) */
class PronDumpTest {
    @Test fun cases() {
        val c = mapOf(
            "맞췄어요" to "맏춰써요", "끌게요" to "끌께요", "각도를 맞췄어요" to "각또를 맏춰써요", "껐어요" to "꺼써요",
            "늦췄어요" to "늗춰써요", "알람을 껐어요" to "알라믈 꺼써요", "같이 맞출게요" to "가치 맏출께요", "바꿨어요" to "바꿔써요",
            "꺼 둔 알람이 없어요" to "꺼 둔 알라미 업써요", "좋아요" to "조아요", "많다" to "만타",
            "신라" to "실라", "국물" to "궁물", "정리" to "정니", "네, 사과 침대예요" to "네, 사과 침대예요", "가져요" to "가저요",
            "되돌릴까요?" to "되돌릴까요?", "멈출게요" to "멈출께요", "높이를" to "노피를", "다섯 시" to "다섣 씨", "삼십 도" to "삼십 또", "예약 대신" to "예약 때신", "월 수 금요일" to "월 수 그묘일", "모델을 거치지" to "모데를 거치지", "길게 누르세요" to "길게 누르세요", "되돌아갈 자세" to "되도라갈 짜세", "여덟 시" to "여덜 씨", "붙였어요" to "부처써요", "칠 단계" to "칠 단계", "끝에" to "끄테", "울지 마세요" to "울지 마세요", "할지 말씀해 주세요" to "할찌 말씀해 주세요", "열게요" to "열께요", "불게요" to "불께요", "제가 살게요" to "제가 살께요", "알지 모르겠어요" to "알지 모르게써요", "그날 저녁" to "그날 저녁", "옮길지" to "옴길찌", "움직일게요" to "움지길께요", "내일까지" to "내일까지", "꺼 둘 날이" to "꺼 둘 나리", "둘 이상" to "둘 이상", "주말 저녁" to "주말 저녁", "설정할 시각" to "설정할 씨각", "말 자세" to "말 자세", "켤 수 있어요" to "켤 쑤 이써요", "읽어요" to "일거요", "없어요" to "업써요",
        )
        for ((k, v) in c) assertEquals(k, v, Pron.convert(k))
    }

    @Test fun dump() {
        val inp = System.getenv("PRON_IN") ?: return
        File(System.getenv("PRON_OUT")).printWriter().use { w ->
            for (l in File(inp).readLines()) { val p = Pron.convert(l); w.println("$l\t$p\t${VitsVoice.tokens(p).joinToString(",")}") }
        }
    }
}
