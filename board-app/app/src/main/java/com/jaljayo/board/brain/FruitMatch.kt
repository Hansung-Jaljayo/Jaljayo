package com.jaljayo.board.brain

// 병원용 부르는 이름(설계서 6장, 10/12 결정): 과일 12개 중 하나 + "침대". 받아 적은 말 앞부분을 12개와 자모 편집 거리로 비교한다.
// 11/14 보드 녹음: "포도"→"호도", "수박"→"투박·소박", "토마토"→"오마토", "키위"→"기위"처럼 첫소리 하나가 틀려 가장 가까운 과일로 찾는다.
// 한 과일에만 확실히 가까울 때만(거리 1 이하·긴 이름은 1/3 이하, 둘째와 2 이상 차이) 그 이름으로 보고, 애매하면 아무 침대도 부르지 않은 것으로 본다.
// 맥 검증: GoodNight/outputs/stt-survey/ward/fruit_match.py(과일 녹음 16개 중 14개, 과일 아닌 말 8개 중 잘못 반응 0)
object FruitMatch {
    val FRUITS = listOf("사과", "포도", "수박", "딸기", "자두", "복숭아", "바나나", "토마토", "키위", "참외", "망고", "오렌지")
    private val BED = Regex("^(.{1,5}?)(침대대|침대|침인데|침데|침때)(.*)$")

    data class Called(val fruit: String, val rest: String)

    private fun jamo(s: String): List<Int> {
        val out = mutableListOf<Int>()
        for (c in s) if (c in '가'..'힣') {
            val i = c - '가'
            out += i / 588; out += 100 + (i % 588) / 28; if (i % 28 != 0) out += 200 + i % 28
        }
        return out
    }

    private fun ed(a: List<Int>, b: List<Int>): Int {
        val d = IntArray(b.size + 1) { it }
        for (i in 1..a.size) {
            var p = d[0]; d[0] = i
            for (j in 1..b.size) { val t = d[j]; d[j] = minOf(d[j] + 1, d[j - 1] + 1, p + if (a[i - 1] == b[j - 1]) 0 else 1); p = t }
        }
        return d[b.size]
    }

    /** "사과 침대 머리 올려 줘"면 (사과, "머리 올려 줘"). 과일과 "침대"가 확실하지 않으면 null */
    fun match(text: String): Called? {
        val compact = text.replace(" ", "")
        val m = BED.matchEntire(compact) ?: return null
        val pre = m.groupValues[1]
        val j = jamo(pre)
        val sc = FRUITS.map { ed(j, jamo(it)) to it }.sortedBy { it.first }
        val (d1, f1) = sc[0]; val d2 = sc[1].first
        if (d1 > maxOf(1, jamo(f1).size / 3) || d2 - d1 < 2) return null
        // 나머지 말은 띄어쓰기를 살려 원래 글에서 잘라 낸다(앞에서 "침대" 꼴이 끝나는 자리)
        val bedEnd = pre.length + m.groupValues[2].length
        var seen = 0; var cut = text.length
        for ((i, c) in text.withIndex()) { if (c != ' ') { seen++; if (seen == bedEnd) { cut = i + 1; break } } }
        return Called(f1, text.substring(cut).trim())
    }
}
