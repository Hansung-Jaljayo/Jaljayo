package com.jaljayo.board

import com.jaljayo.board.brain.AlarmItem
import com.jaljayo.board.brain.BedState
import com.jaljayo.board.brain.Brain
import com.jaljayo.board.brain.Spec
import com.jaljayo.board.brain.Turn
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.File
import java.time.DayOfWeek
import java.time.LocalTime

// 11/23 결정(24차): 이유 묻기 대답 셋(11-66), 요일만 말한 알람 묻기(11-71)
class Round24BoardTest {
    private val spec = Spec(File("src/main/assets/spec_v09.json").readText())
    private val brain = Brain { 1_800_000_000_000L }
    private fun say(s: BedState, heard: String, out: String): Turn {
        val r = spec.parse(Spec.upgrade(out))
        assertTrue("$out -> $r", r is Spec.Result.Ok)
        return brain.handle(s, heard, (r as Spec.Result.Ok).cmd, out)
    }
    private val flat = BedState(timeValid = true)
    private val why = "<maum_4>(command=tell_reason)<maum_end>"

    @Test fun reasonWithoutQuestion() {
        assertEquals("말씀하신 대로 했어요. 다르게 하시려면 다시 말해 주세요", say(flat, "왜 방금 그렇게 했니", why).say)
    }

    @Test fun reasonAfterValueQuestionRepeatsIt() {
        val q = say(flat, "자세 바꿔 줘", "<maum_0>(command=call, purpose=none, confirm=no)<maum_end>")
        val t = say(q.state, "왜 그렇게 물어", why)
        assertTrue(t.say, t.say.startsWith("말씀만으로는 정할 수 없어서 여쭤봤어요. "))
        assertEquals(q.state.pending?.kind, t.state.pending?.kind)   // 질문은 그대로 남는다
    }

    @Test fun reasonAfterYesNoQuestion() {
        val q = say(flat, "책 보는 자세로 바꾸면 좋겠어", "<maum_0>(command=call, purpose=read, confirm=yes)<maum_end>")
        assertEquals("바꿔도 될지 대답을 아직 못 들어서 기다리고 있었어요. 지금 바꿀까요?", say(q.state, "왜 안 바꿨어", why).say)
    }

    @Test fun weekdayOnlyReadsThatWeekday() {
        // 매일 아침 알람과 금요일에만 울리는 알람: 금요일 알람을 물으면 가장 가까운 금요일의 알람을 모두 읽는다
        val s = flat.copy(alarms = listOf(AlarmItem(1, LocalTime.of(7, 0), DayOfWeek.entries.toSet()), AlarmItem(2, LocalTime.of(9, 30), setOf(DayOfWeek.FRIDAY))))
        val t = say(s, "금요일 하루 울릴 알람이 궁금해", "<maum_4>(command=tell_alarms, date=none, days=fri, target_type=none)<maum_end>")
        assertTrue(t.say, t.say.contains("아홉 시 반") && t.say.contains("일곱 시"))
    }

    // 11/24 경계 12(11-73): 머리·다리 방향이 달라도 한 번에
    @Test fun headUpLegDownAtOnce() {
        val s = flat.copy(angles = com.jaljayo.board.brain.Angles(20.0, 20.0), target = com.jaljayo.board.brain.Angles(20.0, 20.0))
        val t = say(s, "머리 올리고 다리 내려", "<maum_0>(command=set_angles, purpose=none, head=none, leg=none, head_type=up, leg_type=down, confirm=no)<maum_end>")
        assertEquals(30.0, t.state.target.head, 0.1); assertEquals(10.0, t.state.target.leg, 0.1)
    }

    @Test fun perPartNumbersAndTarget() {
        val s = flat.copy(angles = com.jaljayo.board.brain.Angles(20.0, 20.0), target = com.jaljayo.board.brain.Angles(20.0, 20.0))
        val t = say(s, "머리 삼십 도로 하고 다리는 오 도 내려", "<maum_0>(command=set_angles, purpose=none, head=30, leg=5, head_type=target, leg_type=down, confirm=no)<maum_end>")
        assertEquals(30.0, t.state.target.head, 0.1); assertEquals(15.0, t.state.target.leg, 0.1)
    }

    @Test fun perPartAsksFirstWhenWish() {
        val s = flat.copy(angles = com.jaljayo.board.brain.Angles(20.0, 20.0), target = com.jaljayo.board.brain.Angles(20.0, 20.0))
        val t = say(s, "머리 좀 올리고 다리 많이 내리고 싶어", "<maum_0>(command=set_angles, purpose=none, head=small, leg=large, head_type=up, leg_type=down, confirm=yes)<maum_end>")
        assertEquals("머리를 5도 올리고 다리를 20도 내릴까요?", t.say)
    }

    @Test fun oldAmountTypeStillRead() {
        assertEquals("<maum_0>(command=set_angles, purpose=none, head=10, leg=10, head_type=up, leg_type=up, confirm=no)<maum_end>",
            Spec.upgrade("<maum_0>(command=set_angles, purpose=none, head=10, leg=10, amount_type=up, confirm=no)<maum_end>"))
    }

    // 11/24 경계 13(11-74)
    @Test fun oneAtATime() {
        assertEquals("한 번에 한 가지 일만 말씀해 주세요", say(flat, "알람 끄고 휴식 자세였으면", "<maum_3>(reason=one_at_a_time)<maum_end>").say)
    }
}
