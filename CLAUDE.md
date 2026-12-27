# chess-gym

## Mettre à jour l'artefact

À chaque mise à jour de l'outil (interface dans `app/` ou répertoire dans `repertoire/`), actualiser aussi l'artefact, à la même adresse : https://claude.ai/artifact/9iSR4HMF1tkMBk3LC7GuqP

1. Reconstruire la page avec l'environnement Mamba `chess-gym` : `python app/build.py`. Ajouter dans `app/traductions.json` l'anglais et l'espagnol des textes du dépôt signalés sans traduction.
2. Tester la page `app/chess-gym.html`.
3. Republier ce fichier comme `index.html` de l'artefact, sans en créer un nouveau.

L'artefact est privé. S'il n'est pas accessible depuis la session, le dire au lieu de sauter l'étape.

## Le dépôt est public

- Ne jamais versionner `sources/` (vidéos, audio, sous-titres).
- `repertoire/mes-ajouts.pgn` et `repertoire/mes-commentaires.json` sont écrits par la page et personnels : ne les envoyer sur GitHub, avec leurs traductions, que si l'utilisateur le demande.
