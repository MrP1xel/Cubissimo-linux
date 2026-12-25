# Compte en ligne

Le compte réunit les temps de tous les appareils d'un joueur, sous Linux et sous Android. Il est facultatif : sans lui, l'application marche comme avant et n'envoie rien.

## Ce qui est envoyé

Chaque partie de `temps.json` : date, temps, mouvements, pénalité, session et % de mélange, plus la liste des parties supprimées. Google fournit l'adresse e-mail, le nom et la photo du compte, pour reconnaître le joueur et les afficher dans l'application. Le journal du cube et les réglages ne partent pas.

## Fusion

- Une partie est reconnue à sa date, son temps et ses mouvements : la même partie n'apparaît jamais deux fois.
- Si une partie a changé sur deux appareils (pénalité par exemple), le changement le plus récent gagne.
- Une partie supprimée sur un appareil disparaît des autres.
- Hors ligne, tout reste sur l'appareil et part à la synchronisation suivante.

## Service

Projet Firebase `cubissimo`, appelé en REST, sans bibliothèque Firebase : Authentication (fournisseur Google) et Firestore. Un joueur a un seul document, `joueurs/<identifiant>`, avec un champ `temps` : le JSON compressé avec gzip. L'écriture n'est acceptée que si le document n'a pas changé depuis la lecture ; sinon l'application relit, fusionne et recommence.

La clé d'API et les identifiants de client qui sont dans le code ne sont pas des secrets. Ce sont les règles Firestore qui protègent les temps, chacun ne pouvant lire que les siens :

```
rules_version = '2';
service cloud.firestore {
  match /databases/{database}/documents {
    // Chaque joueur ne lit et n'écrit que son propre document.
    match /joueurs/{uid} {
      allow get, delete: if request.auth != null && request.auth.uid == uid;
      allow create, update: if request.auth != null && request.auth.uid == uid
        && request.resource.data.keys().hasOnly(['temps']) && request.resource.data.temps is bytes;
    }
  }
}
```

Sous Linux, la connexion se fait dans le navigateur (preuve d'identité OpenID renvoyée à `http://localhost:47610`, adresse enregistrée dans le client « Web » du projet, sans secret). Le code est dans `src/signin.py`, `src/cloud.py`, `src/account.py` et `src/sync.py`.

## Tests

Ils utilisent les émulateurs Firebase, jamais le vrai service. Il faut Node.js et Java, et un fichier `firebase.json` qui déclare les émulateurs `auth` et `firestore`.

```bash
firebase emulators:exec --project demo-cubissimo 'python3 tests/test_cloud.py'
```
