package io.github.mrp1xel.cubissimo

import java.io.File
import java.io.IOException
import java.time.LocalDateTime

/** Échanges avec le cube, utiles pour comprendre un problème. Deux fichiers de 1 Mo au plus. */
class Journal(folder: File) {
    private val file = File(folder, "journal.log")
    private val old = File(folder, "journal.log.1")

    @Synchronized
    fun write(text: String) {
        try {
            if (file.length() > 1_000_000) file.renameTo(old)
            file.appendText("${LocalDateTime.now()} $text\n")
        } catch (_: IOException) {
            // Stockage plein : le journal ne doit jamais gêner une partie.
        }
    }

    @Synchronized
    fun read() = listOf(old, file).filter { it.exists() }.joinToString("") { it.readText() }
}
