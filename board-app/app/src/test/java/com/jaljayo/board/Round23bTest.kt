package com.jaljayo.board

import com.jaljayo.board.brain.AlarmItem
import com.jaljayo.board.brain.Angles
import com.jaljayo.board.brain.BedState
import com.jaljayo.board.brain.Brain
import com.jaljayo.board.brain.Hearing
import com.jaljayo.board.brain.Purpose
import com.jaljayo.board.brain.Spec
import com.jaljayo.board.brain.Turn
import com.jaljayo.board.model.Prompt
import com.jaljayo.board.model.PromptFormat
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.File
import java.time.LocalTime

/** 11/23 결정 둘째 묶음(규칙표 11-53~11-62, 보드 개선점 10·11·12·17·18·19·20) */
class Round23bTest {
    private val spec = Spec(File("src/main/assets/spec_v09.json").readText())
    private val brain = Brain { 1_800_000_000_000L }   // 한국 시간 2027년 1월 15일 금요일 오후 5시
    private fun run(s: BedState, heard: String, out: String): Turn {
        val r = spec.parse(Spec.upgrade(out)); assertTrue(out, r is Spec.Result.Ok)
        return brain.handleSafely(s, heard, (r as Spec.Result.Ok).cmd, out)
    }
    private fun said(t: Turn) = t.say.ifEmpty { t.state.after }
    private val partAns = { p: String -> "<maum_2>(type=part, value=$p)<maum_end>" }
    private val yes = "<maum_2>(type=yes, value=none)<maum_end>"
    private fun setOut(time: String, ampm: String = "none", type: String = "none", date: String = "none") =
        "<maum_1>(command=set, date=$date, ampm=$ampm, time=$time, time_type=absolute, type=$type, repeat=none, days=none, confirm=no)<maum_end>"

    // 1. 보드가 말하는 TV는 모두 "티비". 알아듣는 쪽은 그대로
    @Test fun tvIsSpokenAsTibi() {
        assertEquals("티비 자세로 바꿨어요", said(run(BedState(), "티비 자세로 바꿔 줘", "<maum_0>(command=call, purpose=tv, confirm=no)<maum_end>")))
        val q = run(BedState(angles = Angles(20.0, 5.0), target = Angles(20.0, 5.0)), "지금 자세 저장해", "<maum_0>(command=set_default, purpose=none, confirm=no)<maum_end>")
        assertEquals("어느 자세로 저장할까요? 독서, 티비, 휴식, 잠 중에 말해 주세요", q.say)
        assertEquals("티비 자세는 머리 30도, 다리 10도예요", run(BedState(), "티비 자세 몇 도야", "<maum_4>(command=tell_angles, part=none, purpose=tv)<maum_end>").say)
        assertEquals("티비 자세로", Brain.speakable("TV 자세로"))
        assertEquals("티비 자세로", Brain.speakable("티브이 자세로"))
        val warm = File("src/main/assets/tts_warm.txt").readText()
        for (w in listOf("TV", "티브이", "텔레비전")) assertFalse(w, warm.contains(w))
        assertTrue(warm.contains("독서, 티비, 휴식, 잠 중에 말해 주세요"))
        // 두뇌가 말하는 문장 글자(따옴표 안)에 TV·티브이·텔레비전이 없다(알아듣는 쪽 자세 이름 목록 줄은 뺌)
        val src = File("src/main/java/com/jaljayo/board/brain/Brain.kt").readLines().filter { "POSTURE_" !in it && "fun speakable" !in it && ".replace(\"TV\"" !in it && !it.trim().startsWith("//") }   // 읽기 전 바꾸는 줄(speakable)은 뺌
        val lits = src.flatMap { l -> Regex("\"([^\"]*)\"").findAll(l.substringBefore("//")).map { it.groupValues[1] } }
        assertTrue(lits.filter { "TV" in it && it != "TV" || "티브이" in it || "텔레비전" in it }.toString(),
            lits.none { ("TV" in it && it != "TV") || "티브이" in it || "텔레비전" in it })
        // 알아듣는 쪽은 그대로(받아쓴 TV는 티비로 읽고, 티브이·텔레비전도 tv)
        assertEquals("티비 자세로 바꿔 줘", Hearing.normalize("TV 자세로 바꿔 줘"))
        assertEquals(listOf("tv" to false), brain.postureMentions("텔레비전 자세로"))
        // 모델 입력의 앞 질문·앞 대답은 학습 글 표기(TV)로 맞춘다. 들은 말은 그대로
        val p = Prompt.build("티비 볼래", "어느 자세로 저장할까요? 독서, 티비, 휴식, 잠 중에 말해 주세요", "없음", PromptFormat.WITH_REPLY, "티비 자세로 바꿨어요")
        assertTrue(p, p.contains("[앞 질문] 어느 자세로 저장할까요? 독서, TV, 휴식, 잠") && p.contains("[앞 대답] TV 자세로 바꿨어요") && p.contains("[말] 티비 볼래"))
    }

    // 2. 없는 판: 따로 안내하고 부위를 다시 묻는다(adjust·reserve_adjust·tell_angles·부위 질문 뒤 unclear)
    @Test fun noSuchPanelNotice() {
        val mid = BedState(angles = Angles(30.0, 20.0), target = Angles(30.0, 20.0), lastDir = "down")
        val adj = "<maum_0>(command=adjust, part=none, direction=down, amount=none, amount_type=none, confirm=no)<maum_end>"
        for (h in listOf("좌판 내려", "복숭아뼈 쪽 내려 줘", "옆구리 쪽 내려", "엉치 내려", "골반 쪽 내려")) {
            val t = run(mid, h, adj)
            assertEquals(h, Brain.PANEL_UNKNOWN, t.say); assertEquals(h, "part", t.state.pending?.kind); assertEquals(h, mid.target, t.state.target)
        }
        // 부위를 답하면 그 부위를 움직인다
        val a = run(run(mid, "좌판 내려", adj).state, "다리", partAns("leg"))
        assertEquals(Angles(30.0, 10.0), a.state.target)
        // 허리는 머리(없는 판이 아님)
        val w = run(mid, "허리 쪽 내려", "<maum_0>(command=adjust, part=head, direction=down, amount=none, amount_type=none, confirm=no)<maum_end>")
        assertEquals(Angles(20.0, 20.0), w.state.target)
        // 없는 판 + 방향 없는 "더": 부위만 묻고 방향은 직전(내림)
        val more = run(mid, "좌판 좀 더", "<maum_0>(command=adjust, part=none, direction=same, amount=none, amount_type=none, confirm=no)<maum_end>")
        assertEquals(Brain.PANEL_UNKNOWN, more.say)
        assertEquals(Angles(20.0, 20.0), run(more.state, "머리", partAns("head")).state.target)
        // 조절 예약
        val r = run(mid, "삼십 분 뒤에 좌판 올려", "<maum_0>(command=reserve_adjust, date=none, ampm=none, time=00:30, time_type=relative, part=none, direction=up, amount=none, amount_type=none, confirm=no)<maum_end>")
        assertEquals(Brain.PANEL_UNKNOWN, r.say); assertNull(r.state.reservation)
        // 각도 묻기: 각도 대신 부위를 묻고, 답하면 그 부위 각도
        val ang = run(mid, "좌판 몇 도야", "<maum_4>(command=tell_angles, part=none, purpose=none)<maum_end>")
        assertEquals(Brain.PANEL_UNKNOWN, ang.say); assertEquals("part", ang.state.pending?.kind)
        assertEquals("지금 머리는 30도예요", run(ang.state, "머리요", partAns("head")).say)
        // 부위 질문 뒤 "좌판이요"(unclear)도 같은 안내로 다시 묻는다
        val ask = run(mid, "내려 줘", "<maum_0>(command=adjust, part=none, direction=down, amount=none, amount_type=none, confirm=no)<maum_end>").let {
            run(it.state.copy(lastPart = null), "내려 줘", "<maum_0>(command=adjust, part=none, direction=down, amount=none, amount_type=none, confirm=no)<maum_end>") }
        val q0 = run(mid.copy(lastPart = null), "내려 줘", "<maum_0>(command=adjust, part=none, direction=down, amount=none, amount_type=none, confirm=no)<maum_end>")
        assertEquals("part", q0.state.pending?.kind)
        val again = run(q0.state, "좌판이요", "<maum_2>(type=unclear, value=none)<maum_end>")
        assertEquals(Brain.PANEL_UNKNOWN, again.say); assertEquals("part", again.state.pending?.kind)
        assertEquals(Angles(30.0, 10.0), run(again.state, "다리", partAns("leg")).state.target)
        assertTrue(ask.say.isNotEmpty())
    }

    // 3. 시계 안내: 부를 때 하던 안내는 빼고, 시계를 잃은 상태에서 알람을 맞추거나 바꿀 때만
    @Test fun clockNoticeOnlyForAlarms() {
        val lost = BedState(timeValid = false)
        assertEquals("시계를 맞추려면 스마트폰 잘자요 앱과 한 번 연결해 주세요", run(lost, "아홉 시에 알람 맞춰", setOut("09:00", "pm")).say)
        assertEquals("머리를 10도 올렸어요", said(run(lost, "머리 올려", "<maum_0>(command=adjust, part=head, direction=up, amount=none, amount_type=none, confirm=no)<maum_end>")))
        val svc = File("src/main/java/com/jaljayo/board/BoardService.kt").readText()
        assertFalse(svc.contains("clockNoticeOnce"))
        assertTrue("화면 표시는 그대로", svc.contains("if (clockLost()) CLOCK_NOTICE else null"))
    }

    // 4. 날짜 없는 알람 시각은 오늘. 지났으면 내일로 넘기지 않고 안내
    @Test fun bareTimeIsToday() {
        val past = run(BedState(), "오전 일곱 시에 알람 맞춰", setOut("07:00", "am"))
        assertEquals(Brain.PAST_TIME, past.say); assertTrue(past.state.alarms.isEmpty())
        val ok = run(BedState(), "오후 일곱 시에 알람 맞춰", setOut("07:00", "pm"))
        val a = ok.state.alarms.single()
        assertEquals(LocalTime.of(19, 0), a.time); assertEquals(java.time.LocalDate.of(2027, 1, 15), a.onceDate)
        // 오전·오후를 되물은 뒤에도 같은 기준
        val ask = run(BedState(), "아홉 시에 알람 맞춰", setOut("09:00"))
        assertEquals("오후 아홉 시인가요?", ask.say)
        assertEquals(Brain.PAST_TIME, run(ask.state, "아니 오전", "<maum_2>(type=no, value=none)<maum_end>").say)
        assertEquals(LocalTime.of(21, 0), run(ask.state, "응", yes).state.alarms.single().time)
        val both = run(BedState(), "네 시에 알람 맞춰", setOut("04:00"))
        assertEquals(Brain.PAST_TIME, run(both.state, "응", yes).say)
        // 내일을 말했으면 내일
        assertEquals(java.time.LocalDate.of(2027, 1, 16), run(BedState(), "내일 오전 일곱 시", setOut("07:00", "am", date = "tomorrow")).state.alarms.single().onceDate)
    }

    // 5. 종류·난이도: 덧셈이 아니면 덧셈으로 바꾸며 난이도를, 이미 덧셈이면 난이도만. 난이도 말이 없으면 기존 질문
    @Test fun typeAndLevelWords() {
        val now = 1_800_000_000_000L
        fun one(type: String, level: Int = 1) = BedState(alarms = listOf(AlarmItem(1, LocalTime.of(21, 0), onceDate = java.time.LocalDate.of(2027, 1, 15), type = type, level = level)), lastAlarmId = 1, lastAlarmUntil = now + 10_000)
        val ct = "<maum_1>(command=change_type, target=none, target_ampm=none, target_days=none, date=none, type=question, scope=none, target_type=none, target_order=none, confirm=no)<maum_end>"
        val cl = { lv: String -> "<maum_1>(command=change_level, target=none, target_ampm=none, target_days=none, level=$lv, date=none, scope=none, target_type=none, target_order=none, context=alarm, confirm=no)<maum_end>" }
        for ((h, lv) in listOf("두자리 덧셈 알람으로 바꿔 줘" to 2, "두 자릿수 덧셈 알람으로" to 2, "한자리 덧셈 알람으로 바꿔" to 1, "쉬운 덧셈 알람으로 바꿔 줘" to 1, "어려운 문제 알람으로 바꿔 줘" to 2)) {
            for (ty in listOf("basic", "leave_bed", "continuous")) {
                val b = run(one(ty), h, ct).state.alarms.single()
                assertEquals("$h $ty", "question", b.type); assertEquals("$h $ty", lv, b.level)
            }
            val q = run(one("question", 3 - lv), h, ct).state.alarms.single()
            assertEquals(h, "question", q.type); assertEquals(h, lv, q.level)
        }
        // change_level("알람으로" 없음): 기본 알람이면 덧셈으로 바꾸며 난이도, 덧셈이면 난이도만
        val b = run(one("basic"), "덧셈 두 자리로 바꿔", cl("two"))
        assertEquals("question", b.state.alarms.single().type); assertEquals(2, b.state.alarms.single().level)
        assertEquals("오늘 오후 아홉 시 알람을 두 자리 문제를 풀어야 꺼지는 알람으로 바꿨어요", b.say)
        val i = run(one("continuous"), "덧셈 한자리로 해 줘", cl("one")).state.alarms.single()
        assertEquals("question", i.type); assertEquals(1, i.level)
        assertEquals(2, run(one("question"), "두 자릿수로 바꿔", cl("two")).state.alarms.single().level)
        assertEquals(2, run(one("question"), "어려운 걸로 바꿔", cl("none")).state.alarms.single().level)
        // 추가 낱말: 간단한·만만한 = 한 자리, 까다로운·머리 쓰는 = 두 자리
        for ((h, lv) in listOf("간단한 덧셈 알람으로" to 1, "만만한 문제 알람으로" to 1, "까다로운 문제 알람으로" to 2, "머리 쓰는 알람으로 바꿔" to 2))
            assertEquals(h, lv, run(one("basic"), h, ct).state.alarms.single().level)
        // up = 두 자리, down = 한 자리(두 단계뿐). 기본 알람이면 덧셈으로 바꾸며
        assertEquals(2, run(one("question", 1), "더 어렵게 해 줘", cl("up")).state.alarms.single().level)
        assertEquals(1, run(one("question", 2), "덜 어렵게", cl("down")).state.alarms.single().level)
        assertEquals("question" to 2, run(one("basic"), "문제 더 높여", cl("up")).state.alarms.single().let { it.type to it.level })
        assertEquals("이미 가장 어려운 두 자리 덧셈이에요", run(one("question", 2), "문제 더 높여", cl("up")).say)
        // 난이도 말이 없으면 기존 질문
        assertEquals("한 자리와 두 자리 중 어떤 덧셈으로 할까요?", run(one("question"), "덧셈 난이도 바꿔", cl("none")).say)
    }

    // 6. 계속 울리는 알람(continuous, 11-63): 버튼 있는 침대에서만. 기본 알람은 모든 침대에서 쉬며 울림(11-60 바로잡은 판)
    @Test fun continuousAlarm() {
        val btn = BedState(hasButton = true)
        val t = run(btn, "오후 아홉 시에 계속 울리는 알람 맞춰", setOut("09:00", "pm", "continuous"))
        assertEquals("continuous", t.state.alarms.single().type)
        assertEquals("오늘 오후 아홉 시, 계속 울리는 알람으로 맞췄어요", t.say)
        val no = run(BedState(), "오후 아홉 시에 계속 울리는 알람 맞춰", setOut("09:00", "pm", "continuous"))
        assertEquals(Brain.NO_BUTTON, no.say); assertTrue(no.state.alarms.isEmpty())
        assertEquals("오늘 오후 아홉 시, 기본 알람으로 맞췄어요", run(BedState(), "오후 아홉 시 알람", setOut("09:00", "pm")).say)
        assertFalse("계속 울리는 알람만 쉬지 않음", Brain.ringPauses("continuous"))
        for (ty in listOf("basic", "question", "leave_bed")) assertTrue(ty, Brain.ringPauses(ty))
        assertFalse(BedState().hasButton)
        // 침대 버튼 정보는 설정 파일에 남는다
        val f = File.createTempFile("bed", ".json"); f.delete()
        Store(f).save(BedState(hasButton = true))
        assertTrue(Store(f).load(BedState()).hasButton)
        f.delete()
        // 종류 바꾸기: 버튼 있는 침대만
        val a = listOf(AlarmItem(1, LocalTime.of(21, 0), onceDate = java.time.LocalDate.of(2027, 1, 15)))
        val ct = "<maum_1>(command=change_type, target=none, target_ampm=none, target_days=none, date=none, type=continuous, scope=none, target_type=none, target_order=none, confirm=no)<maum_end>"
        val c = run(btn.copy(alarms = a, lastAlarmId = 1), "계속 울리는 알람으로 바꿔", ct)
        assertEquals("continuous", c.state.alarms.single().type); assertTrue(c.say, c.say.endsWith("계속 울리는 알람으로 바꿨어요"))
        val n = run(BedState(alarms = a, lastAlarmId = 1), "계속 울리는 알람으로 바꿔", ct)
        assertEquals(Brain.NO_BUTTON, n.say); assertEquals("basic", n.state.alarms.single().type)
        // 계속 울리는 알람이 울리는 동안 말을 받지 않는다(보드 앱), 대답 문장에 간격 알람은 없다
        val svc = File("src/main/java/com/jaljayo/board/BoardService.kt").readText()
        assertTrue(svc.contains("if (state.ringing?.type == \"continuous\" && !typed)"))
        assertFalse(File("src/main/assets/tts_warm.txt").readText().contains("간격 알람"))
    }

    private fun ringing(type: String, q: Pair<Int, Int>? = null, hasButton: Boolean = false, sensorOk: Boolean = true): BedState {
        val a = AlarmItem(1, LocalTime.of(17, 0), onceDate = java.time.LocalDate.of(2027, 1, 15), type = type)
        return BedState(alarms = listOf(a), ringing = a, question = q, hasButton = hasButton, sensorOk = sensorOk, lastAlarmId = 1)
    }
    private val cancel = "<maum_2>(type=cancel, value=none)<maum_end>"
    private val off = "<maum_1>(command=off, target=none, target_ampm=none, target_days=none, date=none, target_type=none, target_order=none, confirm=no)<maum_end>"

    // 7. 울리는 중 "괜찮아·아니야·그냥 둬": 끄지 않고, 덧셈이면 문제를 다시 읽는다
    @Test fun ringingCancelKeepsAlarm() {
        val q = run(ringing("question", 3 to 4), "괜찮아", cancel)
        assertEquals("삼 더하기 사는 얼마예요?", q.say); assertTrue(q.state.ringing != null); assertEquals(3 to 4, q.state.question)
        for (ty in listOf("basic", "leave_bed", "continuous")) {
            val t = run(ringing(ty), "그냥 둬", cancel)
            assertEquals(ty, "", t.say); assertTrue(ty, t.state.ringing != null)
        }
    }

    // 8. 개선점 10·11·12·17
    @Test fun improvements10to17() {
        // 10: 저장값만 바꾸면 "저장했어요"
        val sv = run(BedState(), "독서 자세 삼십 이십으로 저장해", "<maum_0>(command=set_angles, purpose=read, head=30, leg=20, amount_type=target, confirm=no)<maum_end>")
        assertEquals("독서 자세를 머리 30도, 다리 20도로 저장했어요", sv.say); assertEquals(Angles(30.0, 20.0), sv.state.memory[Purpose.READ]); assertEquals(Angles(0.0, 0.0), sv.state.target)
        // 11: 되돌릴 곳이 평평한 자세면 그 이름을 말한다
        val moved = BedState(angles = Angles(30.0, 0.0), target = Angles(30.0, 0.0), undo = Angles(0.0, 0.0) to null)
        val undo = "<maum_0>(command=undo, confirm=no, part=none, destination=previous)<maum_end>"
        assertEquals("조절하기 전 평평한 자세로 돌아갔어요", said(run(moved, "되돌려", undo)))
        assertEquals("조절하기 전 자세로 돌아갔어요", said(run(moved.copy(undo = Angles(10.0, 0.0) to null), "되돌려", undo)))
        assertEquals("평평한 자세로 돌아갔어요", said(run(moved, "원래대로", "<maum_0>(command=undo, confirm=no, part=none, destination=saved)<maum_end>")))
        assertEquals("직전 평평한 자세로 돌릴까요?", run(moved, "불편해", "<maum_2>(type=bad, value=none)<maum_end>").say)
        val tm = run(moved.copy(lastMoveWasTarget = true), "방금 거 취소해", "<maum_0>(command=cancel_target_move, part=none, target_angle=none, target_purpose=none, confirm=no)<maum_end>")
        assertEquals("이동하기 전 평평한 자세로 돌아갔어요", said(tm))
        // 12: 전부 올려 = "끝까지 올렸어요"
        assertEquals("끝까지 올렸어요", said(run(BedState(), "전부 올려", "<maum_0>(command=adjust, part=both, direction=none, amount=max, amount_type=target, confirm=no)<maum_end>")))
        assertEquals("끝까지 올렸어요", said(brain.allUpDown(BedState(), "다 올려", null)!!))
        // 17: 울리는 중 "알람 꺼"는 종류별로 끄는 방법
        assertEquals("문제를 풀어야 꺼져요. 삼 더하기 사는 얼마예요?", run(ringing("question", 3 to 4), "알람 꺼", off).say)
        assertTrue(run(ringing("question"), "알람 꺼", off).say.startsWith("문제를 풀어야 꺼져요"))
        val lb = run(ringing("leave_bed"), "알람 꺼", off)
        assertEquals("침대에서 나오면 알람이 꺼져요", lb.say); assertTrue(lb.state.ringing != null)
        assertTrue(run(ringing("leave_bed", sensorOk = false), "알람 꺼", off).say.contains("침대 버튼을 길게 눌러야 꺼져요"))
        // 기본 알람은 버튼 있는 침대든 없는 침대든 말로 끄는 알람이라 끈다(11/23, 11-60 바로잡은 판)
        for (st in listOf(ringing("basic", hasButton = true), ringing("basic"))) {
            val t = run(st, "알람 꺼", off)
            assertNull(t.state.ringing); assertEquals("알람을 껐어요", t.say)
        }
    }

    // 9. 대답 직후 6초는 이름 없이 받는다(다시 말해 달라·묻는 말은 전처럼 8초)
    @Test fun followWindowAfterReply() {
        // 11/26: 이어 듣기 온/오프. 끄면(처음 값) 대답 뒤 창은 0, 켜면 6초(FOLLOW_MS_OLD)
        assertEquals(0L, BoardService.FOLLOW_MS); assertEquals(6_000L, BoardService.FOLLOW_MS_OLD)
        assertEquals(0L, BoardService.followMs("머리를 30도로 맞췄어요"))
        assertEquals(8_000L, BoardService.followMs("다시 한 번 말씀해 주세요"))
        assertEquals(8_000L, BoardService.followMs("올릴까요, 내릴까요?"))
        val svc = File("src/main/java/com/jaljayo/board/BoardService.kt").readText()
        assertFalse("11-11 대답 뒤 듣지 않기를 바꿈", svc.contains("대답 뒤에는 더 듣지 않는다"))
        assertTrue("다 움직인 뒤 결과를 말한 뒤에도(이어 듣기가 켜져 있으면) 연다", svc.contains("say(a) { if (followNow() > 0) openListen(followNow()) }"))
        assertFalse("6초 창도 끝나는 소리를 낸다", svc.contains("chimeOnClose = false"))
        assertTrue("앞 대답은 그대로 모델에 넘긴다", svc.contains("model.infer(text, asked, status, reply)"))
    }

    // 11/25: 받아쓰기가 "올려"를 "울려"로 적는다. 알람·시각 말이 없으면 올려로
    @Test fun ullyeoToOllyeo() {
        assertEquals("머리 올려", Hearing.normalize("머리 울려"))
        assertEquals("올려", Hearing.normalize("울려"))
        assertEquals("다리 좀 올릴까", Hearing.normalize("다리 좀 울릴까"))
        assertEquals("일곱 시에 울려 줘", Hearing.normalize("7시에 울려 줘"))
        assertEquals("알람 울려", Hearing.normalize("알람 울려"))
    }

    // 11/26: 묻던 게 없을 때 자세 이름만 말해도 바로 움직인다(모델이 대답 꼴로 내도)
    @Test fun barePurposeMovesNow() {
        val t = run(BedState(), "독서 자세", "<maum_2>(type=purpose, value=read)<maum_end>")
        assertEquals(Purpose.READ, t.state.purpose)
        assertTrue(t.state.pending == null)
    }

    // 11/26: 부위를 물은 뒤 부위 낱말이 없는 대답("어리")은 다시 묻는다
    @Test fun partAnswerNeedsPartWord() {
        val q = run(BedState(), "오도 올려", "<maum_0>(command=adjust, part=none, direction=up, amount=5, amount_type=delta, confirm=no)<maum_end>")
        assertEquals("어느 쪽을 맞출까요? 머리, 다리 중에 말해 주세요", q.say)
        val bad = run(q.state, "어리", "<maum_2>(type=part, value=leg)<maum_end>")
        assertEquals("머리인가요, 다리인가요?", bad.say)
        val ok = run(q.state, "머리", "<maum_2>(type=part, value=head)<maum_end>")
        assertEquals(5.0, ok.state.target.head, 0.0)
    }

    // 11/26: "다 내려" → "멈춰" → "다시 내려"는 10도가 아니라 멈추기 전 목표(0도)까지 이어 간다
    @Test fun resumeAfterStop() {
        val moving = BedState(angles = Angles(41.0, 27.0), target = Angles(0.0, 0.0), moveStart = Angles(60.0, 40.0))
        val stopped = brain.stopNow(moving, "").state.let { it.copy(angles = it.target) }
        assertEquals(0.0, stopped.resumeGoal!!.head, 0.0)
        val t = brain.resume(stopped, "다시 내려")!!
        assertEquals(0.0, t.state.target.head, 0.0); assertEquals(0.0, t.state.target.leg, 0.0)
        assertEquals("머리와 다리를 마저 내렸어요", said(t))
        assertEquals(0.0, brain.resume(stopped, "마저 머리 내려 줘")!!.state.target.head, 0.0)
        assertEquals(27.0, brain.resume(stopped, "마저 머리 내려 줘")!!.state.target.leg, 0.0)
        assertNull(brain.resume(stopped, "다시 올려"))          // 반대 방향은 지금처럼
        assertNull(brain.resume(stopped, "다시 십 도 내려"))    // 숫자를 말하면 지금처럼
        assertNull(brain.resume(stopped, "내려"))               // "다시·마저" 없이는 지금처럼
        assertNull(brain.resume(t.state, "다시 내려"))          // 이어 간 뒤에는 목표가 지워짐
    }

    // 11/26: 움직이는 중에 같은 목표를 다시 말하면 지금 대답하지 않고(다 움직인 뒤 한 번만) 목표도 그대로
    @Test fun sameTargetWhileMovingSaysOnce() {
        val moving = BedState(angles = Angles(30.0, 20.0), target = Angles(60.0, 40.0), after = "끝까지 올렸어요")
        val t = brain.allUpDown(moving, "다 올려", null)!!
        assertEquals("", t.say)
        assertEquals("끝까지 올렸어요", t.state.after)
        assertEquals(60.0, t.state.target.head, 0.0)
    }
}
