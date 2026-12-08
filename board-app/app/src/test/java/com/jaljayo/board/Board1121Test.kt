package com.jaljayo.board

import com.jaljayo.board.brain.Angles
import com.jaljayo.board.brain.BedState
import com.jaljayo.board.brain.Brain
import com.jaljayo.board.brain.Spec
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.File

// 11/21 결정: 침대에 없는 판(좌판·가운데 판·엉덩이 쪽)을 말하면 움직이지 않고 머리·다리 중 어느 쪽인지 묻는다
class Board1121Test {
    private val spec = Spec(File("src/main/assets/spec_v09.json").readText())
    private val brain = Brain { 0L }
    private val mid = BedState(angles = Angles(30.0, 20.0), target = Angles(30.0, 20.0))
    private fun cmd(o: String) = spec.parse(Spec.upgrade(o)).let { assertTrue("$o -> $it", it is Spec.Result.Ok); (it as Spec.Result.Ok).cmd }

    @Test fun seatPanelAsksPart() {
        val o = "<maum_0>(command=adjust, part=head, direction=down, amount=none, amount_type=none, confirm=no)<maum_end>"
        for (h in listOf("좌판 내려", "좌판 좀 올려 줘", "가운데 판 내려", "가운데판 올려", "엉덩이 쪽 올려 줘", "엉덩이 부분 내려")) {
            val t = brain.handleSafely(mid, h, cmd(o), o)
            assertEquals(h, Brain.PANEL_UNKNOWN, t.say)   // 11/23(11-57): 없는 판은 따로 안내
            assertEquals(h, "part", t.state.pending?.kind)
            assertEquals(h, mid.target, t.state.target)
        }
    }

    @Test fun answerAfterAskMovesThatPart() {
        val o = "<maum_0>(command=adjust, part=head, direction=down, amount=none, amount_type=none, confirm=no)<maum_end>"
        val asked = brain.handleSafely(mid, "좌판 내려", cmd(o), o)
        val a = "<maum_2>(type=part, value=leg)<maum_end>"
        val t = brain.handleSafely(asked.state, "다리", cmd(a), a)
        assertEquals(30.0, t.state.target.head, 0.01)
        assertTrue(t.state.target.leg < 20.0)
    }

    @Test fun knownPartNotCaught() {
        for (h in listOf("엉덩이가 배기니까 등받이 살짝 내려 줘요", "엉덩이 쪽 말고 다리 내려", "좌판 말고 머리 올려", "등판 내려", "하판 올려"))
            assertFalse(h, Brain.noSuchPanel(h))
    }
}
