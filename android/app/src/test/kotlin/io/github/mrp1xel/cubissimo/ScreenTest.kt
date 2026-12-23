package io.github.mrp1xel.cubissimo

import android.graphics.Bitmap
import androidx.compose.material3.SnackbarHostState
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.ui.graphics.asAndroidBitmap
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.assertIsEnabled
import androidx.compose.ui.test.assertIsNotEnabled
import androidx.compose.ui.test.captureToImage
import androidx.compose.ui.test.isRoot
import androidx.compose.ui.test.junit4.v2.createComposeRule
import androidx.compose.ui.test.onFirst
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollTo
import org.json.JSONArray
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode
import java.io.File
import java.time.LocalDate

/** Utilise les vrais écrans avec un cube simulé. Avec -Dcaptures=dossier, y enregistre des images. */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(qualifiers = "w411dp-h891dp-xxhdpi")
class ScreenTest {
    @get:Rule val compose = createComposeRule()
    @get:Rule val tmp = TemporaryFolder()
    private lateinit var game: Game

    private fun open(dark: Boolean = false) {
        val times = listOf(61.2 to 88, 58.31 to 71, 55.4 to 69, 49.05 to 62, 52.8 to 66, 41.87 to 55, 47.3 to 61)
        val solves = times.map { (t, m) -> Solve("${LocalDate.now()}T10:00:00", t, m).toJson() }
        File(tmp.root, "temps.json").writeText(JSONArray(solves).toString())
        game = Game(tmp.root, ::now) {}
        compose.setContent {
            val ui by game.ui.collectAsState()
            CubissimoTheme(dark) { MainScreen(ui, dark, SnackbarHostState(), game, {}, {}, {}) }
        }
    }

    private fun event(vararg events: CubeEvent) = compose.runOnIdle { events.forEach(game::onEvent) }
    private fun turn(moves: String) = event(*moves.split(" ").map { CubeEvent.Move(it, now()) }.toTypedArray())
    private fun tap(text: String) = compose.onNodeWithText(text).performClick()
    private fun prepare() {
        event(CubeEvent.Status(LinkStatus.READY), CubeEvent.Battery(82), CubeEvent.State(Cube.applyMove(Cube.SOLVED, "R"), now()))
        compose.onNodeWithText("Mon cube est résolu").performScrollTo().performClick()
        event(CubeEvent.State(Cube.SOLVED, now()))
    }

    private fun shot(name: String) {
        val folder = System.getProperty("captures").orEmpty().ifEmpty { return }
        val image = compose.onAllNodes(isRoot()).onFirst().captureToImage().asAndroidBitmap()
        File(folder, "$name.png").outputStream().use { image.compress(Bitmap.CompressFormat.PNG, 100, it) }
    }

    @Test fun `une partie complete`() {
        open()
        shot("1_recherche")
        event(CubeEvent.Status(LinkStatus.PERMISSION))
        compose.onNodeWithText("Autoriser le Bluetooth").assertIsEnabled()
        prepare()
        compose.onNodeWithText("Démarrer").assertIsNotEnabled()
        compose.runOnIdle { game.scramble = Scramble("U R2 F L' D B2 U' R F' L D2 B' U R' F2 D' L B R2 U'".split(" ")) }
        turn("U R R F L' D")
        shot("2_melange")
        compose.mainClock.autoAdvance = false       // le chrono redessine sans arrêt : l'écran n'est jamais au repos
        tap("Démarrer")
        compose.mainClock.advanceTimeBy(100)
        assertTrue(game.session.running)
        compose.onNodeWithText("J'ai fini").assertIsDisplayed()
        compose.onNodeWithText("Temps").assertDoesNotExist()
        shot("3_chrono")
        "D' L F' R R".split(" ").forEach { game.onEvent(CubeEvent.Move(it, now())) }
        assertTrue(game.session.running)
        game.onEvent(CubeEvent.Move("U'", now()))
        compose.mainClock.advanceTimeBy(2_000)
        assertTrue(!game.session.running && "BRAVO" in game.ui.value.message)
        shot("4_record")
        compose.mainClock.autoAdvance = true
        compose.onNodeWithText("Démarrer").assertIsNotEnabled()
    }

    @Test fun `la liste des temps`() {
        open(dark = true)
        event(CubeEvent.Status(LinkStatus.READY), CubeEvent.Battery(19))
        tap("Temps")
        shot("5_temps")
        tap("+2")
        assertEquals("+2", game.session.solves.last().penalty)
        compose.onNodeWithContentDescription("Supprimer le temps 7").performClick()
        tap("Supprimer")
        assertEquals(6, compose.runOnIdle { game.session.solves.size })
        compose.runOnIdle { game.addSession("Soir") }
        compose.onNodeWithText("Aucun temps dans cette session").assertIsDisplayed()
        tap("Retirer cette session")
        tap("Retirer")
        assertEquals("Aujourd'hui", compose.runOnIdle { game.ui.value.times.view })
    }

    @Test fun `le patron en sombre`() {
        open(dark = true)
        prepare()
        turn("U R R")
        tap("Patron")
        shot("6_patron")
    }

    @Test fun `petit ecran et grands caracteres`() {
        RuntimeEnvironment.setQualifiers("w320dp-h533dp-xhdpi")
        RuntimeEnvironment.setFontScale(1.3f)
        open()
        prepare()
        turn("U")
        shot("7_petit")
        compose.onNodeWithText("Démarrer").assertIsDisplayed()
    }

    @Test fun `telephone a l'horizontale`() {
        RuntimeEnvironment.setQualifiers("w891dp-h411dp-land-xxhdpi")
        open()
        prepare()
        turn("U")
        shot("8_horizontal")
        compose.onNodeWithText("Démarrer").assertIsDisplayed()
        compose.onNodeWithText("Aujourd'hui").assertIsDisplayed()
    }
}
