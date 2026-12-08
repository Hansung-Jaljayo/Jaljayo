package com.jaljayo.board.model

// 모델에 넣는 입력 문장을 만든다. 학습 때와 같은 모양이어야 한다
enum class PromptFormat {
    QUERY_ONLY,     // 옛 모델: "... Query: {문장} Response:"
    WITH_QUESTION,  // 앞 질문 모델: "... Query: [앞 질문] {질문 또는 없음} [말] {문장} Response:"
    WITH_STATUS,    // 11차부터 20차 모델: "... Query: [상태] {상태} [앞 질문] {질문 또는 없음} [말] {문장} Response:"
    WITH_REPLY,     // 21차 모델(11/14 결정 B4): "... Query: [상태] {상태} [앞 질문] {질문 또는 없음} [앞 대답] {앞 대답 또는 없음} [말] {문장} Response:"
}

object Prompt {
    /** 11/14 B4: 모델 입력에 [앞 대답]을 넣을지. 20차까지 모델은 이 칸을 배우지 않았으므로 기본은 끔.
     *  11/15: 보드가 켤 때 고른 모델 파일 이름으로 정한다(forModel). 21차부터(v21-, v22- …) 켬 */
    @Volatile var PREV_REPLY_IN_PROMPT = false

    /** 모델 파일 이름(v21-ans-q8_0.gguf 등)의 차수가 21 이상이면 [앞 대답] 칸을 넣는다 */
    fun forModel(fileName: String) {
        val round = Regex("^v(\\d+)-").find(fileName)?.groupValues?.get(1)?.toIntOrNull() ?: 0
        PREV_REPLY_IN_PROMPT = round >= 21
    }

    /** 지금 쓰는 모델의 입력 모양. 옛 모델을 쓸 때만 QUERY_ONLY 또는 WITH_QUESTION으로 바꾼다 */
    val FORMAT get() = if (PREV_REPLY_IN_PROMPT) PromptFormat.WITH_REPLY else PromptFormat.WITH_STATUS

    // 학습 때와 같은 입력 모양. 선배 앱처럼 앞에 <|im_start|>를 붙이지 않는다
    const val HEAD = "Below is the query from the users, please choose the correct function and generate the parameters to call the function. Query: "
    const val NO_QUESTION = "없음"
    const val NO_STATUS = "없음"
    const val NO_REPLY = "없음"

    /** 11/23: 보드가 한 말을 학습 글 표기로(티비 → TV) */
    fun trainSpelling(said: String) = said.replace("티비", "TV")

    /** text: 들은 말, asked: 지금 대답을 기다리는 질문(두뇌가 실제로 말한 문장), 없으면 null,
     *  status: 보드 상태(Brain.status 값: "알람 울리는 중", "침대 움직이는 중", "없음"), 없으면 "없음",
     *  reply: 보드가 직전에 한 대답 문장(PrevReply.get 값, 2분 지나면 null), 없으면 "없음". WITH_REPLY 모양에서만 쓴다 */
    fun build(text: String, asked: String?, status: String? = null, format: PromptFormat = FORMAT, reply: String? = null): String {
        // 11/23: 보드는 TV를 "티비"로 말하지만 학습 글의 [앞 질문]·[앞 대답]은 "TV"로 적혀 있어 모델 입력에서는 TV로 맞춘다(들은 말 [말]은 그대로)
        val q = asked?.trim()?.takeIf { it.isNotEmpty() }?.let(::trainSpelling) ?: NO_QUESTION
        val st = status?.trim()?.takeIf { it.isNotEmpty() } ?: NO_STATUS
        val r = reply?.trim()?.takeIf { it.isNotEmpty() }?.let(::trainSpelling) ?: NO_REPLY
        return when (format) {
            PromptFormat.QUERY_ONLY -> "$HEAD$text Response:"
            PromptFormat.WITH_QUESTION -> "$HEAD[앞 질문] $q [말] $text Response:"
            PromptFormat.WITH_STATUS -> "$HEAD[상태] $st [앞 질문] $q [말] $text Response:"
            PromptFormat.WITH_REPLY -> "$HEAD[상태] $st [앞 질문] $q [앞 대답] $r [말] $text Response:"
        }
    }
}
