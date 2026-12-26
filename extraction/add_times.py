"""Ajoute [t=secondes] aux commentaires d'un PGN, d'après le premier passage de la position dans la vidéo.

Usage : python add_times.py brouillon.pgn positions.json sortie.pgn
Un commentaire qui a déjà [t=…] ou qui contient « Choix personnel » n'est pas modifié.
"""
import json
import sys

import chess.pgn


def main(src, positions, dst):
    game = chess.pgn.read_game(open(src, encoding="utf8"))
    if game.errors:
        sys.exit(f"{src} : {game.errors}")
    data = json.load(open(positions, encoding="utf8"))
    times = {}
    boards = {0: chess.Board()}
    for n in data["nodes"]:
        if n["parent"] is not None:
            b = boards[n["parent"]].copy(stack=False)
            b.push_san(n["san"])
            boards[n["id"]] = b
        times.setdefault(boards[n["id"]].board_fen(), n["t"])
    for r in data["lost"]:
        times.setdefault(r["fen"], r["start"])

    def walk(node):
        for ch in node.variations:
            text = " ".join(ch.comments)
            t = times.get(ch.board().board_fen())
            if text and "[t=" not in text and "Choix personnel" not in text and t is not None:
                ch.comments = [f"[t={int(t)}] {text}"]
            walk(ch)

    walk(game)
    with open(dst, "w", encoding="utf8", newline="\n") as f:
        f.write(game.accept(chess.pgn.StringExporter(columns=100)) + "\n")


if __name__ == "__main__":
    main(*sys.argv[1:4])
