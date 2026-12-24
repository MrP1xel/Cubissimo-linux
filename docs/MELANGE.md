# Score de mélange

Le score va de 0 à 100 et se recalcule à chaque mouvement. Un cube peut avoir l'air très mélangé alors que 8 mouvements suffisent à le résoudre : le score ne regarde donc pas que les couleurs.

| Part | Mesure | Maximum atteint à |
|---|---|---|
| 40 % | Désordre visuel : moyenne des pièces déplacées, des facettes qui ne sont pas à leur couleur et des paires voisines séparées | 18 pièces sur 20, 40 facettes sur 54, 60 paires sur 72, comme un état aléatoire |
| 40 % | Distance estimée jusqu'au cube résolu. Elle rapporte des points à partir de 12 mouvements | 17 mouvements |
| 20 % | Mouvements effectifs : les inverses s'annulent, les rotations d'une même face comptent pour une | 18 mouvements |

Si la distance est inférieure à 12, le score est plafonné à 49.

| Score | Couleur | Chrono |
|---|---|---|
| 0 à 49 | Rouge | Bloqué |
| 50 à 74 | Orange | Bloqué |
| 75 à 100 | Vert | Débloqué |

Une fois débloqué, le chrono ne se rebloque que sous 70 ; la jauge reste verte entre les deux.

## Distance estimée

`src/solver.py` la calcule dans un fil séparé, en 0,3 s environ :

- **Jusqu'à 10 mouvements, elle est exacte.** Le programme connaît les 621 649 états situés à 5 mouvements ou moins du cube résolu, et cherche s'il peut en atteindre un en 5 mouvements.
- **Au-delà, c'est une estimation** par une recherche en deux phases (méthode de Kociemba), limitée en taille. Elle s'arrête à 17 : un état aléatoire est plus loin, et le score n'augmente plus.
- Le mélange fait à l'envers est aussi une solution : la distance ne dépasse jamais le nombre de mouvements effectifs, sauf si une coupure en a fait manquer.

En attendant le résultat, la jauge affiche une valeur provisoire, qui ne peut jamais débloquer le chrono.
