package com.jaljayo.board

import com.jaljayo.board.brain.Angles
import com.jaljayo.board.brain.BedState
import com.jaljayo.board.brain.Brain
import com.jaljayo.board.brain.Purpose
import com.jaljayo.board.brain.Rules
import com.jaljayo.board.brain.Spec
import com.jaljayo.board.brain.Turn
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.File

// 11/13: 예약 자세 바꾸기(change_reserve_purpose)에서 어느 예약인지 말하지 않았을 때(target=none)
// 걸린 예약이 있으면 바꿀지 먼저 묻고, 없으면 새 예약을 맞출지 묻는다
class Round19BoardTest {
    private val spec = Spec(File("src/main/assets/spec_v09.json").readText())
    private val brain = Brain { 1_800_000_000_000L }
    private fun say(s: BedState, heard: String, out: String): Turn {
        val r = spec.parse(Spec.upgrade(out))
        assertTrue("$out -> $r", r is Spec.Result.Ok)
        return brain.handle(s, heard, (r as Spec.Result.Ok).cmd, out)
    }
    private val flat = BedState(timeValid = true)
    private val yes = "<maum_2>(type=yes, value=none)<maum_end>"
    private val no = "<maum_2>(type=no, value=none)<maum_end>"
    private fun change(target: String, purpose: String, confirm: String = "no") =
        "<maum_0>(command=change_reserve_purpose, target=$target, purpose=$purpose, confirm=$confirm)<maum_end>"
    // 한 시간 뒤 독서 자세 예약이 걸린 상태
    private val reserved = say(flat, "한 시간 뒤에 독서 자세로 예약해 줘", "<maum_0>(command=reserve, purpose=read, date=none, ampm=none, time=01:00, time_type=relative, confirm=no)<maum_end>").state

    // 11/23(24차, 11-64): 예약 명령은 reserve 하나. 걸린 예약이 있으면 요청은 말한 값만 바로 바꾸고, 바람은 한 번 묻는다
    @Test fun requestChangesPurposeAtOnce() {
        val t = say(reserved, "예약 잠 자세로 해 줘", change("none", "sleep"))
        assertEquals("한 시간 뒤 독서 자세 예약을 잠 자세 예약으로 바꿨어요", t.say)
        assertEquals(Purpose.SLEEP, t.state.reservation?.purpose)
        assertEquals(Rules.DEFAULTS.getValue(Purpose.SLEEP), t.state.reservation!!.target)
        assertEquals(reserved.reservation!!.atMs, t.state.reservation!!.atMs)   // 시각은 그대로
        assertNull(t.state.pending)
    }

    // 예약이 없으면 새 예약: 시각을 묻고, 대답하면 그 자세로 걸린다
    @Test fun noReservationMakesNewAndAsksTime() {
        val t = say(flat, "예약 잠 자세로 해 줘", change("none", "sleep"))
        assertEquals("몇 시에 바꿀까요?", t.say)
        assertEquals("set_time", t.state.pending?.kind)
        val done = say(t.state, "한 시간 뒤", "<maum_2>(type=duration, value=01:00)<maum_end>")
        assertEquals(Purpose.SLEEP, done.state.reservation?.purpose)
        assertEquals(1_800_000_000_000L + 60 * 60_000L, done.state.reservation?.atMs)
    }

    // 늦춰·앞당겨는 걸린 예약이 있어야 한다
    @Test fun laterWithoutReservationSaysNone() {
        val o = "<maum_0>(command=reserve, purpose=none, date=none, ampm=none, time=00:30, time_type=later, confirm=no)<maum_end>"
        assertEquals(Rules.NO_RESERVATION, say(flat, "예약 삼십 분 늦춰 줘", o).say)
        val t = say(reserved, "예약 삼십 분 늦춰 줘", o)
        assertEquals(reserved.reservation!!.atMs + 30 * 60_000L, t.state.reservation!!.atMs)
        assertEquals(Purpose.READ, t.state.reservation?.purpose)
    }

    // 이미 같은 자세면 알린다
    @Test fun sameAsReservedSaysAlready() {
        val t = say(reserved, "예약 독서 자세로 해 줘", change("none", "read"))
        assertEquals("이미 한 시간 뒤 독서 자세 예약이에요", t.say)
        assertNull(t.state.pending)
    }

    // 각도만 정한 예약과 평평하게: 문장이 어색하지 않아야 한다
    @Test fun angleOnlyAndFlatWording() {
        val angles = say(flat, "삼십 분 뒤에 이십 삼십 해 줘", "<maum_0>(command=reserve_angles, date=none, ampm=none, time=00:30, time_type=relative, head=20, leg=30, confirm=no)<maum_end>").state
        val t = say(angles, "예약 잠 자세로 해 줘", change("none", "sleep"))
        assertEquals("삼십 분 뒤 머리 20도, 다리 30도로 바꾸는 예약을 잠 자세 예약으로 바꿨어요", t.say)
        assertEquals(Purpose.SLEEP, t.state.reservation?.purpose)
        assertEquals(false, t.state.reservation?.angleOnly)
        val f = say(reserved, "예약 평평하게 해 줘", change("none", "flat"))
        assertEquals("한 시간 뒤 독서 자세 예약을 평평하게 바꾸는 예약으로 바꿨어요", f.say)
    }

    // 바람 말투(confirm=yes)면 한 번 묻고, "응"이면 바꾸고 "아니"면 그대로
    @Test fun wishFormAsksOnce() {
        val q = say(reserved, "예약 잠 자세로 해 주면 좋겠어", change("none", "sleep", "yes"))
        assertEquals("한 시간 뒤 독서 자세 예약을 잠 자세 예약으로 바꿀까요?", q.say)
        assertEquals(reserved.reservation, q.state.reservation)
        assertEquals(Purpose.SLEEP, say(q.state, "응", yes).state.reservation?.purpose)
        assertEquals(reserved.reservation, say(q.state, "아니", no).state.reservation)
    }
}
