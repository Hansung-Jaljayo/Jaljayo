package com.jaljayo.board.brain

// 11/14 받아쓰기 비교: SenseVoice는 잘자요·짧은 대답·일반 명령을 잘 적지만 숫자를 아라비아 숫자로 붙여 적는다("삼십 이십" → "320").
// Dolphin small은 숫자를 한글로 띄어 적는 대신 짧은 말이 약하다. 그래서 SenseVoice 문장을 그대로 두고 숫자 자리만 Dolphin이 적은 한글 숫자로 바꿔 끼운다.
// 두 모델의 숫자 개수·값이 맞춰지지 않으면 바꾸지 않는다(보드가 지금처럼 다시 묻는다). 맥 검증: GoodNight/outputs/stt-survey/splice.py
object NumSplice {
    private val SINO = mapOf('영' to 0, '공' to 0, '일' to 1, '이' to 2, '삼' to 3, '사' to 4, '오' to 5, '육' to 6, '칠' to 7, '팔' to 8, '구' to 9)
    private val UNIT = mapOf('십' to 10, '백' to 100)
    private val NATIVE = mapOf("열한" to 11, "열두" to 12, "열" to 10, "한" to 1, "두" to 2, "세" to 3, "네" to 4, "다섯" to 5, "여섯" to 6, "일곱" to 7, "여덟" to 8, "아홉" to 9)
    private val SV_TOK = Regex("[0-9영일이삼사오육칠팔구십백]*[0-9][0-9영일이삼사오육칠팔구십백]*")
    private const val UNITS = "도|분|시|단계|초|퍼센트|번째"
    private val DOL = Regex("(?<nat>열한|열두|다섯|여섯|일곱|여덟|아홉|열|한|두|세|네)(?=\\s?시)" +
        "|(?<s1>[영일이삼사오육칠팔구십백]+)(?=\\s?(?:$UNITS))" +
        "|(?:(?<=^)|(?<=\\s)|(?<=머리)|(?<=다리))(?<s2>[영일이삼사오육칠팔구십백]+)(?=\\s|$|해|로|요|에|올|내|까지|회|줘|죠|조|주|헤)")

    fun sinoVal(s: String): Int? {
        var total = 0; var d: Int? = null
        for (ch in s) {
            when {
                ch in SINO -> { if (d != null) return null; d = SINO.getValue(ch) }
                ch in UNIT -> { total += (d ?: 1) * UNIT.getValue(ch); d = null }
                else -> return null
            }
        }
        return total + (d ?: 0)
    }

    /** 0을 뺀 숫자 자리 차례. "320"과 "삼십 이십"(30·20)이 같은 말에서 나왔는지 볼 때 쓴다 */
    private fun sig(s: String) = buildString {
        for (ch in s) if (ch.isDigit()) { if (ch != '0') append(ch) } else SINO[ch]?.let { if (it != 0) append(it) }
    }

    private fun svVal(tok: String): Int? = if (tok.all { it.isDigit() }) tok.toIntOrNull()
        else sinoVal(tok.map { if (it.isDigit()) "영일이삼사오육칠팔구"[it - '0'] else it }.joinToString(""))

    fun dolNumbers(t: String): List<Pair<String, Int>> = DOL.findAll(t).flatMap { m ->
        val nat = m.groups["nat"]
        if (nat != null) sequenceOf(nat.value to NATIVE.getValue(nat.value))
        else {
            val s = (m.groups["s1"] ?: m.groups["s2"])?.value
            if (s == null) emptySequence() else splitRun(s).asSequence().mapNotNull { w -> sinoVal(w)?.let { w to it } }
        }
    }.toList()

    /** 11/14 보드 시험: "삼십사십팔", "십이칠십이"처럼 붙여 적은 한글 숫자를 나눈다. "○십" 앞(첫 글자 제외)에서 끊는다 */
    fun splitRun(s: String): List<String> {
        val out = mutableListOf<String>(); var b = 0
        for (i in 1 until s.length - 1) if (s[i] in SINO && SINO[s[i]] != 0 && s[i + 1] == '십' && i > b) { out += s.substring(b, i); b = i }
        out += s.substring(b)
        return out
    }

    fun hasDigit(s: String) = s.any { it in '0'..'9' }

    // 11/16 보드 시험: "다리를 십오 도"가 "씹5도"로 적혀 모델이 5도만 올렸다. 숫자 바로 앞의 씹·쉽·싶은 십으로 본다
    private val SIP = Regex("[씹쉽싶](?=[0-9])")
    fun fixSip(s: String) = SIP.replace(s, "십")

    // 한글 숫자와 아라비아 숫자가 섞인 덩어리("십5", "이십5", "3십")는 한글 숫자로 바꾼다. 십·백이 들어 있고 값이 읽힐 때만
    private val MIXED = Regex("[0-9영일이삼사오육칠팔구십백]*[십백][0-9영일이삼사오육칠팔구십백]*")
    fun fixMixed(s: String) = MIXED.replace(s) { m ->
        val t = m.value
        if (t.none { it.isDigit() }) return@replace t
        val h = t.map { if (it.isDigit()) "영일이삼사오육칠팔구"[it - '0'] else it }.joinToString("")
        if (sinoVal(h) != null) h else t
    }

    fun splice(sv: String, dol: String): String {
        val toks = SV_TOK.findAll(sv).toList()
        if (toks.isEmpty()) return sv
        val nums = dolNumbers(dol); var j = 0
        val rep = mutableListOf<String>()
        for (m in toks) {
            val tok = m.value; val v = svVal(tok)
            if (j < nums.size && nums[j].second == v) { rep += nums[j].first; j++; continue }
            var done = false
            for (k in 2..3) {   // "320" 한 덩어리가 "삼십 이십" 두 개였던 경우
                if (j + k <= nums.size && sig(tok) == sig(nums.subList(j, j + k).joinToString("") { it.second.toString() })) {
                    rep += nums.subList(j, j + k).joinToString(" ") { it.first }; j += k; done = true; break
                }
            }
            if (done) continue
            val mixed = tok.any { it.isDigit() } && tok.any { !it.isDigit() }
            if (j < nums.size && ((mixed && sig(tok) == sig(nums[j].second.toString())) || (v == 0 && nums[j].second > 0 && nums[j].second % 10 == 0))) {
                rep += nums[j].first; j++; continue
            }
            return sv
        }
        var out = sv
        for ((m, r) in toks.zip(rep).reversed()) out = out.substring(0, m.range.first) + r + out.substring(m.range.last + 1)
        return out
    }
}
