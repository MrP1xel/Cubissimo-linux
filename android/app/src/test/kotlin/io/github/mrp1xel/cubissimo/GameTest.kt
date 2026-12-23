package io.github.mrp1xel.cubissimo

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner

/** Le parcours complet d'une partie, avec un cube simulé (équivalent de tests/test_interface.py). */
@RunWith(RobolectricTestRunner::class)
class GameTest {
    @get:Rule val tmp = TemporaryFolder()
    private var time = 0.0
    private var resets = 0
    private val game by lazy { Game(tmp.root, { time }) { resets++ } }
    private val ui get() = game.ui.value

    private fun status(s: LinkStatus) = game.onEvent(CubeEvent.Status(s))
    private fun state(s: String) = game.onEvent(CubeEvent.State(s, time))
    private fun turn(moves: String) = moves.split(" ").forEach { game.onEvent(CubeEvent.Move(it, time)) }
    private fun prepare() {
        status(LinkStatus.READY)
        state(Cube.applyMove(Cube.SOLVED, "R"))
        game.onSolved()
        state(Cube.SOLVED)
    }
    private fun play(seconds: Double) {
        turn("R")
        game.onMain()
        time += seconds
        turn("R'")
    }

    @Test fun `le cube doit d'abord etre declare resolu`() {
        game.onMain()
        assertFalse(ui.running)
        status(LinkStatus.READY)
        state(Cube.applyMove(Cube.SOLVED, "R"))
        assertFalse(ui.canGo)
        game.onSolved()
        assertEquals(1, resets)
        assertFalse(ui.calibrated)
        state(Cube.SOLVED)
        assertTrue(ui.calibrated)
        assertFalse(ui.canGo)                   // déjà résolu
        game.scramble = Scramble("U R2 F L' D".split(" "))
        turn("U R R")
        assertEquals(listOf(StepState.DONE, StepState.DONE, StepState.NEXT, StepState.TODO, StepState.TODO), ui.scramble.map { it.state })
        assertTrue(ui.canGo)
    }

    @Test fun `une coupure pendant la remise a zero la relance`() {
        prepare()
        turn("R U")
        game.onMain()
        turn("U'")
        status(LinkStatus.SCAN)
        time = 30.0
        game.onMain()                           // « J'ai fini », cube déconnecté
        assertEquals(1, ui.times.count)
        assertEquals("1+", ui.times.rows[0].moves)
        assertEquals(1, resets)
        status(LinkStatus.READY)
        assertEquals(2, resets)
        status(LinkStatus.SCAN)                 // coupe avant la confirmation
        status(LinkStatus.READY)
        assertEquals(3, resets)
        state(Cube.SOLVED)
        assertTrue(ui.calibrated)
    }

    @Test fun `seul un temps battu declenche le feu d'artifice`() {
        prepare()
        play(50.0)
        assertEquals("50,00", ui.times.best)
        assertEquals(0, ui.fireworks)
        play(60.0)
        assertEquals(0, ui.fireworks)
        play(40.0)
        assertTrue(ui.fireworks > 0)
        assertTrue("BRAVO" in ui.message)
        assertTrue(ui.times.rows[0].record)
        turn("R")
        game.onMain()
        assertEquals(0, ui.fireworks)
        game.onCancel()
        assertEquals(3, ui.times.count)
    }

    @Test fun `sessions, penalites et reglages`() {
        prepare()
        play(50.0)
        game.penalize("+2")
        assertEquals("52,00 (+2)", ui.times.rows[0].time)
        game.penalize("+2")
        game.addSession("  Soir ")
        assertEquals(0, ui.times.count)
        play(20.0)
        assertEquals(1, ui.times.count)
        game.show("Tous les temps")
        assertEquals(2, ui.times.count)
        play(30.0)
        assertEquals("Aujourd'hui", ui.times.view)
        assertTrue(game.exportName().startsWith("cubissimo-aujourd-hui-"))
        assertNull(game.dark.value)
        game.setDark(true)
        val again = Game(tmp.root, { time }) {}
        assertEquals(true, again.dark.value)
        assertEquals(listOf("Soir"), again.ui.value.times.personal)
        assertEquals(3, again.ui.value.times.count)
        again.removeSession("Soir")
        assertEquals(3, again.session.solves.size)
        again.delete(again.session.solves[0])
        assertEquals(2, again.ui.value.times.count)
    }

    @Test fun `une lecture impossible est ignoree`() {
        prepare()
        state(Cube.SOLVED.replaceRange(0, 1, "D").replaceRange(27, 28, "U"))
        assertEquals(Cube.SOLVED, ui.cube)
    }
}
