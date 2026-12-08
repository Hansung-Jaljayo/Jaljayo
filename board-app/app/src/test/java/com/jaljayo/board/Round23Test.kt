package com.jaljayo.board

import com.jaljayo.board.brain.AlarmItem
import com.jaljayo.board.brain.Angles
import com.jaljayo.board.brain.BedState
import com.jaljayo.board.brain.Brain
import com.jaljayo.board.brain.Spec
import com.jaljayo.board.brain.Turn
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.File

/** 11/23 23차 규격: set_angles amount_type(규칙표 11-49), 종류+난이도 알람 바꾸기(11-52) */
class Round23Test {
    private val spec = Spec(File("src/main/assets/spec_v09.json").readText())
    private val brain = Brain { 1_800_000_000_000L }
    private fun run(s: BedState, heard: String, out: String): Turn {
        val r = spec.parse(Spec.upgrade(out)); assertTrue(out, r is Spec.Result.Ok)
        return brain.handle(s, heard, (r as Spec.Result.Ok).cmd, out)
    }

    @Test fun twoAnglesUpDown() {
        val s = BedState(angles = Angles(20.0, 10.0), target = Angles(20.0, 10.0))
        val up = run(s, "머리 십 도 다리 십 도 올려", "<maum_0>(command=set_angles, purpose=none, head=10, leg=10, amount_type=up, confirm=no)<maum_end>")
        assertEquals(Angles(30.0, 20.0), up.state.target)
        val down = run(s, "머리 오 도 다리 오 도 내려", "<maum_0>(command=set_angles, purpose=none, head=5, leg=5, amount_type=down, confirm=no)<maum_end>")
        assertEquals(Angles(15.0, 5.0), down.state.target)
        val to = run(s, "머리 삼십 도 다리 이십 도로 올려", "<maum_0>(command=set_angles, purpose=none, head=30, leg=20, amount_type=target, confirm=no)<maum_end>")
        assertEquals(Angles(30.0, 20.0), to.state.target)
        // 22차까지 모델 출력(amount_type 없음)은 그 각도로
        val old = run(s, "삼십 이십 해 줘", "<maum_0>(command=set_angles, purpose=none, head=30, leg=20, confirm=no)<maum_end>")
        assertEquals(Angles(30.0, 20.0), old.state.target)
    }

    @Test fun typeWithLevel() {
        val a = AlarmItem(id = 1, time = java.time.LocalTime.of(7, 0))
        val s = BedState(alarms = listOf(a), lastAlarmId = 1)
        val t = run(s, "두 자리 덧셈 알람으로 바꿔 줘", "<maum_1>(command=change_type, target=none, target_ampm=none, target_days=none, date=none, type=question, scope=none, target_type=none, target_order=none, confirm=no)<maum_end>")
        val b = t.state.alarms.first()
        assertEquals("question", b.type); assertEquals(2, b.level)
    }
}
