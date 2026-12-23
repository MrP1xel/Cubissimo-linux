package io.github.mrp1xel.cubissimo

import android.app.Activity
import android.bluetooth.BluetoothAdapter
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.provider.Settings.ACTION_APPLICATION_DETAILS_SETTINGS
import android.provider.Settings.ACTION_LOCATION_SOURCE_SETTINGS
import android.view.WindowManager
import androidx.activity.compose.LocalActivity
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts.CreateDocument
import androidx.activity.result.contract.ActivityResultContracts.RequestMultiplePermissions
import androidx.activity.result.contract.ActivityResultContracts.StartActivityForResult
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.SnackbarHostState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.platform.LocalContext
import androidx.core.view.WindowCompat
import kotlinx.coroutines.launch

/** Relie l'interface au téléphone : autorisations, réglages, enregistrement de fichiers, écran allumé. */
@Composable
fun CubissimoApp(model: CubissimoModel) {
    val game = model.game
    val ui by game.ui.collectAsState()
    val chosen by game.dark.collectAsState()
    val dark = chosen ?: isSystemInDarkTheme()
    val context = LocalContext.current
    val activity = LocalActivity.current
    val snackbar = remember { SnackbarHostState() }
    val scope = rememberCoroutineScope()
    val tell = { text: String -> scope.launch { snackbar.showSnackbar(text) }; Unit }

    // Si Android n'affiche plus la demande après un refus, il ne reste que les réglages du téléphone.
    val permissions = rememberLauncherForActivityResult(RequestMultiplePermissions()) { answers ->
        val blocked = answers.any { (name, granted) -> !granted && activity?.shouldShowRequestPermissionRationale(name) == false }
        if (blocked) tell("Autorise Cubissimo dans les réglages du téléphone")
    }
    var asked by rememberSaveable { mutableStateOf(false) }
    LaunchedEffect(Unit) {
        if (!asked && !context.hasPermissions()) {
            asked = true
            permissions.launch(PERMISSIONS)
        }
    }
    val enable = rememberLauncherForActivityResult(StartActivityForResult()) {}
    val fix = {
        when (ui.status) {
            LinkStatus.PERMISSION ->
                if (activity != null && PERMISSIONS.any(activity::shouldShowRequestPermissionRationale)) {
                    permissions.launch(PERMISSIONS)
                } else {
                    context.open(Intent(ACTION_APPLICATION_DETAILS_SETTINGS, Uri.fromParts("package", context.packageName, null)))
                }
            LinkStatus.BLUETOOTH_OFF -> enable.launch(Intent(BluetoothAdapter.ACTION_REQUEST_ENABLE))
            LinkStatus.LOCATION_OFF -> context.open(Intent(ACTION_LOCATION_SOURCE_SETTINGS))
            else -> Unit
        }
    }

    // Type générique : avec « application/json », Android ajouterait .json au nom.
    val export = rememberLauncherForActivityResult(CreateDocument("application/octet-stream")) { uri ->
        if (uri != null) model.save(uri, game.exportText(), "${ui.times.count} temps exportés", tell)
    }
    val journal = rememberLauncherForActivityResult(CreateDocument("text/plain")) { uri ->
        if (uri != null) model.save(uri, model.journalText(), "Journal enregistré", tell)
    }

    // On regarde le cube, pas l'écran : il ne doit pas s'éteindre pendant une partie.
    val awake = ui.running || ui.connected && ui.calibrated
    DisposableEffect(awake) {
        val flag = WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON
        if (awake) activity?.window?.addFlags(flag) else activity?.window?.clearFlags(flag)
        onDispose { }
    }
    LaunchedEffect(dark, activity) { activity?.let { systemBars(it, dark) } }

    CubissimoTheme(dark) {
        MainScreen(
            ui = ui, dark = dark, snackbar = snackbar, game = game, onFix = fix,
            onExport = { export.launch(game.exportName()) },
            onJournal = { journal.launch("cubissimo-journal.txt") },
        )
    }
}

private fun Context.open(intent: Intent) = startActivity(intent)

private fun systemBars(activity: Activity, dark: Boolean) {
    val controller = WindowCompat.getInsetsController(activity.window, activity.window.decorView)
    controller.isAppearanceLightStatusBars = !dark
    controller.isAppearanceLightNavigationBars = !dark
}
