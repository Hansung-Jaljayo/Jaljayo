package com.jaljayo.board

import com.jaljayo.board.brain.Rules
import com.jaljayo.board.model.PrevReply
import com.jaljayo.board.model.Prompt
import com.jaljayo.board.model.PromptFormat
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

// 11/14 결정 B4: 모델 입력의 [앞 대답]
class PrevReplyTest {
    private val head = "Below is the query from the users, please choose the correct function and generate the parameters to call the function. Query: "

    @Test fun offByDefault() {
        // 20차 모델은 [앞 대답]을 모른다. 11/15: 모델 파일 이름으로 정한다
        Prompt.forModel("v20-ans-q8_0.gguf")
        assertFalse(Prompt.PREV_REPLY_IN_PROMPT)
        assertEquals(PromptFormat.WITH_STATUS, Prompt.FORMAT)
        assertEquals("${head}[상태] 없음 [앞 질문] 없음 [말] 그럼 모레에 맞춰 Response:",
            Prompt.build("그럼 모레에 맞춰", null, null, reply = "이미 내일 오전 아홉 시 사 분 알람이 맞춰져 있어요"))
    }

    @Test fun replyFormat() {
        assertEquals("${head}[상태] 없음 [앞 질문] 없음 [앞 대답] 이미 내일 오전 아홉 시 사 분 알람이 맞춰져 있어요 [말] 그럼 모레에 맞춰 Response:",
            Prompt.build("그럼 모레에 맞춰", null, null, PromptFormat.WITH_REPLY, "이미 내일 오전 아홉 시 사 분 알람이 맞춰져 있어요"))
        assertEquals("${head}[상태] 알람 울리는 중 [앞 질문] 몇 시에 맞출까요? [앞 대답] 없음 [말] 일곱 시 Response:",
            Prompt.build("일곱 시", "몇 시에 맞출까요?", "알람 울리는 중", PromptFormat.WITH_REPLY, null))
        assertEquals("${head}[상태] 없음 [앞 질문] 없음 [앞 대답] 없음 [말] 머리 올려 Response:",
            Prompt.build("머리 올려", null, null, PromptFormat.WITH_REPLY, "  "))
    }

    @Test fun keepsTwoMinutes() {
        val p = PrevReply()
        p.record("내일 오전 일곱 시 알람으로 맞췄어요", asking = false, nowMs = 1_000)
        assertEquals("내일 오전 일곱 시 알람으로 맞췄어요", p.get(1_000 + 120_000))
        assertNull(p.get(1_000 + 120_001))
    }

    @Test fun contentlessDoesNotOverwrite() {
        val p = PrevReply()
        p.record("머리를 삼십 도로 올렸어요", false, 0)
        for (s in listOf("네, 사과 침대예요", Rules.ANGLE_AGAIN, "다시 한 번 말씀해 주세요. 삼 더하기 사는 얼마예요?", Rules.WHAT, Rules.LISTENING, Rules.CHAT, Rules.MISHEARD, ""))
            p.record(s, false, 10)
        assertEquals("머리를 삼십 도로 올렸어요", p.get(20))
        assertTrue(PrevReply.contentless("네, 바나나 침대예요"))
        assertFalse(PrevReply.contentless("내일 오전 일곱 시 알람으로 맞췄어요"))
    }

    @Test fun questionClears() {
        // 질문은 [앞 질문]에 들어가므로 앞 대답은 비운다
        val p = PrevReply()
        p.record("내일 오전 일곱 시 알람으로 맞췄어요", false, 0)
        p.record("몇 시에 맞출까요?", asking = true, nowMs = 5)
        assertNull(p.get(6))
    }

    @Test fun newReplyOverwrites() {
        val p = PrevReply()
        p.record("내일 오전 일곱 시 알람으로 맞췄어요", false, 0)
        p.record("내일 오전 여덟 시 알람으로 바꿨어요", false, 100)
        assertEquals("내일 오전 여덟 시 알람으로 바꿨어요", p.get(100 + 119_000))
    }
}

// 11/15: 모델 파일 이름으로 [앞 대답] 칸을 켜고 끈다
class PromptForModelTest {
    @Test fun byRound() {
        Prompt.forModel("v21-ans-q8_0.gguf"); assertEquals(PromptFormat.WITH_REPLY, Prompt.FORMAT)
        Prompt.forModel("v22-ans-q8_0.gguf"); assertEquals(PromptFormat.WITH_REPLY, Prompt.FORMAT)
        Prompt.forModel("v20-ans-q8_0.gguf"); assertEquals(PromptFormat.WITH_STATUS, Prompt.FORMAT)
        Prompt.forModel("v08-7-best-q8_0.gguf"); assertEquals(PromptFormat.WITH_STATUS, Prompt.FORMAT)
    }
}
