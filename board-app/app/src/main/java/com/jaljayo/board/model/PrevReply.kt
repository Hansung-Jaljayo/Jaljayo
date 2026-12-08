package com.jaljayo.board.model

import com.jaljayo.board.brain.Rules

/** 11/14 결정 B4: 모델 입력의 [앞 대답]. 보드가 직전에 사람 말에 한 대답 문장을 말한 그대로(숫자도 한글 그대로) 적어 둔다.
 *  - 내용이 없는 안내(다시 말해 달라, 무엇을 할까요, 듣고 있어요, 부르는 말 대답 "네, ○○ 침대예요" 등)는 앞 대답을 덮지 않는다.
 *  - 보드가 질문을 하면(대답을 기다림) 그 문장은 [앞 질문]에 들어가므로 앞 대답은 "없음"으로 비운다.
 *  - 적은 지 2분이 지나면 "없음"(null). */
class PrevReply(private val keepMs: Long = KEEP_MS) {
    var text: String? = null
        private set
    private var at = 0L

    /** say: 이번에 말한 문장, asking: 이 말이 대답을 기다리는 질문인지(두뇌의 waitingQuestion이 있음), nowMs: 지금 시각 */
    fun record(say: String, asking: Boolean, nowMs: Long) {
        val s = say.trim()
        if (s.isEmpty()) return
        if (asking) { clear(); return }
        if (contentless(s)) return
        text = s; at = nowMs
    }

    /** 모델 입력에 넣을 앞 대답. 없거나 2분이 지났으면 null(입력에는 "없음") */
    fun get(nowMs: Long): String? = text?.takeIf { nowMs - at <= keepMs }

    fun clear() { text = null; at = 0L }

    companion object {
        const val KEEP_MS = 120_000L
        private val WARD_CALL = Regex("^네, .+ 침대예요\\.?$")
        private val EMPTY = setOf(Rules.ANGLE_AGAIN, Rules.ANGLE_PAUSE, Rules.WHAT, Rules.EXACT, Rules.MISHEARD, Rules.CHAT, Rules.LISTENING,
            "멈춘 뒤에 말씀해 주세요", "다시 말씀드릴 안내가 없어요") + Rules.NEED.values

        /** 내용이 없는 안내인지(앞 대답을 덮지 않음) */
        fun contentless(say: String): Boolean {
            val s = say.trim()
            return s.isEmpty() || s in EMPTY || WARD_CALL.matches(s) || s.startsWith(Rules.ANGLE_AGAIN)
        }
    }
}
