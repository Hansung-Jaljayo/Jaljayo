package com.jaljayo.board

import com.jaljayo.board.audio.NameScorer
import org.junit.Assert.assertEquals
import org.junit.Test
import java.io.File

// 11/16: 기준 표(namescorer_ref.tsv)를 새 받아쓰기 모델(ft1)의 파이썬 점수로 바꿨다.
// 11/15: 코틀린 이름 점수(보드와 같은 onnxruntime 1.28)로 맥의 녹음 전부를 채점해 stt_1115/out/kotlin_name.tsv에 남긴다.
// 파이썬판(onnxruntime 1.19)과 점수가 조금 달라서(int8 계산 차이), 1등 과일과 이름 앞 글자 칸만 같은지 본다. 녹음·모델이 이 맥에 있을 때만 돈다
class NameScorerTest {
    private val base = File(System.getProperty("user.home") + "/GoodNight/ai-training-v5/reports/next-step-1107/round22/stt_1115")
    private val asr = File("src/main/assets/models/asr")

    private fun wav(f: File): FloatArray {
        val b = f.readBytes(); val n = (b.size - 44) / 2
        return FloatArray(n) { val lo = b[44 + it * 2].toInt() and 0xff; val hi = b[45 + it * 2].toInt(); ((hi shl 8) or lo).toShort() / 32768f }
    }

    @Test fun scoreAll() {
        if (!base.isDirectory) return
        val s = NameScorer(File(asr, "model.int8.onnx"), File(asr, "tokens.txt"))
        for (line in javaClass.classLoader!!.getResource("namescorer_ref.tsv")!!.readText().lines().filter { it.isNotBlank() }) {
            val (f, top, _, _, before) = line.split('\t')
            val r = s.score(wav(File(base, "rec/$f")))
            assertEquals(top, r.top); assertEquals(before.toInt(), r.before)
        }
        val files = (base.resolve("rec").listFiles { f -> f.name.endsWith(".wav") && !f.name.endsWith("-raw.wav") }!!.toList() +
            base.resolve("synth").listFiles { f -> f.name.endsWith(".wav") }!!.toList()).sortedBy { it.path }
        val out = StringBuilder(); var ms = 0L
        for (f in files) {
            val r = s.score(wav(f)); ms += r.ms
            out.append("${f.parentFile.name}/${f.name}\t${r.top}\t${r.diff}\t${r.margin}\t${r.before}\t${r.after}\t${r.fruit ?: "-"}\n")
        }
        base.resolve("out/kotlin_name.tsv").writeText(out.toString())
        println("코틀린 채점 ${files.size}개, 평균 ${ms / files.size}ms")
    }
}

// 11/16: 덜 끝난 말 판정(맥 시험과 같은 기준)
class IncompleteTest {
    private fun inc(t: String) = com.jaljayo.board.audio.Incomplete.check(t)
    @Test fun rule() {
        for (t in listOf("머리를", "알람을", "다리", "계산 알람으로", "삼십", "30", "삼십 도", "30도")) org.junit.Assert.assertTrue(t, inc(t))
        for (t in listOf("머리 삼십도 올려줘", "오후 아홉시 사십분", "포도", "사과 침대", "응", "잘 자요", "사과 먹고 싶다", "오늘 날씨 어때", "오", "삼십 이십 해줘", "30도 올려줘")) org.junit.Assert.assertFalse(t, inc(t))
    }
}
