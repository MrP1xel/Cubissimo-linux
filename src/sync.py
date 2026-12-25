"""Fusion des temps de plusieurs appareils, sans réseau. Même règle et même document que Sync.kt sous Android."""

FORMAT = "cubissimo-sync"


def key(solve):
    """Identifie une partie sur tous les appareils : ces trois valeurs ne changent jamais."""
    return f"{solve['date']}|{round(solve['temps'] * 100)}|{solve['mouvements']}"


def document(solves, deleted):
    return {"format": FORMAT, "version": 1, "resolutions": solves, "supprimes": deleted}


def merge(solves, deleted, other):
    """Réunit nos temps et ceux d'un document reçu. Rend (temps par date, suppressions).

    Une suppression est définitive. Si une pénalité diffère, la modification la plus récente gagne.
    Nos propres objets sont gardés tels quels tant que l'autre appareil n'a rien de plus récent.
    """
    if other.get("format") != FORMAT or other.get("version") != 1:
        raise ValueError("document de synchronisation inconnu")
    deleted = {**other["supprimes"], **deleted}
    found = {}
    for solve in (*solves, *other["resolutions"]):
        k = key(solve)
        if k not in deleted and (k not in found or _age(solve) > _age(found[k])):
            found[k] = solve
    return sorted(found.values(), key=lambda s: s["date"]), deleted


def _age(solve):
    return solve.get("modifie", 0), solve.get("penalite", "")
