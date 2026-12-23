<img src="src/icons/cubissimo-principal.svg" alt="" width="96">

# Cubissimo

Chronomètre Linux et Android pour Rubik's Cube connecté en Bluetooth. Il suit le cube en direct et **arrête le chrono tout seul dès que le cube est résolu**, même si la connexion saute en cours de route.

![Cubissimo en thème clair, avec le mélange suivi en direct](docs/capture-clair.png)

| Thème sombre et vue à plat | Meilleur temps battu |
|---|---|
| ![Thème sombre avec les six faces à plat](docs/capture-sombre.png) | ![Feu d'artifice après un record](docs/capture-record.png) |

| Android : mélange | Android : chrono | Android : temps |
|---|---|---|
| ![Mélange suivi sur téléphone](docs/capture-android-melange.png) | ![Chrono en marche](docs/capture-android-chrono.png) | ![Liste des temps en thème sombre](docs/capture-android-temps.png) |

## Fonctions

- Connexion automatique au cube, et reconnexion automatique après une coupure
- Affichage des faces en direct, en 3D ou à plat
- Mélange proposé, suivi mouvement par mouvement sur le vrai cube
- Arrêt du chrono au centième, au moment du dernier mouvement
- Meilleur temps, moyennes de 5 et de 12, nombre de mouvements et vitesse
- Pénalités +2 et DNF, sessions personnelles, thèmes clair et sombre
- Export des temps dans un fichier `.cub` ([format JSON](docs/FORMAT-CUB.md))
- Feu d'artifice quand le meilleur temps est battu

## Cubes compatibles

| Cube | État |
|---|---|
| Rubik's Connected X | Testé |
| Rubik's Connected, GoCube | Devrait marcher (même protocole), non testé |
| GAN, MoYu, QiYi, Giiker | Non pris en charge |

## Installation

Télécharge un fichier depuis la page [Releases](https://github.com/MrP1xel/Cubissimo-linux/releases). Les deux versions Linux sont pour PC 64 bits (x86-64).

### Linux : paquet .deb (conseillé)

Pour Ubuntu 24.04, Zorin OS 18, Debian 13 ou plus récent :

```bash
sudo apt install ./cubissimo_1.1.0_amd64.deb
```

Cubissimo apparaît ensuite dans le menu des applications. Pour le désinstaller : `sudo apt remove cubissimo`.

### Linux : version portable

Sans installation, avec Python et GTK inclus. Il faut une distribution aussi récente qu'Ubuntu 24.04 (glibc 2.39) et BlueZ, le service Bluetooth de Linux.

```bash
tar xzf cubissimo-1.1.0-linux-x86_64.tar.gz
./cubissimo-1.1.0-linux-x86_64/cubissimo
```

### Android

Il faut Android 8.0 ou plus récent.

1. Télécharge `cubissimo-1.1.0-android.apk` sur le téléphone et ouvre-le.
2. Android demande d'autoriser l'installation depuis cette source : accepte, puis touche **Installer**.
3. Au premier lancement, autorise l'accès Bluetooth. Jusqu'à Android 11, le système demande la **position** à la place, et la localisation doit être activée : c'est sa règle pour chercher un appareil Bluetooth. Cubissimo n'utilise pas ta position.

## Utilisation

1. Ferme l'application officielle du cube : il n'accepte qu'une connexion à la fois.
2. Lance Cubissimo et tourne une face pour réveiller le cube.
3. **Cube résolu en main**, clique sur **Mon cube est résolu**. C'est à refaire à chaque lancement.
4. Mélange le cube, en suivant le mélange proposé ou à ta façon.
5. Appuie sur **Espace** (ou **Démarrer** sur téléphone) et résous-le. Le chrono s'arrête seul.

Sur téléphone, le gros bouton **J'ai fini** arrête le chrono à la main. Les pénalités, les sessions et la liste sont dans l'onglet **Temps** ; l'export et le thème sont dans le menu ⋮. Le cube est libéré une minute après avoir quitté l'application, ou tout de suite si tu la fermes.

| Touche (Linux) | Action |
|---|---|
| Espace | Démarrer, ou arrêter à la main |
| 2 | Ajouter ou retirer 2 secondes au dernier temps |
| D | Marquer ou démarquer le dernier temps comme DNF (non terminé) |

Tu peux tenir le cube comme tu veux : il reconnaît ses faces à la couleur de leur centre.

### Lire la liste des temps

- **≈** : la fin a été vue après une coupure, le vrai temps est un peu plus court.
- **75+** : une coupure a eu lieu, il manque des mouvements dans le total.

## En cas de problème

**Le cube se déconnecte sans arrêt.** Change sa pile. Quand elle est faible, le cube s'éteint un instant pendant qu'on le tourne. Cubissimo prévient à partir de 30 %.

**Le chrono ne s'arrête pas seul.** Appuie sur Espace, ou sur **J'ai fini**. Après une coupure, l'application déduit jusqu'à 6 mouvements manquants environ. Au-delà, ou si la coupure tombe dans les 8 derniers mouvements, elle ne peut pas savoir que le cube est résolu.

**L'image ne correspond plus au cube.** Résous-le, puis clique sur **Mon cube est résolu**.

**Le cube n'est pas trouvé.** Vérifie que le Bluetooth est activé et qu'aucun autre appareil n'est connecté au cube. Cubissimo ne peut pas être ouvert sur le PC et le téléphone en même temps.

## Tes données

Sous Linux, tout reste sur ton ordinateur, dans `~/.local/share/chrono-cube/` :

- `temps.json` : tes temps
- `reglages.json` : le thème et les sessions
- `journal.log` : les échanges avec le cube, utile pour comprendre un problème

Sous Android, les mêmes fichiers restent dans l'espace privé de l'application. Les temps et les réglages font partie de la sauvegarde Google du téléphone, si elle est activée. Le journal s'enregistre depuis le menu ⋮. Les temps ne sont pas synchronisés entre le PC et le téléphone.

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
| `src/fireworks.py` | Feu d'artifice |

La version Android est une application Kotlin / Jetpack Compose, dans `android/`. Elle reprend la même logique, fichier par fichier : `Cube.kt`, `Tracker.kt`, `Scramble.kt`, `Session.kt`, puis `Game.kt` (règles de l'application), `CubeLink.kt` (Bluetooth) et `Screens.kt` (écrans). Un changement du protocole ou du suivi est à faire des deux côtés.

Le protocole du cube et la méthode de reprise après coupure sont expliqués dans [docs/PROTOCOLE.md](docs/PROTOCOLE.md).

### Tests

Aucun cube n'est nécessaire. Le second test ouvre une vraie fenêtre pendant une dizaine de secondes.

```bash
python3 tests/test_chrono.py
python3 tests/test_interface.py
(cd android && ./gradlew testDebugUnitTest)
```

Les tests Android rejouent les mêmes enregistrements du vrai cube que les tests Linux.

### Compiler

`packaging/build.sh` crée le paquet `.deb` et l'archive portable dans `dist/`. Il faut `python3-pip`, `dpkg-dev` et PyInstaller.

Pour Android, il faut un JDK 21 et le SDK Android (`ANDROID_HOME`) :

```bash
cd android
./gradlew assembleDebug
```

### Signature Android

Android n'accepte une mise à jour que si elle est signée avec la même clé. Pour que GitHub publie l'APK, ajoute deux secrets au dépôt (Settings, Secrets and variables, Actions) :

- `CUBISSIMO_KEYSTORE_BASE64` : le résultat de `base64 -w0 cubissimo.keystore`
- `CUBISSIMO_KEYSTORE_PASSWORD` : son mot de passe

Sans eux, la release est publiée sans APK. Garde une copie de la clé : si elle est perdue, il faudra désinstaller l'application, et donc perdre ses temps, pour passer à une nouvelle version.

### Publier une version

1. Change `VERSION` dans `src/cubissimo.py` et les noms de fichiers dans ce README.
2. Écris les nouveautés dans `docs/notes/v1.1.1.md`.
3. Pousse un tag du même numéro, par exemple `v1.1.1`.

GitHub Actions lance les tests, compile les versions Linux et Android et publie la release. Le numéro de version est le même partout.

## Licence

Cubissimo est distribué sous [licence GPL-3.0](LICENSE) : tu peux l'utiliser, le modifier et le partager, à condition que les versions que tu distribues restent sous la même licence, avec leur code source.

---

Projet indépendant, sans lien avec les fabricants de Rubik's Cube ou de GoCube.
