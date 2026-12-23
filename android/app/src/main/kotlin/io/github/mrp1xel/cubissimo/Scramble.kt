package io.github.mrp1xel.cubissimo

/** Mélange proposé, suivi en direct sur le cube (équivalent de src/scramble.py). */
class Scramble(val moves: List<String> = generate()) {
    var done = 0                                // mouvements déjà faits
        private set
    var off = false                             // le cube s'est écarté du mélange proposé
        private set

    private val states = moves.runningFold(Cube.SOLVED, Cube::applyMove)
    private val halves = buildMap {             // état au milieu d'un demi-tour -> mouvements faits
        moves.forEachIndexed { i, move ->
            if (move.endsWith("2")) for (way in listOf("", "'")) put(Cube.applyMove(states[i], move.take(1) + way), i)
        }
    }

    fun follow(state: String) {
        val found = states.indexOf(state).takeIf { it >= 0 } ?: halves[state]
        off = found == null
        if (found != null) done = found
    }

    companion object {
        fun axis(move: String) = "URFDLB".indexOf(move[0]) % 3

        fun generate(length: Int = 20): List<String> {
            val moves = mutableListOf<String>()
            while (moves.size < length) {
                val face = Cube.FACES.random().toString()
                val last = moves.lastOrNull()
                if (last != null && last.startsWith(face)) continue
                if (moves.size > 1 && moves[moves.size - 2].startsWith(face) && axis(last!!) == axis(face)) {
                    continue                    // R L R se réduirait à deux mouvements
                }
                moves += face + listOf("", "'", "2").random()
            }
            return moves
        }
    }
}
