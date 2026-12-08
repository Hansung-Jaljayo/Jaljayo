package com.jaljayo.board.audio

/**
 * 11/22 목소리 모델에 넣기 전에 글자를 소리 나는 대로 바꾼다. 예: 맞췄어요 → 맏춰써요, 끌게요 → 끌께요, 각도를 → 각또를.
 * 안드로이드에 기대지 않는 순수 코틀린이라, 맥 시험(PronDumpTest)에서 학습 자료를 바꿀 때도 이 코드를 그대로 쓴다.
 * 그래서 학습과 보드에 들어가는 글자가 같다.
 *
 * 적용 범위(표준 발음법 중 형태소 분석 없이 가를 수 있는 것)
 *  - 어절(빈칸·문장부호 사이) 안에는 아래 규칙을 다 적용한다.
 *  - 빈칸 하나로 이어진 어절 사이: 막힌 받침(ㄱㄷㅂ) 뒤 된소리·비음화(다섯 시 → 다섣 씨, 삼십 도 → 삼십 또)와
 *    받침 ㄹ 관형형 뒤 '수·거·것·게·줄·데·지' 된소리(할 수 → 할 쑤)만 한다. 어절 사이 연음(기본 알람 → 기보 날람)은
 *    쉬는 자리에 따라 달라서 하지 않는다.
 *  - 연음(받침 + ㅇ), ㅎ 탈락·거센소리, 받침 대표음, 된소리, 'ㄹ' 어미 된소리(-ㄹ게·-ㄹ까·-ㄹ지 등),
 *    비음화, ㄹ의 비음화, 유음화, 구개음화(ㄷ·ㅌ + 이), ㅈ·ㅉ·ㅊ 뒤 ㅕ → ㅓ.
 *  - 문장부호·빈칸은 그대로 둔다.
 */
object Pron {
    // 초성 19: ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ
    private const val G = 0; private const val GG = 1; private const val N = 2; private const val D = 3; private const val DD = 4
    private const val R = 5; private const val M = 6; private const val B = 7; private const val BB = 8; private const val S = 9
    private const val SS = 10; private const val NG = 11; private const val J = 12; private const val JJ = 13; private const val CH = 14
    private const val K = 15; private const val T = 16; private const val P = 17; private const val H = 18

    // 받침 27(+0 없음)을 초성 번호 한두 개로 나타낸다. ㄳ = [ㄱ,ㅅ] 처럼
    private val JONG = arrayOf(
        intArrayOf(), intArrayOf(G), intArrayOf(GG), intArrayOf(G, S), intArrayOf(N), intArrayOf(N, J), intArrayOf(N, H), intArrayOf(D),
        intArrayOf(R), intArrayOf(R, G), intArrayOf(R, M), intArrayOf(R, B), intArrayOf(R, S), intArrayOf(R, T), intArrayOf(R, P), intArrayOf(R, H),
        intArrayOf(M), intArrayOf(B), intArrayOf(B, S), intArrayOf(S), intArrayOf(SS), intArrayOf(NG), intArrayOf(J), intArrayOf(CH),
        intArrayOf(K), intArrayOf(T), intArrayOf(P), intArrayOf(H),
    )
    private fun jongIndex(c: IntArray): Int = JONG.indexOfFirst { it.contentEquals(c) }.also { require(it >= 0) { c.toList() } }

    private class Syl(var cho: Int, var jung: Int, var jong: IntArray)

    /** 받침 대표음: 자음 앞이나 어절 끝에서 소리 나는 받침 하나 */
    private fun rep(c: IntArray): IntArray = when {
        c.isEmpty() -> c
        c.size == 2 -> when {
            c[0] == R && (c[1] == G) -> intArrayOf(G)          // ㄺ
            c[0] == R && (c[1] == M) -> intArrayOf(M)          // ㄻ
            c[0] == R && (c[1] == P) -> intArrayOf(B)          // ㄿ
            c[0] == R -> intArrayOf(R)                          // ㄼ ㄽ ㄾ ㅀ
            c[0] == G -> intArrayOf(G)                          // ㄳ
            c[0] == N -> intArrayOf(N)                          // ㄵ ㄶ
            else -> intArrayOf(B)                               // ㅄ
        }
        else -> when (c[0]) {
            GG, K -> intArrayOf(G)
            S, SS, J, CH, T, H -> intArrayOf(D)
            P -> intArrayOf(B)
            else -> c
        }
    }

    private fun tense(o: Int) = when (o) { G -> GG; D -> DD; B -> BB; S -> SS; J -> JJ; else -> o }
    private fun aspirate(o: Int) = when (o) { G -> K; D -> T; B -> P; J -> CH; else -> o }

    // 11/22 검토 지적: "제외 목록에 없으면 바꾼다"는 방식은 구멍이 생김(울지 마 → 울찌 마). 아는 꼴일 때만 바꾸고, 모르면 철자대로 둔다.
    // (1) 어절 안: 받침 ㄹ + 어절 끝 '게요'(-ㄹ게요: 끌게요 → 끌께요). 맨 '게'는 '길게 누르세요'의 '-게'와 갈리지 않아 바꾸지 않는다.
    //     (1)은 어간이 ㄹ로 끝나도 적용한다(열게요 → 열께요, 불게요 → 불께요: 어간 ㄹ과 어미 ㄹ이 겹쳐 적힘).
    //     (2)는 ㄹ 음절이 아래 ADN_LAST·ADN_WORDS(ㄹ을 붙인 용언 꼴)일 때만 한다. 어간 받침 ㄹ + 지(알지, 울지)는 철자대로 둔다
    // (2) 어절 안: 받침 ㄹ + 어절 끝 '지'(-ㄹ지: 할지 → 할찌). 단 다음 어절이 '마·말고·말아·말자·말까·않·못'이면 '-지 마/않다'라 바꾸지 않는다(울지 마)
    private val R_FUTURE_END = listOf("게요", "걸요", "거예요", "거야", "거죠")
    private val NOT_AFTER_JI = listOf("마", "말고", "말아", "말자", "말까", "않", "못")   // 말씀은 아님
    // (3) 어절 사이 '-(으)ㄹ' 관형형(표준 발음법 27항): 용언이 ㄹ을 붙인 꼴로 끝나는 두 음절 이상 어절, 또는 알려진 한 음절 꼴
    //  할(하다) 출(맞추·늦추·멈추) 릴(올리·내리·돌리·울리·드리) 갈(가다) 날(나다) 룰(미루) 꿀(바꾸) 둘(두다) 볼(보다) 켤 끌 뛸 될(되다)
    private val ADN_LAST = "할출릴갈날룰꿀둘볼켤끌뛸될"
    private val ADN_WORDS = setOf("할", "볼", "갈", "될", "켤", "끌", "움직일", "옮길", "앞당길", "당길")
    private val ADN_NOT = setOf("그날", "오늘날", "하루날")
    private fun adnominal(raw: String): Boolean =
        raw in ADN_WORDS || (raw.length >= 2 && raw.last() in ADN_LAST && raw !in ADN_NOT)

    fun convert(text: String): String {
        // 글을 어절(한글 음절 묶음)과 그 사이 글자로 나눈다
        val parts = ArrayList<Any>()      // ArrayList<Syl>(어절) 또는 String(사이 글자)
        var cur = ArrayList<Syl>(); val gap = StringBuilder()
        for (ch in text) {
            val o = ch.code
            if (o in 0xAC00..0xD7A3) {
                if (gap.isNotEmpty()) { parts.add(gap.toString()); gap.clear() }
                val s = o - 0xAC00; cur.add(Syl(s / 588, (s % 588) / 28, JONG[s % 28]))
            } else {
                if (cur.isNotEmpty()) { parts.add(cur); cur = ArrayList() }
                gap.append(ch)
            }
        }
        if (cur.isNotEmpty()) parts.add(cur)
        if (gap.isNotEmpty()) parts.add(gap.toString())
        // 어절 사이(빈칸 하나만 있을 때): ㄹ 관형형 된소리는 앞 어절을 바꾸기 전 받침으로 본다
        @Suppress("UNCHECKED_CAST")
        val words = parts.mapIndexedNotNull { i, x -> if (x is ArrayList<*>) i to (x as ArrayList<Syl>) else null }
        val rawText = words.associate { (i, w) -> i to w.joinToString("") { compose(it, it.jong).toString() } }
        val rawLast = words.associate { (i, w) -> i to w.last().jong }
        for ((k, iw) in words.withIndex()) {
            val (i, w) = iw
            val next = words.getOrNull(k + 1)?.let { (ni, _) -> if (ni == i + 2 && parts[i + 1] == " ") rawText[ni] else null }
            apply(w, rawText[i]!!, next)
        }
        for (k in 1 until words.size) {
            val (pi, pw) = words[k - 1]; val (ni, nw) = words[k]
            if (ni != pi + 2 || parts[pi + 1] != " ") continue          // 빈칸 하나로만 이어진 두 어절
            val a = pw.last(); val b = nw[0]
            val tensable = b.cho in intArrayOf(G, D, B, S, J)
            if (tensable && adnominal(rawText[pi]!!)) { b.cho = tense(b.cho); continue }
            if (tensable && rawLast[pi]!!.contentEquals(intArrayOf(R, B))) { b.cho = tense(b.cho); continue }   // 여덟 시 → 여덜 씨
            val x = a.jong.firstOrNull() ?: continue
            // 막힌 받침(ㄱㄷㅂ) 뒤 된소리·비음화는 어절 사이에서도 일어난다(다섯 시 → 다섣 씨, 삼십 도 → 삼십 또)
            if ((x == G || x == D || x == B) && b.cho in intArrayOf(G, D, B, S, J)) b.cho = tense(b.cho)
            else if ((x == G || x == D || x == B) && (b.cho == N || b.cho == M)) a.jong = intArrayOf(when (x) { G -> NG; D -> N; else -> M })
        }
        val out = StringBuilder()
        @Suppress("UNCHECKED_CAST")
        for (x in parts) if (x is String) out.append(x) else for (s in x as ArrayList<Syl>) out.append(compose(s, s.jong))
        return out.toString()
    }

    private fun compose(s: Syl, jong: IntArray): Char = ('가'.code + s.cho * 588 + s.jung * 28 + jongIndex(jong)).toChar()

    private fun apply(w: ArrayList<Syl>, raw: String, next: String?) {
        for (i in 0 until w.size - 1) {
            val a = w[i]; val b = w[i + 1]
            var c = a.jong
            if (c.isEmpty()) continue
            if (b.cho == NG) {                                   // 연음
                when {
                    c.size == 1 && c[0] == NG -> {}
                    c.size == 1 && c[0] == H -> a.jong = intArrayOf()                       // 좋아요 → 조아요
                    c.size == 2 && c[1] == H -> { a.jong = intArrayOf(); b.cho = c[0] }     // 많아 → 마나, 싫어 → 시러
                    c.size == 2 -> { a.jong = intArrayOf(c[0]); b.cho = if (c[1] == S) SS else c[1] }  // 없어 → 업써, 읽어 → 일거
                    else -> {
                        a.jong = intArrayOf()
                        // 구개음화: ㄷ·ㅌ + 이(또는 이가 줄어든 여) → 지·치 (같이 → 가치, 붙였어요 → 부처써요)
                        b.cho = if ((b.jung == 20 || b.jung == 6) && (c[0] == D || c[0] == T)) (if (c[0] == D) J else CH) else c[0]
                    }
                }
                continue
            }
            // ㅎ 받침 + 자음
            if (c.last() == H) {
                val rest = c.copyOf(c.size - 1)
                when (b.cho) {
                    G, D, J -> { b.cho = aspirate(b.cho); a.jong = rest; continue }        // 좋고 → 조코, 많다 → 만타
                    S -> { b.cho = SS; a.jong = rest; continue }                            // 좋소 → 조쏘
                    N -> { a.jong = if (rest.isEmpty()) intArrayOf(N) else rest; c = a.jong } // 놓는 → 논는, 싫니 → 실니(→ 유음화)
                    else -> { a.jong = if (rest.isEmpty()) intArrayOf(D) else rest; c = a.jong }
                }
            }
            // 자음 받침 + ㅎ → 거센소리
            if (b.cho == H) {
                val r = rep(c)
                val asp = when (r[0]) { G -> K; D -> if (c.size == 1 && c[0] == J) CH else T; B -> P; else -> -1 }
                if (asp >= 0) {
                    b.cho = asp
                    a.jong = if (c.size == 2 && c[0] == R) intArrayOf(R) else intArrayOf()  // 밝히다 → 발키다
                    continue
                }
                continue   // ㄴㅁㄹㅇ + ㅎ: 적힌 대로
            }
            // 받침 ㄹ + 어미 → 된소리 (끌게요 → 끌께요, 할지 → 할찌)
            if (c.size == 1 && c[0] == R) {
                val restWord = buildString { for (k in i + 1 until w.size) append(compose(w[k], w[k].jong)) }
                // 11/22 검토: ㄹ이 어간 받침인 말(알지, 울지)과 갈라야 함 → ㄹ을 붙인 용언 꼴로 아는 음절·어절일 때만
                val stem = raw.substring(0, i + 1)            // 앞 음절이 이미 바뀌었을 수 있어 원래 글자로 본다
                val known = raw[i] in ADN_LAST || stem in ADN_WORDS || ADN_WORDS.any { it.length >= 2 && stem.endsWith(it) }
                // 약속형 '-ㄹ게요' 등은 어간이 ㄹ로 끝나도(열다 → 열게요) 어간 ㄹ과 어미 ㄹ이 겹쳐 적힌 것이라 늘 된소리(11/22 검토)
                val future = restWord in R_FUTURE_END
                val ji = known && restWord == "지" && (next == null || NOT_AFTER_JI.none { next.startsWith(it) })
                if (future || ji) b.cho = tense(b.cho)
            }
            // 받침 ㄼ 뒤 된소리 (넓게 → 널께, 여덟도 → 여덜또)
            if (c.size == 2 && c[0] == R && c[1] == B && b.cho in intArrayOf(G, D, B, S, J)) b.cho = tense(b.cho)
            val r = rep(c); a.jong = r
            val x = r[0]
            // 된소리
            if ((x == G || x == D || x == B) && b.cho in intArrayOf(G, D, B, S, J)) b.cho = tense(b.cho)
            // 비음화
            if (b.cho == N || b.cho == M) a.jong = intArrayOf(when (x) { G -> NG; D -> N; B -> M; else -> x })
            // ㄹ 뒤
            if (b.cho == R) when (x) {
                M, NG -> b.cho = N
                G -> { a.jong = intArrayOf(NG); b.cho = N }
                B -> { a.jong = intArrayOf(M); b.cho = N }
                D -> { a.jong = intArrayOf(N); b.cho = N }
                N -> a.jong = intArrayOf(R)                                                   // 신라 → 실라
            }
            if (x == R && b.cho == N) b.cho = R                                               // 설날 → 설랄
        }
        // 어절 끝 받침 대표음
        w.last().jong = rep(w.last().jong)
        // ㅈ·ㅉ·ㅊ 뒤 ㅕ → ㅓ (가져 → 가저)
        for (s in w) if ((s.cho == J || s.cho == JJ || s.cho == CH) && s.jung == 6) s.jung = 4
    }
}
