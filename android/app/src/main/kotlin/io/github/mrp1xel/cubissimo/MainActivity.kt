package io.github.mrp1xel.cubissimo

import android.app.Application
import android.net.Uri
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.viewModels
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.io.IOException

private const val BACKGROUND = 60_000L      // délai avant de libérer le cube quand l'application n'est plus à l'écran

/** Garde la partie et la liaison en vie quand l'écran tourne. */
class CubissimoModel(private val app: Application) : AndroidViewModel(app) {
    private val main = Handler(Looper.getMainLooper())
    private val journal = Journal(app.filesDir)
    private var link: CubeLink? = null
    val game = Game(app.filesDir, ::now) { link?.resetSolved() }

    fun start() {
        main.removeCallbacks(release)
        if (link == null) {
            lateinit var created: CubeLink
            created = CubeLink(app, journal::write) { event ->
                main.post { if (link === created) game.onEvent(event) }
            }
            link = created
        }
        game.onResume()
    }

    fun stop() {
        main.postDelayed(release, BACKGROUND)
    }

    private val release = Runnable {
        link?.close()
        link = null
        game.onEvent(CubeEvent.Status(LinkStatus.SCAN))
    }

    override fun onCleared() {
        main.removeCallbacks(release)
        link?.close()
        link = null
    }

    fun journalText() = journal.read()

    /** Écrit dans le fichier choisi par l'utilisateur, puis rend le message à afficher. */
    fun save(uri: Uri, text: String, success: String, done: (String) -> Unit) {
        viewModelScope.launch {
            val written = withContext(Dispatchers.IO) {
                try {
                    val stream = app.contentResolver.openOutputStream(uri, "wt") ?: throw IOException("fichier inaccessible")
                    stream.use { it.write(text.toByteArray()) }
                    true
                } catch (e: Exception) {        // selon l'emplacement choisi : IOException, SecurityException…
                    journal.write("enregistrement : $e")
                    false
                }
            }
            done(if (written) success else "Enregistrement impossible à cet endroit")
        }
    }
}

class MainActivity : ComponentActivity() {
    private val model: CubissimoModel by viewModels()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        setContent { CubissimoApp(model) }
    }

    override fun onStart() {
        super.onStart()
        model.start()
    }

    override fun onStop() {
        super.onStop()
        model.stop()
    }
}
