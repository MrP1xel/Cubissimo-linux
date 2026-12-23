package io.github.mrp1xel.cubissimo

import org.json.JSONArray
import org.json.JSONObject
import java.io.File

/** Thème et noms des sessions personnelles. */
class Settings(folder: File) {
    private val file = File(folder, "reglages.json")
    private val data = file.readJson(JSONObject()) { JSONObject(it) }

    /** null tant que rien n'a été choisi : l'application suit alors le thème du téléphone. */
    var dark: Boolean? = if (data.has("sombre")) data.getBoolean("sombre") else null
        set(value) {
            field = value
            save()
        }

    var sessions: List<String> = data.optJSONArray("sessions")?.let { a -> List(a.length()) { a.getString(it) } }.orEmpty()
        set(value) {
            field = value
            save()
        }

    private fun save() {
        val json = JSONObject().put("sessions", JSONArray(sessions))
        dark?.let { json.put("sombre", it) }
        file.replaceText(json.toString())
    }
}
