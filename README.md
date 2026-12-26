# chess-gym

Un outil pour progresser aux échecs. Première étape : stocker un répertoire d'ouvertures et s'entraîner à le jouer.

## Objectif

- **Répertoire** : les coups choisis par le joueur, à des profondeurs variables selon les lignes.
- **Entraînement** : l'ordinateur joue au hasard un des coups adverses prévus, et le joueur doit répondre par le coup de son répertoire.
- **Aide** : pour chaque coup, une explication en français, anglais et espagnol, avec un lien vers la source.

## Source du répertoire

Playlist YouTube de Blitzstream, « Répertoire d'ouverture facile pour les blancs » :
https://www.youtube.com/playlist?list=PLiZ56cRXeIu1ZPlzCa6kqp_C-g30DqfOF

Les vidéos, l'audio et les sous-titres téléchargés restent en local, dans `sources/`, et ne sont jamais versionnés.

## Organisation

- `repertoire/` : le répertoire, un fichier PGN par ouverture. `[t=…]` dans un commentaire donne le moment de la vidéo, en secondes. Les coups marqués `$2`, `$4` ou `$6` sont des erreurs à expliquer, pas des coups du répertoire.
- `repertoire/README.md` : les choix d'ouverture, leurs raisons et les évolutions possibles.
- `extraction/read_board.py` : lit l'échiquier dans une vidéo et reconstruit les coups joués.
- `extraction/board_grid.py` et `extraction/pieces.npz` : repèrent l'échiquier dans l'image et servent de modèles pour reconnaître les pièces.
- `extraction/show_tree.py` : affiche les coups lus dans une vidéo.
- `extraction/add_times.py` : ajoute les moments `[t=…]` à un brouillon de PGN.
- `extraction/check_repertoire.py` : vérifie que chaque coup est légal, a été vu à l'écran, et qu'il n'y a qu'une réponse blanche par position.

Environnement : `mamba env create -f environment.yml`, puis `mamba activate chess-gym`.
