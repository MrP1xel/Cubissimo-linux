package io.github.mrp1xel.cubissimo

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.RowScope
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.FilterChip
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableDoubleStateOf
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.runtime.withFrameNanos
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextDecoration
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

private const val DIGITS = "tnum"       // chiffres de même largeur : le chrono ne tremble pas
private val ROUND = RoundedCornerShape(12.dp)

@Composable
fun MainScreen(
    ui: GameUi, dark: Boolean, snackbar: SnackbarHostState, game: Game,
    onFix: () -> Unit, onExport: () -> Unit, onJournal: () -> Unit,
) {
    var page by rememberSaveable { mutableIntStateOf(0) }
    var flat by rememberSaveable { mutableStateOf(false) }
    var naming by rememberSaveable { mutableStateOf(false) }
    var celebrated by rememberSaveable { mutableIntStateOf(0) }

    BoxWithConstraints(Modifier.fillMaxSize().background(colors.bg)) {
        val wide = maxWidth >= 700.dp           // tablette, ou téléphone à l'horizontale
        Scaffold(
            containerColor = colors.bg,
            topBar = { TopBar(ui, dark, game, onExport, onJournal) { naming = true } },
            bottomBar = {
                if (!wide && !ui.running) NavigationBar(containerColor = colors.bar) {
                    Tab(page == 0, R.drawable.ic_timer, "Chrono") { page = 0 }
                    Tab(page == 1, R.drawable.ic_list, "Temps") { page = 1 }
                }
            },
            snackbarHost = { SnackbarHost(snackbar) },
        ) { padding ->
            val inside = Modifier.padding(padding).fillMaxSize()
            when {
                wide -> Row(inside) {
                    TimerPage(ui, game, flat, { flat = it }, onFix, Modifier.weight(1.2f))
                    TimesPage(ui, game, { naming = true }, Modifier.weight(1f))
                }
                ui.running || page == 0 -> TimerPage(ui, game, flat, { flat = it }, onFix, inside)
                else -> TimesPage(ui, game, { naming = true }, inside)
            }
        }
        Fireworks(ui.fireworks, celebrated, { celebrated = it }, Modifier.fillMaxSize())
    }
    if (naming) SessionDialog({ naming = false }) { naming = false; page = 1; game.addSession(it) }
}

@Composable
private fun RowScope.Tab(selected: Boolean, icon: Int, text: String, onClick: () -> Unit) {
    NavigationBarItem(selected, onClick, icon = { Icon(painterResource(icon), null) }, label = { Text(text) })
}

@Composable
private fun TopBar(ui: GameUi, dark: Boolean, game: Game, onExport: () -> Unit, onJournal: () -> Unit, onSession: () -> Unit) {
    var menu by remember { mutableStateOf(false) }
    Column(Modifier.background(colors.bar)) {
        Row(
            Modifier.statusBarsPadding().fillMaxWidth().heightIn(min = 56.dp).padding(start = 14.dp, end = 4.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Image(painterResource(if (dark) R.drawable.logo_sombre else R.drawable.logo_clair), null, Modifier.size(32.dp))
            Text("Cubissimo", Modifier.padding(start = 10.dp), maxLines = 1, color = colors.text, fontSize = 18.sp, fontWeight = FontWeight.Bold)
            Column(Modifier.weight(1f).padding(start = 8.dp), horizontalAlignment = Alignment.End) {
                Text(
                    "● " + ui.status.label, color = if (ui.connected) colors.good else colors.dim,
                    fontSize = 13.sp, maxLines = 1, overflow = TextOverflow.Ellipsis,
                )
                ui.battery?.let { Text("Pile $it %", color = colors.dim, fontSize = 12.sp) }
            }
            Box {
                IconButton({ menu = true }) { Icon(painterResource(R.drawable.ic_more), "Menu", tint = colors.text) }
                DropdownMenu(menu, { menu = false }) {
                    @Composable
                    fun entry(text: String, enabled: Boolean = true, action: () -> Unit) =
                        DropdownMenuItem({ Text(text) }, { menu = false; action() }, enabled = enabled)
                    entry(if (dark) "Thème clair" else "Thème sombre") { game.setDark(!dark) }
                    entry("Nouvelle session", !ui.running, onSession)
                    entry("Exporter « ${ui.times.view} »", ui.times.count > 0 && !ui.running, onExport)
                    entry("Enregistrer le journal du cube", !ui.running, onJournal)
                }
            }
        }
        HorizontalDivider(color = colors.line)
    }
}

// --- Chrono ---

@Composable
private fun TimerPage(ui: GameUi, game: Game, flat: Boolean, onFlat: (Boolean) -> Unit, onFix: () -> Unit, modifier: Modifier) {
    BoxWithConstraints(modifier) {
        val screen = maxHeight
        Column(
            Modifier.fillMaxSize().verticalScroll(rememberScrollState()).heightIn(min = screen).padding(16.dp),
            Arrangement.spacedBy(12.dp, Alignment.CenterVertically), Alignment.CenterHorizontally,
        ) {
            val small = screen < 560.dp         // petit téléphone, ou à l'horizontale : le bouton doit rester visible
            if (!ui.running) ScrambleCard(ui.scramble, small)
            Chrono(ui, small)
            Text(
                ui.message, color = if (ui.ready) colors.good else colors.dim, fontSize = 15.sp,
                fontWeight = FontWeight.Bold, textAlign = TextAlign.Center,
            )
            if (ui.alert.isNotEmpty()) {
                Text(ui.alert, color = colors.bad, fontSize = 13.sp, fontWeight = FontWeight.Bold, textAlign = TextAlign.Center)
            }
            if (ui.running) RunningButtons(game) else IdleButtons(ui, game, onFix)
            CubeCard(ui.cube, flat, onFlat)
            if (!ui.running) Stats(ui.times)
        }
    }
}

@Composable
private fun ScrambleCard(steps: List<ScrambleStep>, small: Boolean) {
    val good = colors.good
    val lines = steps.chunked((steps.size + 1) / 2).map { half ->
        buildAnnotatedString {
            half.forEachIndexed { i, step ->
                if (i > 0) append("  ")
                val style = when (step.state) {
                    StepState.DONE -> SpanStyle(color = good)
                    StepState.NEXT -> SpanStyle(fontWeight = FontWeight.ExtraBold, textDecoration = TextDecoration.Underline)
                    StepState.TODO -> SpanStyle()
                }
                withStyle(style) { append(step.move) }
            }
        }
    }
    Card(Modifier.fillMaxWidth(), Alignment.CenterHorizontally) {
        for (line in lines) Text(line, color = colors.text, fontSize = if (small) 14.sp else 17.sp, textAlign = TextAlign.Center)
    }
}

@Composable
private fun Chrono(ui: GameUi, small: Boolean) {
    var seconds by remember(ui.startedAt, ui.elapsed) {
        mutableDoubleStateOf(ui.startedAt?.let { now() - it } ?: ui.elapsed)
    }
    LaunchedEffect(ui.startedAt) {
        val start = ui.startedAt ?: return@LaunchedEffect
        while (true) withFrameNanos { seconds = now() - start }
    }
    val size = when {
        small -> 60
        seconds >= 600 -> 68
        seconds >= 60 -> 80
        else -> 100
    }
    Text(
        fmt(seconds), Modifier.semantics { if (ui.running) contentDescription = "Chrono en marche" },
        color = if (ui.running) colors.accent else colors.text, maxLines = 1, softWrap = false,
        style = TextStyle(fontSize = size.sp, lineHeight = (size * 1.04).sp, fontWeight = FontWeight.ExtraBold, fontFeatureSettings = DIGITS),
    )
}

/** Boutons géants : on lâche le cube et on appuie sans viser. */
@Composable
private fun RunningButtons(game: Game) {
    Primary("J'ai fini", Modifier.fillMaxWidth().height(120.dp), size = 26) { game.onMain() }
    Secondary("Annuler", Modifier.heightIn(min = 48.dp)) { game.onCancel() }
}

@Composable
private fun IdleButtons(ui: GameUi, game: Game, onFix: () -> Unit) {
    val wide = Modifier.fillMaxWidth().height(60.dp)
    when (ui.status) {
        LinkStatus.PERMISSION -> Primary("Autoriser le Bluetooth", wide, onClick = onFix)
        LinkStatus.BLUETOOTH_OFF -> Primary("Activer le Bluetooth", wide, onClick = onFix)
        LinkStatus.LOCATION_OFF -> Primary("Activer la localisation", wide, onClick = onFix)
        else -> {
            // Tant que le cube n'a pas appris l'état résolu, c'est la première chose à faire.
            if (ui.connected && !ui.calibrated) {
                Primary("Mon cube est résolu", wide) { game.onSolved() }
            } else {
                Primary("Démarrer", wide, ui.canGo) { game.onMain() }
            }
        }
    }
    Row(Modifier.fillMaxWidth(), Arrangement.spacedBy(8.dp)) {
        Secondary("Nouveau mélange", Modifier.weight(1f)) { game.newScramble() }
        if (ui.connected && ui.calibrated) Secondary("Mon cube est résolu", Modifier.weight(1f)) { game.onSolved() }
    }
}

@Composable
private fun CubeCard(state: String?, flat: Boolean, onFlat: (Boolean) -> Unit) {
    Card(Modifier.fillMaxWidth(), Alignment.CenterHorizontally) {
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            FilterChip(!flat, { onFlat(false) }, { Text("Vue 3D") })
            FilterChip(flat, { onFlat(true) }, { Text("Patron") })
        }
        CubeView(state, flat, Modifier.fillMaxWidth().height(200.dp))
        Text("Blanc en haut, vert devant, rouge à droite", color = colors.dim, fontSize = 13.sp, textAlign = TextAlign.Center)
    }
}

// --- Temps ---

@Composable
private fun TimesPage(ui: GameUi, game: Game, onSession: () -> Unit, modifier: Modifier) {
    val times = ui.times
    var deleting by remember { mutableStateOf<TimeRow?>(null) }
    var removing by remember { mutableStateOf<String?>(null) }
    LazyColumn(modifier, contentPadding = PaddingValues(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        item {
            LazyRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                items(Game.FIXED + times.personal) { name ->
                    FilterChip(name == times.view, { game.show(name) }, { Text(name) }, enabled = !ui.running)
                }
                item { FilterChip(false, onSession, { Text("+ Session") }, enabled = !ui.running) }
            }
        }
        item { Stats(times) }
        item {
            Row(Modifier.fillMaxWidth(), Arrangement.spacedBy(8.dp)) {
                val enabled = times.count > 0 && !ui.running
                Secondary("+2", Modifier.weight(1f), enabled) { game.penalize("+2") }
                Secondary("DNF", Modifier.weight(1f), enabled) { game.penalize("DNF") }
            }
            Text(
                "Pour le dernier temps. +2 : ajoute 2 secondes, si une face est restée mal alignée. " +
                    "DNF : résolution non terminée. Réappuie pour annuler.",
                Modifier.padding(top = 6.dp), color = colors.dim, fontSize = 13.sp,
            )
        }
        if (times.rows.isEmpty()) {
            item {
                Text(
                    "Aucun temps dans cette session", Modifier.fillMaxWidth().padding(24.dp),
                    color = colors.dim, textAlign = TextAlign.Center,
                )
            }
        } else {
            item { Heading() }
            items(times.rows) { row -> Line(row, !ui.running) { deleting = row } }
        }
        if (times.view in times.personal) {
            item { TextButton({ removing = times.view }, enabled = !ui.running) { Text("Retirer cette session") } }
        }
    }
    deleting?.let { row ->
        Confirm("Supprimer ce temps ?", "${row.time}, le ${row.detail}", "Supprimer", { deleting = null }) { game.delete(row.solve) }
    }
    removing?.let { name ->
        Confirm("Retirer « $name » ?", "Ses temps restent dans « Tous les temps ».", "Retirer", { removing = null }) {
            game.removeSession(name)
        }
    }
}

@Composable
private fun Stats(times: TimesUi) {
    Column(Modifier.fillMaxWidth(), Arrangement.spacedBy(8.dp)) {
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            Stat(times.best, "MEILLEUR", times.best != "–")
            Stat(times.count.toString(), "RÉSOLUTIONS")
        }
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            Stat(times.average5, "MOYENNE DE 5")
            Stat(times.average12, "MOYENNE DE 12")
        }
    }
}

@Composable
private fun RowScope.Stat(value: String, name: String, record: Boolean = false) {
    Column(
        Modifier.weight(1f).clip(ROUND).background(if (record) colors.goodBg else colors.card)
            .border(if (record) 2.dp else 1.dp, if (record) colors.good else colors.line, ROUND).padding(10.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        Text(
            value, color = if (record) colors.good else colors.text, maxLines = 1,
            style = TextStyle(fontSize = 23.sp, fontWeight = FontWeight.ExtraBold, fontFeatureSettings = DIGITS),
        )
        Text(name, color = colors.dim, fontSize = 12.sp, fontWeight = FontWeight.Bold, textAlign = TextAlign.Center)
    }
}

@Composable
private fun Heading() {
    Row(Modifier.fillMaxWidth().padding(start = 12.dp, end = 48.dp)) {
        val style = TextStyle(color = colors.dim, fontSize = 12.sp, fontWeight = FontWeight.Bold)
        Text("TEMPS", Modifier.weight(1f), style = style)
        Text("MOUV.", Modifier.width(56.dp), style = style, textAlign = TextAlign.End)
        Text("MOUV./S", Modifier.width(66.dp), style = style, textAlign = TextAlign.End)
    }
}

@Composable
private fun Line(row: TimeRow, enabled: Boolean, onDelete: () -> Unit) {
    val color = if (row.record) colors.good else colors.text
    Row(
        Modifier.fillMaxWidth().clip(ROUND).background(if (row.record) colors.goodBg else colors.card)
            .border(1.dp, if (row.record) colors.good else colors.line, ROUND).padding(start = 12.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        val numbers = TextStyle(color = color, fontSize = 15.sp, fontFeatureSettings = DIGITS)
        Column(Modifier.weight(1f).padding(vertical = 8.dp)) {
            Text("#${row.number} · ${row.time}", style = numbers, fontWeight = FontWeight.Bold)
            if (row.record) Text("Meilleur temps", color = color, fontSize = 12.sp)
            Text(row.detail, color = colors.dim, fontSize = 12.sp)
        }
        Text(row.moves, Modifier.width(56.dp), style = numbers, textAlign = TextAlign.End)
        Text(row.speed, Modifier.width(66.dp), style = numbers, textAlign = TextAlign.End)
        IconButton(onDelete, enabled = enabled) {
            Icon(painterResource(R.drawable.ic_delete), "Supprimer le temps ${row.number}", tint = colors.dim)
        }
    }
}

// --- Éléments communs ---

@Composable
private fun Card(modifier: Modifier, alignment: Alignment.Horizontal, content: @Composable ColumnScope.() -> Unit) {
    Column(
        modifier.clip(ROUND).background(colors.card).border(1.dp, colors.line, ROUND).padding(12.dp),
        Arrangement.spacedBy(4.dp), alignment, content,
    )
}

@Composable
private fun Primary(text: String, modifier: Modifier, enabled: Boolean = true, size: Int = 18, onClick: () -> Unit) {
    val palette = ButtonDefaults.buttonColors(containerColor = colors.button, contentColor = Color.White)
    Button(onClick, modifier, enabled, ROUND, palette) { Text(text, fontSize = size.sp, fontWeight = FontWeight.Bold) }
}

@Composable
private fun Secondary(text: String, modifier: Modifier = Modifier, enabled: Boolean = true, onClick: () -> Unit) {
    val palette = ButtonDefaults.outlinedButtonColors(containerColor = colors.card, contentColor = colors.text)
    OutlinedButton(
        onClick, modifier.heightIn(min = 48.dp), enabled, ROUND, palette,
        border = BorderStroke(1.dp, colors.line), contentPadding = PaddingValues(8.dp),
    ) { Text(text, fontWeight = FontWeight.Bold, textAlign = TextAlign.Center) }
}

@Composable
private fun Confirm(title: String, text: String, action: String, onClose: () -> Unit, onConfirm: () -> Unit) {
    AlertDialog(
        onClose, { TextButton({ onClose(); onConfirm() }) { Text(action) } },
        dismissButton = { TextButton(onClose) { Text("Annuler") } }, title = { Text(title) }, text = { Text(text) },
    )
}

@Composable
private fun SessionDialog(onClose: () -> Unit, onCreate: (String) -> Unit) {
    var name by rememberSaveable { mutableStateOf("") }
    AlertDialog(
        onClose, { TextButton({ onCreate(name) }, enabled = name.isNotBlank()) { Text("Créer") } },
        dismissButton = { TextButton(onClose) { Text("Annuler") } },
        title = { Text("Nouvelle session") },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
                Text("Les prochains temps y seront rangés.")
                OutlinedTextField(name, { name = it }, placeholder = { Text("Entraînement du soir") }, singleLine = true)
            }
        },
    )
}
