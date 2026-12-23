package io.github.mrp1xel.cubissimo

import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import java.io.File
import java.time.LocalDateTime

fun String.hex() = chunked(2).map { it.toInt(16).toByte() }.toByteArray()
fun inverse(move: String) = move.take(1) + mapOf("" to "'", "'" to "", "2" to "2")[move.drop(1)]
fun apply(state: String, moves: String) = moves.split(" ").fold(state, Cube::applyMove)

/** Mêmes scénarios que tests/test_chrono.py, avec les mêmes enregistrements du vrai cube. */
@RunWith(RobolectricTestRunner::class)
class LogicTest {
    @get:Rule val tmp = TemporaryFolder()
    private val shared = File("../../tests")
    private val old = apply(Cube.SOLVED, "D L2 B U' R F2 L D' B2 U R' F")      // état de redémarrage, loin de résolu
    private fun session() = Session(tmp.root) { 0.0 }.apply { setConnected(true) }
    private fun ready() = session().apply { onState(old, 0.0); onState(Cube.SOLVED, 0.0); calibrate() }
    private fun Session.scramble(moves: String = "R U F' L D' B"): List<String> {
        val list = moves.split(" ")
        list.forEach { onMove(it, 1.0) }
        return list.reversed().map(::inverse)
    }

    @Test fun `les trames du vrai cube concordent`() {
        var state: String? = null
        var moves = 0
        var checked = 0
        for (line in File(shared, "trace_reelle.txt").readLines()) {
            when (val m = Cube.parse(line.split(" ")[1].hex())) {
                is Cube.Moves -> m.moves.forEach { state = Cube.applyMove(state!!, it); moves++ }
                is Cube.State -> {
                    if (state != null) { assertEquals(state, m.state); checked++ }
                    state = m.state
                }
                else -> error("trame inattendue")
            }
        }
        assertEquals(5, moves)
        assertTrue(checked > 2)
    }

    @Test fun `les rotations forment les bons groupes`() {
        for ((moves, order) in mapOf("R U R' U'" to 6, "R U" to 105, "F" to 4, "B2" to 2, "L D L' D'" to 6)) {
            var state = apply(Cube.SOLVED, moves)
            var n = 1
            while (state != Cube.SOLVED) { state = apply(state, moves); n++ }
            assertEquals(moves, order, n)
        }
    }

    @Test fun `les trames abimees sont refusees`() {
        for (h in listOf("", "2a", "2a06010400360d0a", "2a06010c003d0d0a", "2a0601040035")) assertNull(h, Cube.parse(h.hex()))
        assertNull(Tracker.toPermOrNull(Cube.SOLVED.replaceRange(0, 1, "D").replaceRange(27, 28, "U")))
    }

    @Test fun `le chrono s'arrete au dernier mouvement`() {
        assertFalse(session().go(0.0))
        val s = ready()
        assertFalse(s.go(0.0))                  // déjà résolu
        val solution = s.scramble()
        assertTrue(s.go(100.0))
        solution.forEachIndexed { i, m -> assertTrue(s.running); s.onMove(m, 101.0 + i) }
        assertFalse(s.running)
        val solve = session().solves.single()   // relu depuis le fichier
        assertEquals(6.0, solve.time, 0.0)
        assertEquals(6, solve.moves)
        assertFalse(solve.approximate || solve.dropped || solve.manual)
    }

    @Test fun `une coupure sans redemarrage est rattrapee`() {
        val s = ready()
        val solution = s.scramble()
        s.go(100.0)
        s.setConnected(false)
        val state = solution.dropLast(1).fold(s.state!!, Cube::applyMove)
        s.setConnected(true)
        s.onState(state, 110.0)
        assertTrue(s.running)
        s.onMove(solution.last(), 112.0)
        assertEquals(12.0, s.last!!.time, 0.0)
        assertTrue(s.last!!.dropped && !s.last!!.approximate)
    }

    @Test fun `une fin pendant la coupure est approximative`() {
        val s = ready()
        s.scramble()
        s.go(100.0)
        s.setConnected(false)
        s.setConnected(true)
        s.onState(Cube.SOLVED, 120.0)
        assertTrue(s.last!!.approximate)
        assertEquals(20.0, s.last!!.time, 0.0)
    }

    @Test fun `l'arret manuel marche meme deconnecte`() {
        val s = ready()
        s.scramble()
        s.go(100.0)
        s.setConnected(false)
        s.finish(130.5)
        s.finish(140.0)
        assertEquals(30.5, s.solves.single().time, 0.0)
        assertTrue(s.last!!.manual && s.last!!.dropped)
        assertFalse(s.running || s.calibrated)
    }

    @Test fun `le cube perd un mouvement et recharge un vieil etat`() {
        val s = ready()
        val solution = s.scramble("R U F' L D' B R' U2 F D L' B' U R F' D")
        s.go(100.0)
        solution.take(4).forEach { s.onMove(it, 101.0) }
        s.setConnected(false)
        s.setConnected(true)                    // solution[4] est perdu
        s.onState(Cube.applyMove(old, solution[5]), 110.0)
        solution.drop(6).forEachIndexed { i, m -> assertTrue(s.running); s.onMove(m, 111.0 + i) }
        assertFalse(s.running)
        assertEquals(20.0, s.last!!.time, 0.0)
    }

    @Test fun `un redemarrage sur l'etat resolu n'arrete pas le chrono`() {
        val s = session().apply { onState(Cube.SOLVED, 0.0); calibrate() }
        s.scramble("R U F' L D' B R' U2 F D L' B'")
        s.go(100.0)
        s.setConnected(false)
        s.setConnected(true)
        s.onState(Cube.SOLVED, 110.0)
        assertTrue(s.running)
    }

    /** Une à quatre coupures, un mouvement perdu à chaque fois : la fin est vue au dernier mouvement, jamais avant. */
    @Test fun `la fin est retrouvee apres plusieurs coupures`() {
        repeat(20) { round ->
            val s = ready()
            val solution = s.scramble(Scramble.generate(80).joinToString(" "))
            s.go(100.0)
            var raw = old
            val cuts = 1 + round % 4
            val lost = List(cuts) { 14 * (it + 1) }
            var cube: String? = s.state         // ce que le cube croit être
            solution.forEachIndexed { i, m ->
                assertTrue("tour $round, mouvement $i", s.running)
                if (i in lost) {
                    s.setConnected(false)
                    s.setConnected(true)
                    cube = raw
                    s.onState(raw, 110.0)
                } else {
                    cube = Cube.applyMove(cube!!, m)
                    s.onMove(m, 110.0)
                }
            }
            assertFalse("tour $round", s.running)
            assertEquals(cuts, s.tracker.gaps)
        }
    }

    /** Rejoue une vraie partie à 8 redémarrages du cube (messages répétés n fois retirés). */
    @Test fun `la partie reelle avec huit coupures`() {
        for (boot in listOf(true, false)) {
            val s = session()
            if (!boot) { s.onState(old, 0.0); s.onState(Cube.SOLVED, 0.0) }
            var n = 0
            var k = 0
            for (line in File(shared, "partie_reelle.log").readLines()) {
                if ("fin manuelle" in line) break
                if ("scan" in line) s.setConnected(false)
                if ("ready" in line) { n++; k = 0; s.setConnected(true) }
                if (line.endsWith("GO")) assertTrue(s.go(0.0))
                Regex("reçu 1 : (.*)").find(line)?.let {
                    if (++k % n == 0) s.onMove(Regex("[URFDLB]'?").find(it.groupValues[1])!!.value, 1.0)
                }
                Regex("reçu 2 : (\\w+)").find(line)?.let {
                    s.onState(it.groupValues[1], 1.0)
                    if (n == 1 && it.groupValues[1] == Cube.SOLVED) s.calibrate()
                }
            }
            assertEquals(7, s.tracker.gaps)     // la 8e coupure n'est vue qu'après la fin
            assertTrue(s.running)
        }
    }

    @Test fun `beaucoup de coupures ne bloquent pas l'application`() {
        val s = ready()
        s.scramble(Scramble.generate(40).joinToString(" "))
        s.go(0.0)
        repeat(20) {
            s.setConnected(false)
            s.setConnected(true)
            s.onState(old, 1.0)
            Scramble.generate(12).forEach { s.onMove(it, 1.0) }
        }
        assertTrue(s.running)
        s.finish(5.0)
    }

    @Test fun `le melange se suit`() {
        repeat(200) {
            val moves = Scramble.generate()
            assertEquals(20, moves.size)
            moves.zipWithNext { a, b -> assertFalse(a[0] == b[0]) }
            moves.windowed(3).forEach { (a, b, c) -> assertFalse(a[0] == c[0] && Scramble.axis(a) == Scramble.axis(b)) }
        }
        val s = Scramble(listOf("R", "U2", "F'"))
        var state = Cube.SOLVED
        val seen = listOf("R", "U", "U", "L", "L'", "F'").map { state = Cube.applyMove(state, it); s.follow(state); s.done to s.off }
        assertEquals(listOf(1 to false, 1 to false, 2 to false, 2 to true, 2 to false, 3 to false), seen)
    }

    private fun solve(time: Double, penalty: String? = null, session: String? = null) =
        Solve("2026-12-23T15:00:00", time, 60, manual = true, dropped = true, penalty = penalty, session = session)

    @Test fun `l'export suit le format cub`() {
        val solves = listOf(solve(50.0, "+2"), solve(40.12, "DNF"), solve(45.0, session = "Entraînement"), solve(60.0), solve(55.0))
        val d = JSONObject(export(solves, "Aujourd'hui", LocalDateTime.of(2026, 12, 23, 15, 52, 4)))
        assertEquals("chrono-cube", d.getString("format"))
        assertEquals("2026-12-23T15:52:04", d.getString("exporte_le"))
        val summary = d.getJSONObject("resume")
        assertEquals(45.0, summary.getDouble("meilleur"), 0.0)
        assertEquals(55.67, summary.getDouble("moyenne_5"), 0.0)
        assertTrue(summary.isNull("moyenne_12"))
        val rows = d.getJSONArray("resolutions")
        assertEquals(52.0, rows.getJSONObject(0).getDouble("temps_final"), 0.0)
        assertEquals("DNF", rows.getJSONObject(1).get("temps_final"))
        assertEquals("Entraînement", rows.getJSONObject(2).getString("session"))
        assertTrue(rows.getJSONObject(3).isNull("session"))
        // Les noms de champs documentés dans docs/FORMAT-CUB.md.
        val sample = JSONObject(File("../../docs/FORMAT-CUB.md").readText().substringAfter("```json").substringBefore("```"))
        assertEquals(sample.keys().asSequence().toSet(), d.keys().asSequence().toSet())
        assertEquals(
            sample.getJSONArray("resolutions").getJSONObject(0).keys().asSequence().toSet(),
            rows.getJSONObject(0).keys().asSequence().toSet(),
        )
    }

    @Test fun `statistiques, penalites et fichier illisible`() {
        assertNull(best(emptyList()))
        assertNull(average(emptyList(), 5))
        File(tmp.root, "temps.json").writeText(JSONArray(listOf(10.0, 20.0, 30.0, 40.0, 99.0).map { solve(it).toJson() }).toString())
        val s = session()
        assertEquals(30.0, average(s.solves, 5)!!, 0.0)
        s.penalize(s.solves[0], "+2")
        assertEquals(12.0, best(s.solves)!!.value, 0.0)
        s.penalize(s.solves[0], "DNF")
        assertEquals(20.0, best(s.solves)!!.value, 0.0)
        s.penalize(s.solves[1], "DNF")
        assertEquals("DNF", fmt(average(s.solves, 5)))
        s.penalize(s.solves[0], "DNF")
        assertNull(session().solves[0].penalty)
        assertEquals(listOf("–", "9,50", "1:05,07"), listOf(null, 9.5, 65.07).map(::fmt))
        File(tmp.root, "temps.json").writeText("[{")
        assertTrue(session().solves.isEmpty())
        assertTrue(File(tmp.root, "temps.json.illisible").exists())
    }
}
