package io.github.mrp1xel.cubissimo

import org.json.JSONArray
import org.json.JSONException
import org.json.JSONObject
import java.io.File
import java.time.LocalDateTime
import java.time.temporal.ChronoUnit
import kotlin.math.roundToLong

data class Solve(
    val date: String,
    val time: Double,
    val moves: Int,
    val approximate: Boolean = false,
    val manual: Boolean = false,
    val dropped: Boolean = false,
    val session: String? = null,
    val penalty: String? = null,
) {
    /** Temps retenu, pénalité comprise ; infini pour un DNF. */
    val value
        get() = when (penalty) {
            "DNF" -> Double.POSITIVE_INFINITY
            "+2" -> time + 2
            else -> time
        }

    /** Mêmes champs que temps.json sous Linux. */
    fun toJson(): JSONObject = JSONObject()
        .put("date", date).put("temps", time).put("mouvements", moves)
        .put("approximatif", approximate).put("manuel", manual).put("coupure", dropped)
        .apply {
            session?.let { put("session", it) }
            penalty?.let { put("penalite", it) }
        }

    companion object {
        fun fromJson(o: JSONObject) = Solve(
            o.getString("date"), o.getDouble("temps"), o.getInt("mouvements"),
            o.optBoolean("approximatif"), o.optBoolean("manuel"), o.optBoolean("coupure"),
            if (o.has("session")) o.getString("session") else null,
            if (o.has("penalite")) o.getString("penalite") else null,
        )
    }
}

/** Remplace le fichier d'un seul coup : une fermeture brutale ne peut pas le laisser à moitié écrit. */
fun File.replaceText(text: String) {
    parentFile?.mkdirs()
    val tmp = File(path + ".tmp")
    tmp.writeText(text)
    check(tmp.renameTo(this)) { "écriture impossible : $name" }
}

/** Lit un fichier JSON ; s'il est illisible, il est mis de côté au lieu d'empêcher l'application de s'ouvrir. */
fun <T> File.readJson(default: T, read: (String) -> T): T {
    if (!exists()) return default
    return try {
        read(readText())
    } catch (_: JSONException) {
        renameTo(File("$path.illisible"))
        default
    }
}

/** Logique du chrono, indépendante du Bluetooth et de l'interface (équivalent de src/session.py). Temps en secondes. */
class Session(folder: File, private val clock: () -> Double) {
    private val file = File(folder, "temps.json")
    val tracker = Tracker()
    private var known = false                   // l'état du cube a été lu au moins une fois
    var connected = false
        private set
    var calibrated = false                      // l'utilisateur a confirmé « mon cube est résolu »
        private set
    var started: Double? = null                 // instant du départ
        private set
    var moves = 0
        private set
    var dropped = false                         // une coupure a eu lieu pendant la résolution
        private set
    var elapsed = 0.0
        private set
    var last: Solve? = null                     // dernier résultat enregistré
        private set
    var name: String? = null                    // session personnelle où ranger les prochains temps
    var solves: List<Solve> = file.readJson(emptyList()) { text ->
        val array = JSONArray(text)
        List(array.length()) { Solve.fromJson(array.getJSONObject(it)) }
    }
        private set

    val state get() = if (known) tracker.state else null
    val running get() = started != null
    val canGo get() = connected && calibrated && !running && known && !tracker.solved()

    /** Le cube vient de confirmer sa remise à zéro : il est résolu. */
    fun calibrate() {
        tracker.calibrate(Tracker.IDENTITY)
        calibrated = true
    }

    fun go(now: Double = clock()): Boolean {
        if (!canGo) return false
        started = now
        moves = 0
        dropped = false
        last = null
        return true
    }

    fun cancel() {
        started = null
        elapsed = 0.0
    }

    fun clearResult() {
        elapsed = 0.0
        last = null
    }

    fun setConnected(value: Boolean) {
        if (running && !value) dropped = true
        if (!value) tracker.disconnected()
        connected = value
    }

    fun onMove(move: String, now: Double) {
        if (!known) return
        tracker.move(move)
        if (running) {
            moves++
            check(now, exact = true)
        }
    }

    /** Rattrape les mouvements manqués ; le suivi décide si l'état annoncé est crédible. */
    fun onState(state: String, now: Double) {
        tracker.read(state)
        known = true
        check(now, exact = false)
    }

    private fun check(now: Double, exact: Boolean) {
        // Résolu vu par relecture et non par un mouvement : le vrai temps est un peu plus court.
        if (running && tracker.solved()) record(now, approximate = !exact)
    }

    /** Arrêt manuel : le joueur affirme que le cube est résolu, même si le cube s'est perdu. */
    fun finish(now: Double = clock()) {
        if (!running) return
        calibrated = false                      // l'état du cube est à réapprendre
        record(now, manual = true)
    }

    private fun record(now: Double, approximate: Boolean = false, manual: Boolean = false) {
        elapsed = ((now - started!!) * 100 + 1e-6).toLong() / 100.0     // au centième, comme à l'écran
        started = null
        val date = LocalDateTime.now().truncatedTo(ChronoUnit.SECONDS).format(DATE)
        val solve = Solve(date, elapsed, moves, approximate, manual, dropped, name)
        last = solve
        solves = solves + solve
        save()
    }

    fun delete(solve: Solve) {
        solves = solves.filter { it !== solve }
        save()
    }

    /** Pose « +2 » ou « DNF », ou retire la pénalité si elle y est déjà. */
    fun penalize(solve: Solve, penalty: String) {
        val changed = solve.copy(penalty = penalty.takeIf { it != solve.penalty })
        solves = solves.map { if (it === solve) changed else it }
        if (last === solve) last = changed
        save()
    }

    private fun save() {
        file.replaceText(JSONArray(solves.map { it.toJson() }).toString(1))
    }

    companion object {
        val DATE: java.time.format.DateTimeFormatter =
            java.time.format.DateTimeFormatter.ofPattern("yyyy-MM-dd'T'HH:mm:ss")
    }
}

fun best(solves: List<Solve>): Solve? = solves.minByOrNull { it.value }?.takeIf { it.value.isFinite() }

/** Moyenne façon WCA : sans le meilleur ni le pire des n derniers temps. */
fun average(solves: List<Solve>, n: Int): Double? {
    if (solves.size < n) return null
    return solves.takeLast(n).map { it.value }.sorted().subList(1, n - 1).sum() / (n - 2)
}

/** Contenu d'un fichier .cub : du JSON, décrit dans docs/FORMAT-CUB.md. */
fun export(solves: List<Solve>, name: String, now: LocalDateTime = LocalDateTime.now()): String {
    fun plain(seconds: Double?): Any = when {   // le JSON ne connaît pas l'infini
        seconds == null -> JSONObject.NULL
        seconds.isInfinite() -> "DNF"
        else -> (seconds * 100).roundToLong() / 100.0
    }
    val list = solves.mapIndexed { i, s ->
        JSONObject().put("numero", i + 1).put("date", s.date).put("temps", s.time)
            .put("penalite", s.penalty ?: JSONObject.NULL).put("temps_final", plain(s.value))
            .put("mouvements", s.moves).put("mouvements_incomplets", s.dropped)
            .put("temps_approximatif", s.approximate).put("arret_manuel", s.manual)
            .put("session", s.session ?: JSONObject.NULL)
    }
    val summary = JSONObject().put("resolutions", solves.size).put("meilleur", plain(best(solves)?.value))
        .put("moyenne_5", plain(average(solves, 5))).put("moyenne_12", plain(average(solves, 12)))
    return JSONObject().put("format", "chrono-cube").put("version", 1)
        .put("exporte_le", now.format(Session.DATE)).put("liste", name)
        .put("resume", summary).put("resolutions", JSONArray(list)).toString(2) + "\n"
}

fun fmt(seconds: Double?): String {
    if (seconds == null) return "–"
    if (seconds.isInfinite()) return "DNF"
    val cents = (seconds * 100 + 1e-6).toLong()
    val minutes = cents / 6000
    val rest = cents % 6000
    val hundredths = (rest % 100).toString().padStart(2, '0')
    val whole = (rest / 100).toString()
    return if (minutes > 0) "$minutes:${whole.padStart(2, '0')},$hundredths" else "$whole,$hundredths"
}
