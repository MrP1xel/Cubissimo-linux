package io.github.mrp1xel.cubissimo

/** Modèle du cube et protocole Rubik's Connected / GoCube (équivalent de src/cube.py). */
object Cube {
    const val FACES = "URFDLB"                 // ordre des 54 facettes : 9 par face, ligne par ligne
    val SOLVED = FACES.map { it.toString().repeat(9) }.joinToString("")

    // --- Géométrie ---

    data class Vec(val x: Int, val y: Int, val z: Int) {
        infix fun dot(o: Vec) = x * o.x + y * o.y + z * o.z
    }

    data class Sticker(val position: Vec, val normal: Vec)

    private val NORMALS = mapOf(
        'U' to Vec(0, 1, 0), 'R' to Vec(1, 0, 0), 'F' to Vec(0, 0, 1),
        'D' to Vec(0, -1, 0), 'L' to Vec(-1, 0, 0), 'B' to Vec(0, 0, -1),
    )

    private fun position(face: Char, row: Int, col: Int): Vec {
        val a = col - 1
        val b = 1 - row
        return when (face) {
            'U' -> Vec(a, 1, -b)
            'R' -> Vec(1, b, -a)
            'F' -> Vec(a, b, 1)
            'D' -> Vec(a, -1, b)
            'L' -> Vec(-1, b, a)
            else -> Vec(-a, b, -1)
        }
    }

    val STICKERS = FACES.flatMap { f -> (0 until 9).map { Sticker(position(f, it / 3, it % 3), NORMALS.getValue(f)) } }

    /** Quart de tour horaire de v, vu depuis l'extérieur de la face de normale n. */
    private fun rotate(v: Vec, n: Vec): Vec {
        val dot = v dot n
        return Vec(
            n.x * dot - (n.y * v.z - n.z * v.y),
            n.y * dot - (n.z * v.x - n.x * v.z),
            n.z * dot - (n.x * v.y - n.y * v.x),
        )
    }

    /** Pour chaque face, la facette d'où vient chacune des 54 facettes après un quart de tour horaire. */
    val TURNS: Map<Char, ByteArray> = FACES.associateWith { face ->
        val n = NORMALS.getValue(face)
        val index = STICKERS.withIndex().associate { (i, s) -> s to i }
        val source = ByteArray(54) { it.toByte() }
        STICKERS.forEachIndexed { i, s ->
            if (s.position dot n == 1) {
                source[index.getValue(Sticker(rotate(s.position, n), rotate(s.normal, n)))] = i.toByte()
            }
        }
        source
    }

    /** Applique « R », « R' » ou « R2 » à un état de 54 caractères. */
    fun applyMove(state: String, move: String): String {
        val turn = TURNS.getValue(move[0])
        val times = when (move.drop(1)) { "" -> 1; "2" -> 2; else -> 3 }
        var result = state
        repeat(times) {
            val before = result
            result = String(CharArray(54) { before[turn[it].toInt()] })
        }
        return result
    }

    // --- Protocole ---

    const val SERVICE = "6e400001-b5a3-f393-e0a9-e50e24dcca9e"
    const val WRITE = "6e400002-b5a3-f393-e0a9-e50e24dcca9e"
    const val NOTIFY = "6e400003-b5a3-f393-e0a9-e50e24dcca9e"
    const val CMD_BATTERY = 50
    const val CMD_STATE = 51
    const val CMD_RESET = 53

    sealed interface Message
    data class Moves(val moves: List<String>) : Message
    data class State(val state: String) : Message
    data class Battery(val percent: Int) : Message
    data class Other(val type: Int) : Message

    private const val CODES = "BFUDRL"          // couleur n° i du cube = bleu, vert, blanc, jaune, rouge, orange
    private val RING = intArrayOf(0, 1, 2, 5, 8, 7, 6, 3)   // les 8 facettes autour du centre, sens horaire
    private val OFFSET = intArrayOf(0, 0, 6, 2, 0, 0)       // facette de départ de l'anneau, par face

    /** Décode une notification, ou renvoie null si elle est invalide. */
    fun parse(data: ByteArray): Message? {
        val d = IntArray(data.size) { data[it].toInt() and 0xFF }
        val n = d.size
        if (n < 6 || d[0] != 0x2A || d[n - 2] != 0x0D || d[n - 1] != 0x0A || d[1] != n - 2) return null
        if (d.take(n - 3).sum() and 0xFF != d[n - 3]) return null
        val body = d.copyOfRange(3, n - 3)
        return when (d[2]) {
            1 -> {
                val codes = body.filterIndexed { i, _ -> i % 2 == 0 }
                if (body.size % 2 != 0 || codes.any { it > 11 }) null
                else Moves(codes.map { CODES[it shr 1] + if (it and 1 == 1) "'" else "" })
            }
            2 -> parseState(body)
            5 -> body.firstOrNull()?.let(::Battery) ?: Other(5)
            else -> Other(d[2])
        }
    }

    private fun parseState(body: IntArray): State? {
        if (body.size < 54 || body.take(54).any { it > 5 }) return null
        val state = CharArray(54)
        CODES.forEachIndexed { a, face ->
            val base = FACES.indexOf(face) * 9
            state[base + 4] = CODES[body[a * 9]]
            for (i in 0 until 8) state[base + RING[(i + OFFSET[a]) % 8]] = CODES[body[a * 9 + i + 1]]
        }
        if (FACES.any { f -> state.count { it == f } != 9 }) return null
        return State(String(state))
    }
}
