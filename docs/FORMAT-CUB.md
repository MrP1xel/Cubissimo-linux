# Format des fichiers .cub

Un fichier `.cub` est du JSON encodé en UTF-8. Il contient les temps de la liste affichée au moment de l'export.

```json
{
  "format": "chrono-cube",
  "version": 1,
  "exporte_le": "2026-12-23T15:52:04",
  "liste": "Tous les temps",
  "resume": {
    "resolutions": 1,
    "meilleur": 120.44,
    "moyenne_5": null,
    "moyenne_12": null
  },
  "resolutions": [
    {
      "numero": 1,
      "date": "2026-12-23T15:41:31",
      "temps": 120.44,
      "penalite": null,
      "temps_final": 120.44,
      "mouvements": 226,
      "mouvements_incomplets": false,
      "temps_approximatif": false,
      "arret_manuel": false,
      "session": null
    }
  ]
}
```

Les temps sont en secondes et les dates à l'heure locale.

| Champ | Contenu |
|---|---|
| `format`, `version` | Toujours `chrono-cube` et `1` pour ce format |
| `resume.meilleur` | Meilleur temps, ou `null` s'il n'y en a pas |
| `resume.moyenne_5`, `moyenne_12` | Moyenne sans le meilleur ni le pire, `null` s'il manque des temps, `"DNF"` à partir de deux DNF |
| `temps` | Temps mesuré, sans pénalité |
| `penalite` | `null`, `"+2"` ou `"DNF"` |
| `temps_final` | Temps avec pénalité, ou `"DNF"` |
| `mouvements_incomplets` | `true` si une coupure a eu lieu : le nombre de mouvements est un minimum |
| `temps_approximatif` | `true` si la fin a été vue après une coupure |
| `arret_manuel` | `true` si le chrono a été arrêté à la main |
| `session` | Nom de la session personnelle, ou `null` |
