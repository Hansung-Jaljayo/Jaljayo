package com.jaljayo.board

import com.jaljayo.board.brain.NumSplice
import org.junit.Assert.assertEquals
import org.junit.Test

// 11/14 보드 실제 녹음에서 나온 두 받아쓰기 결과(SenseVoice, Dolphin small)로 숫자 끼우기를 확인한다
class NumSpliceTest {
    private fun c(sv: String, dol: String, want: String) = assertEquals(sv, want, NumSplice.splice(sv, dol))

    @Test fun realRecordings() {
        c("320 해죠", "삼십 이십해줘", "삼십 이십 해죠")
        c("420", "사십 이십", "사십 이십")
        c("4십삼십해줘", "사십 삼십해줘", "사십 삼십해줘")
        c("머리 55도로 올려줘", "머리 오십오올려줘", "머리 오십오도로 올려줘")
        c("오전 9시 4 분의 알람 맞춰 줘", "오전 아홉시 사분에 알람 맞춰줘", "오전 아홉시 사 분의 알람 맞춰 줘")
        c("오후 2시 17 분에 알람 맞춰 죠", "오후 두시십칠분에알람을람맞춰줘", "오후 두시 십칠 분에 알람 맞춰 죠")
        c("0분이 아니라4분", "사십분이아니라사분", "사십분이 아니라사분")
        c("오늘 알람 오전 9시 4 분으로 바꿔 달 라고", "오늘람 오전아홉시사분으로바꿔달라고", "오늘 알람 오전 아홉시 사 분으로 바꿔 달 라고")
        c("모래 아침 7시 반에 깨워줘", "모래아침 일곱시 반에 깨워줘", "모래 아침 일곱시 반에 깨워줘")
        c("머리 30도 다리이 20도 해줘", "머리 삼십도 달리 이십도 해줘", "머리 삼십도 다리이 이십도 해줘")
        // 11/14 두 번째 시험: 붙여 적은 한글 숫자 나누기
        c("348 해줘", "삼십사십팔 해줘", "삼십 사십팔 해줘")
        c("12 72 해줘", "십이칠십이해줘", "십이 칠십이 해줘")
        c("3십40 해주", "삼십사십해줘", "삼십 사십 해주")
        c("머리 25도로 해줘", "머리이십오로 해줘", "머리 이십오도로 해줘")
        c("230회", "이십 삼십회", "이십 삼십회")   // 11/14 세 번째 시험: "해"가 "회"로
    }

    @Test fun keepsWhenNumbersDoNotLineUp() {
        c("320 해죠", "삼십", "320 해죠")
        c("9시 4분", "날홉세분", "9시 4분")
        c("잘 자요", "찾자요", "잘 자요")
    }

    // 11/16 보드 시험: "씹5도"(십오 도)
    @Test fun sipMixed() {
        assertEquals("다리를 십오도 올려", NumSplice.fixMixed(NumSplice.fixSip("다리를 씹5도 올려")))
        assertEquals("이십오도", NumSplice.fixMixed("이십5도"))
        assertEquals("삼십 도", NumSplice.fixMixed("3십 도"))
        assertEquals("머리를 30도 올려", NumSplice.fixMixed(NumSplice.fixSip("머리를 30도 올려")))
        assertEquals("320 올려줘", NumSplice.fixMixed("320 올려줘"))
        assertEquals("오십견", NumSplice.fixMixed("오십견"))
    }
}
