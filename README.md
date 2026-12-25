<img src="src/icons/cubissimo-principal.svg" alt="" width="96">

# Cubissimo

Chronomètre Linux pour Rubik's Cube connecté en Bluetooth. Il suit le cube en direct et **arrête le chrono tout seul dès que le cube est résolu**, même si la connexion saute en cours de route.

![Cubissimo en thème clair, avec le mélange suivi en direct](docs/capture-clair.png)

| Thème sombre et vue à plat | Super vainqueur : record de temps et de coups |
|---|---|
| ![Thème sombre avec les six faces à plat](docs/capture-sombre.png) | ![Annonce du super vainqueur et feu d'artifice](docs/capture-record.png) |

## Fonctions

- Connexion automatique au cube, et reconnexion automatique après une coupure
- Affichage des faces en direct, en 3D ou à plat
- Mélange proposé, suivi mouvement par mouvement sur le vrai cube
- Score de mélange en direct : le chrono se débloque quand le cube est assez mélangé ([calcul](docs/MELANGE.md))
- Arrêt du chrono au centième, au moment du dernier mouvement
- Meilleur temps, moyennes de toutes les parties, des 5 et des 15 dernières (temps et coups), nombre de mouvements et vitesse
- Départ du chrono au premier mouvement, avec le bouton **Cube mélangé**
- Temps classés du meilleur au plus mauvais ; la partie finie clignote dans la liste et sa place s'affiche
- **Médailles** or, argent et bronze pour les trois meilleurs temps, et un score pour chaque partie
- **Compte en ligne** facultatif, avec un compte Google : les mêmes temps sur tous tes appareils, Linux et Android ([détails](docs/COMPTE.md))
- Pénalités +2 et DNF, sessions personnelles, thèmes clair et sombre
- Export des temps dans un fichier `.cub` ([format JSON](docs/FORMAT-CUB.md))
- Feu d'artifice quand le meilleur temps ou le record du moins de coups est battu, et **super vainqueur** quand les deux tombent dans la même partie

## Cubes compatibles

| Cube | État |
|---|---|
| Rubik's Connected X | Testé |
| Rubik's Connected, GoCube | Devrait marcher (même protocole), non testé |
| GAN, MoYu, QiYi, Giiker | Non pris en charge |

## Installation

Télécharge un fichier depuis la page [Releases](https://github.com/MrP1xel/Cubissimo-linux/releases). Les deux versions sont pour PC 64 bits (x86-64).

### Paquet .deb (conseillé)

Pour Ubuntu 24.04, Zorin OS 18, Debian 13 ou plus récent :

```bash
sudo apt install ./cubissimo_1.4.0_amd64.deb
```

Cubissimo apparaît ensuite dans le menu des applications. Pour le désinstaller : `sudo apt remove cubissimo`.

### Version portable

Sans installation, avec Python et GTK inclus. Il faut une distribution aussi récente qu'Ubuntu 24.04 (glibc 2.39) et BlueZ, le service Bluetooth de Linux.

```bash
tar xzf cubissimo-1.4.0-linux-x86_64.tar.gz
./cubissimo-1.4.0-linux-x86_64/cubissimo
```

## Utilisation

1. Ferme l'application officielle du cube : il n'accepte qu'une connexion à la fois.
2. Lance Cubissimo et tourne une face pour réveiller le cube.
3. **Cube résolu en main**, clique sur **Mon cube est résolu**. C'est à refaire à chaque lancement.
4. Mélange le cube, en suivant le mélange proposé ou à ta façon, jusqu'à ce que la jauge passe au vert.
5. Clique sur **Cube mélangé** (touche **M**) : le chrono part tout seul au premier mouvement. Ou appuie sur **Espace** pour le lancer toi-même.
6. Résous le cube : le chrono s'arrête seul.

| Touche | Action |
|---|---|
| Espace | Démarrer, ou arrêter à la main |
| M | Cube mélangé : le chrono partira au premier mouvement (de nouveau M pour annuler) |
| 2 | Ajouter ou retirer 2 secondes au dernier temps |
| D | Marquer ou démarquer le dernier temps comme DNF (non terminé) |

Tu peux tenir le cube comme tu veux : il reconnaît ses faces à la couleur de leur centre.

### Lire la liste des temps

- **#6** : le numéro de la partie, dans l'ordre où tu les as jouées.
- **1, 2, 3** : les médailles d'or, d'argent et de bronze des trois meilleurs temps de la liste.
- **Score** : de 0 à 1000, il réunit le temps, les mouvements et le % de mélange. 60 secondes et 60 mouvements sur un cube mélangé à 100 % donnent 500. Les parties jouées avant la 1.4.0 n'en ont pas, car leur mélange n'était pas noté. Celles dont le total de mouvements n'est pas sûr non plus.
- **Moins de coups** : la partie résolue avec le moins de mouvements. Celles avec une coupure, un arrêt à la main ou un DNF ne comptent pas, car leur total n'est pas sûr.
- **Moyenne totale** : toutes les parties de la liste, sauf les DNF. Celles de 5 et de 15 portent sur les dernières parties et laissent de côté le meilleur et le plus mauvais temps. En dessous, la moyenne des coups.
- **≈** : la fin a été vue après une coupure, le vrai temps est un peu plus court.
- **75+** : une coupure a eu lieu, il manque des mouvements dans le total.

### Retrouver tes temps partout

Clique sur **Compte**, en haut de la fenêtre, puis **Continuer avec Google**. Fais de même sur tes autres appareils, avec le même compte Google. Les temps de chaque appareil sont réunis, puis envoyés après chaque partie. Ton nom et ta photo s'affichent en haut de la fenêtre. Se déconnecter garde les temps sur l'appareil. **Supprimer le compte en ligne** efface ceux qui sont sur internet.

## En cas de problème

**Le chrono ne démarre pas.** Tant que la jauge « Mélange » n'est pas verte, il est bloqué : continue à mélanger. Il faut en général une quinzaine de mouvements.

**Le cube se déconnecte sans arrêt.** Change sa pile. Quand elle est faible, le cube s'éteint un instant pendant qu'on le tourne. Cubissimo prévient à partir de 30 %.

**Le chrono ne s'arrête pas seul.** Appuie sur Espace. Après une coupure, Cubissimo retrouve normalement la fin, même si tu as continué à tourner. Il n'y arrive pas si la coupure tombe dans les 8 derniers mouvements, ou si le cube a manqué plus de 6 mouvements environ pendant qu'il était éteint.

**L'image ne correspond plus au cube.** Résous-le, puis clique sur **Mon cube est résolu**.

**Le cube n'est pas trouvé.** Vérifie que le Bluetooth est activé et qu'aucun téléphone n'est connecté au cube.

## Tes données

Sans compte en ligne, tout reste sur ton ordinateur, dans `~/.local/share/chrono-cube/` :

- `temps.json` : tes temps
- `supprimes.json` : les parties supprimées, pour les retirer aussi de tes autres appareils
- `compte.json` et `compte.photo` : la connexion à ton compte et sa photo, à ne pas partager
- `reglages.json` : le thème et les sessions
- `journal.log` : les échanges avec le cube, utile pour comprendre un problème

## Développement

```bash
sudo apt install python3-gi python3-gi-cairo python3-numpy gir1.2-gtk-4.0 gir1.2-adw-1 bluez
python3 -m venv --system-site-packages .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python src/cubissimo.py
```

| Fichier | Rôle |
|---|---|
| `src/cubissimo.py` | Fenêtre et interactions |
| `src/ble.py` | Liaison Bluetooth et reconnexion |
| `src/cube.py` | Modèle du cube et décodage du protocole |
| `src/tracker.py` | Suivi de l'état réel malgré les coupures |
| `src/session.py` | Chrono, temps enregistrés, statistiques, export |
| `src/scramble.py` | Mélange proposé et son suivi |
| `src/mix.py` | Score de mélange et verrou du chrono |
| `src/solver.py` | Distance estimée jusqu'au cube résolu |
| `src/gauge.py` | Jauge et animation du déblocage |
| `src/account.py`, `src/signin.py` | Compte en ligne et connexion Google |
| `src/cloud.py`, `src/sync.py` | Temps en ligne et fusion entre appareils |
| `src/fireworks.py` | Feu d'artifice |

Le protocole du cube et la méthode de reprise après coupure sont expliqués dans [docs/PROTOCOLE.md](docs/PROTOCOLE.md).

### Tests

Aucun cube n'est nécessaire. Le test du compte en ligne saute la partie qui demande les [émulateurs Firebase](docs/COMPTE.md#tests). Le dernier ouvre une vraie fenêtre pendant une dizaine de secondes.

```bash
python3 tests/test_chrono.py
python3 tests/test_cloud.py
python3 tests/test_interface.py
```

### Compiler

`packaging/build.sh` crée le paquet `.deb` et l'archive portable dans `dist/`. Il faut `python3-pip`, `dpkg-dev` et PyInstaller.

### Publier une version

1. Change `VERSION` dans `src/cubissimo.py` (même numéro que la version Android) et les noms de fichiers dans ce README.
2. Écris les nouveautés dans `docs/notes/`, par exemple `v1.4.1.md`.
3. Envoie le tout sur la branche `main`.

GitHub Actions lance les tests et compile les deux versions. Si aucune release ne porte ce numéro, il crée le tag et publie. Les autres changements ne publient rien.

## Licence

Cubissimo est distribué sous [licence GPL-3.0](LICENSE) : tu peux l'utiliser, le modifier et le partager, à condition que les versions que tu distribues restent sous la même licence, avec leur code source.

---

Projet indépendant, sans lien avec les fabricants de Rubik's Cube ou de GoCube.
