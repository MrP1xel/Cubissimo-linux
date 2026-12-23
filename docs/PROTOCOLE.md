# Protocole du cube

Observations faites sur un Rubik's Connected X. Ce n'est pas une documentation officielle.

## Liaison

Le cube s'annonce avec un nom qui commence par `Rubik` ou `GoCube` et utilise un service série BLE :

| Rôle | UUID |
|---|---|
| Service | `6e400001-b5a3-f393-e0a9-e50e24dcca9e` |
| Commandes vers le cube | `6e400002-b5a3-f393-e0a9-e50e24dcca9e` |
| Notifications du cube | `6e400003-b5a3-f393-e0a9-e50e24dcca9e` |

Une commande est un seul octet : `50` batterie, `51` état complet, `53` déclarer le cube résolu.

## Notifications

`2a` · longueur · type · données · somme de contrôle · `0d 0a`

La longueur vaut la taille totale moins 2. La somme de contrôle est celle de tous les octets qui la précèdent, modulo 256.

| Type | Contenu |
|---|---|
| `01` | Mouvements : paires (code, orientation du centre) |
| `02` | État : 6 faces de 9 couleurs, puis l'orientation des 6 centres |
| `05` | Batterie, en pourcentage |

Les couleurs et les faces sont numérotées ainsi : 0 bleu, 1 vert, 2 blanc, 3 jaune, 4 rouge, 5 orange. Un code de mouvement vaut 2 × face, plus 1 dans le sens antihoraire. Par exemple, `2a 06 01 04 00 35 0d 0a` est un quart de tour horaire de la face blanche.

Dans l'état, chaque face donne son centre puis ses 8 facettes en tournant dans le sens horaire. Le point de départ dépend de la face (`_OFFSET` dans `src/cube.py`).

## Coupures

Avec une pile faible, le cube s'éteint un instant pendant qu'on le tourne. À son retour :

- il recharge un **ancien état mémorisé**, toujours le même, au lieu de l'état réel ;
- il compte ensuite correctement les mouvements, même avant la reconnexion ;
- les mouvements faits pendant l'extinction sont perdus.

Son état absolu est donc faux après une coupure, mais la **différence** entre deux lectures reste juste.

## Reprise après coupure

`src/tracker.py` découpe la partie en morceaux connus K₀, K₁… Kₙ, séparés par des trous X₁… Xₙ. Le cube est résolu si

K₀ · X₁ · K₁ · … · Xₙ · Kₙ = identité

À chaque mouvement, le programme cherche si de petits trous vérifient cette égalité. Il coupe le produit en deux moitiés, énumère pour chacune jusqu'à 3 mouvements manquants répartis dans les trous, puis cherche une valeur commune. Il retrouve ainsi jusqu'à 6 mouvements perdus en quelques millisecondes.

Un cube 3×3 a environ 4 × 10¹⁹ états : une coïncidence est donc très improbable. Près d'une coupure, plusieurs explications restent pourtant possibles. La recherche attend donc 8 mouvements après la reconnexion.

`tests/partie_reelle.log` contient une vraie partie avec 8 coupures. Cette version recevait encore les notifications en double après chaque reconnexion : les répétitions qu'on y voit viennent de là, et le test les retire.
