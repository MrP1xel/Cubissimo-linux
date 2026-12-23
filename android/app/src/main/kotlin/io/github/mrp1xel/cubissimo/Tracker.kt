package io.github.mrp1xel.cubissimo

import java.util.Random

/** Un état est une permutation p : la facette vue en i est celle qui se trouve en p[ i ] sur un cube résolu. */
typealias Perm = ByteArray

/**
 * Suivi de l'état réel du cube malgré les coupures (équivalent de src/tracker.py).
 *
 * Quand le cube perd son alimentation, il redémarre avec un vieil état mémorisé, puis compte correctement.
 * Son état absolu est donc faux après une coupure, mais les différences entre deux lectures restent justes.
 * S'il manque peu de mouvements entre deux morceaux connus, on les déduit : voir docs/PROTOCOLE.md.
 */
class Tracker {
    private var lastRaw: Perm? = null           // dernier état annoncé par le cube, mouvements compris
    private var boot: Perm? = null              // état que le cube recharge quand il redémarre
    private var restarts = listOf<Perm>()       // états déjà lus après un redémarrage, proches les uns des autres
    private var fresh = true                    // la prochaine lecture est la première d'une connexion

    private val closed = mutableListOf<Perm>()  // morceaux connus, séparés par des trous
    private var anchor: Perm? = null            // état annoncé au début du morceau en cours
    private var prefix = IDENTITY               // mouvements du morceau en cours antérieurs à anchor
    private var current = IDENTITY
    private var count = 0
    private var left: Hashes? = null
    private var right = ByteArray(0)            // une facette par pièce : KEY.size octets par ligne

    val gaps get() = closed.size

    /** raw = état annoncé par le cube alors qu'il est réellement résolu. */
    fun calibrate(raw: Perm) {
        closed.clear()
        anchor = raw
        prefix = IDENTITY
        current = IDENTITY
        count = 0
        left = null
        right = ByteArray(0)
        lastRaw = raw
    }

    fun disconnected() {
        fresh = true
    }

    fun move(name: String) {
        val raw = lastRaw
        if (fresh || raw == null) return        // l'état lu juste après la connexion inclura ce mouvement
        val m = MOVES.getValue(name)
        lastRaw = mul(raw, m)
        current = mul(current, m)
        count++
    }

    fun read(state: String) {
        val raw = toPerm(state)
        val last = lastRaw
        if (anchor == null || last == null) {   // jamais calibré : on croit le cube
            calibrate(IDENTITY)
            boot = raw
        } else if (fresh && !raw.contentEquals(last) &&
            ((listOfNotNull(boot) + restarts).any { near(it, raw) } || !near(last, raw))
        ) {
            // Proche de l'état de redémarrage : dans le doute, on suppose qu'il a redémarré.
            gap(raw)
        }
        current = mul(prefix, mul(inv(anchor!!), raw))
        lastRaw = raw
        fresh = false
    }

    /** Le cube a redémarré : on ouvre un nouveau morceau après un trou. */
    private fun gap(raw: Perm) {
        closed += current
        restarts = (restarts + raw).takeLast(4)
        anchor = listOfNotNull(boot, IDENTITY).firstOrNull { near(it, raw) } ?: raw
        prefix = IDENTITY
        count = 0
        left = null
        right = ByteArray(0)
        if (closed.size > MAX_GAPS) return
        val half = (closed.size + 1) / 2
        // closed[0]·X·closed[1]·X … X = current⁻¹ ; on coupe le produit en deux moitiés comparables
        left = Hashes(products(closed.take(half) + IDENTITY))
        val rows = products(listOf(IDENTITY) + closed.drop(half).reversed().map(::inv) + IDENTITY)
        right = ByteArray(rows.size / 54 * KEY.size) { rows[it / KEY.size * 54 + KEY[it % KEY.size]] }
    }

    /** Meilleure estimation, exacte tant qu'aucun mouvement n'a été perdu. */
    val state get() = toState((closed + current).fold(IDENTITY, ::mul))

    fun solved(): Boolean {
        if (closed.isEmpty()) return current.contentEquals(IDENTITY)
        val known = left ?: return false
        if (count < MIN_MOVES) return false
        val back = inv(current)
        for (row in right.indices step KEY.size) {
            var h = 0L
            for (k in KEY.indices) h += WEIGHTS[k * 54 + back[right[row + k].toInt()]]
            if (h in known) return true
        }
        return false
    }

    /** Ensemble d'empreintes : un filtre évite presque toutes les recherches dans le tableau trié. */
    private class Hashes(rows: ByteArray) {
        private val sorted = LongArray(rows.size / 54) { hash(rows, it * 54) }.apply { sort() }
        private val filter = LongArray(1 shl 16).also { f ->
            for (h in sorted) f[slot(h)] = f[slot(h)] or (1L shl (h and 63).toInt())
        }

        private fun slot(h: Long) = (h ushr 48).toInt()

        operator fun contains(h: Long) =
            filter[slot(h)] ushr (h and 63).toInt() and 1L == 1L && sorted.binarySearch(h) >= 0
    }

    companion object {
        private const val HALF = 3              // mouvements perdus retrouvables : 2 × HALF au total
        private const val MIN_MOVES = 8         // trop près d'une coupure, plusieurs explications seraient possibles
        private const val MAX_GAPS = 12         // au-delà, la recherche serait trop lourde pour un téléphone

        val IDENTITY: Perm = ByteArray(54) { it.toByte() }

        private fun mul(p: Perm, q: Perm): Perm = ByteArray(54) { p[q[it].toInt()] }

        private fun inv(p: Perm): Perm = ByteArray(54).also { r -> p.forEachIndexed { i, x -> r[x.toInt()] = i.toByte() } }

        private val MOVES: Map<String, Perm> = buildMap {
            for ((face, turn) in Cube.TURNS) {
                var p = IDENTITY
                for (suffix in listOf("", "2", "'")) {
                    p = mul(p, turn)
                    put(face + suffix, p)
                }
            }
        }

        private val PIECES = Cube.STICKERS.indices.groupBy { Cube.STICKERS[it].position }.values
        private val HOME = PIECES.flatMap { piece ->
            val colors = piece.map { Cube.SOLVED[it] }.toSet()
            piece.map { (colors to Cube.SOLVED[it]) to it.toByte() }
        }.toMap()

        /** null si les couleurs lues ne forment pas un vrai cube. */
        fun toPermOrNull(state: String): Perm? {
            val r = ByteArray(54)
            for (piece in PIECES) {
                val colors = piece.map { state[it] }.toSet()
                for (i in piece) r[i] = HOME[colors to state[i]] ?: return null
            }
            return r.takeIf { it.toSet().size == 54 }      // sinon une même pièce apparaît deux fois
        }

        private fun toPerm(state: String) = requireNotNull(toPermOrNull(state)) { "état impossible : $state" }

        private fun toState(p: Perm) = String(CharArray(54) { Cube.SOLVED[p[it].toInt()] })

        private val KEY = PIECES.filter { it.size > 1 }.map { it.min() }.toIntArray()   // une facette par pièce suffit
        private val WEIGHTS = Random(1).let { r -> LongArray(KEY.size * 54) { r.nextLong() } }

        private fun hash(rows: ByteArray, start: Int): Long {
            var h = 0L
            for (k in KEY.indices) h += WEIGHTS[k * 54 + rows[start + KEY[k]]]
            return h
        }

        /** États à exactement 0, 1, … HALF mouvements du cube résolu. */
        private val LAYERS: List<List<Perm>> = buildList {
            add(listOf(IDENTITY))
            val seen = hashSetOf(hash(IDENTITY, 0))
            repeat(HALF) {
                add(last().flatMap { p -> MOVES.values.map { mul(p, it) } }.filter { seen.add(hash(it, 0)) })
            }
        }
        private val BALL = LAYERS.flatten()
        private val BALL_HASHES = BALL.mapTo(HashSet()) { hash(it, 0) }

        /** b est-il à 6 mouvements ou moins de a ? */
        private fun near(a: Perm, b: Perm): Boolean {
            val d = mul(inv(a), b)
            return BALL.any { hash(mul(d, it), 0) in BALL_HASHES }
        }

        /** Tous les produits known[0]·X·known[1]·X…, avec HALF mouvements inconnus au plus en tout ; 54 octets par ligne. */
        private fun products(known: List<Perm>): ByteArray {
            var levels = List(HALF + 1) { if (it == 0) known[0] else ByteArray(0) }
            for (k in known.drop(1)) {
                val steps = LAYERS.map { layer -> layer.map { mul(it, k) } }
                levels = List(HALF + 1) { w ->
                    val out = ByteArray((0..w).sumOf { levels[w - it].size * steps[it].size })
                    var o = 0
                    for (a in 0..w) {
                        val rows = levels[w - a]
                        for (row in rows.indices step 54) for (step in steps[a]) for (i in 0 until 54) {
                            out[o++] = rows[row + step[i]]
                        }
                    }
                    out
                }
            }
            return levels.reduce(ByteArray::plus)
        }
    }
}
