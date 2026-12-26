"""Vérifie un répertoire PGN : légalité, présence à l'écran, une seule réponse blanche par position,
sauf les coups dont le commentaire contient « Autre choix » (alternative proposée par la vidéo).

Un coup absent de la vidéo est admis si son commentaire contient « Choix personnel ».

Usage : python check_repertoire.py repertoire.pgn positions.runs.json
"""
import json
import re
import sys

import chess.pgn

BAD = {chess.pgn.NAG_MISTAKE, chess.pgn.NAG_BLUNDER, chess.pgn.NAG_DUBIOUS_MOVE}


def main(pgn, runs_path):
    game = chess.pgn.read_game(open(pgn, encoding="utf8"))
    seen = {}
    for r in json.load(open(runs_path, encoding="utf8")):
        seen.setdefault(r["fen"], []).append((r["start"], r["end"]))
    errors = [str(e) for e in game.errors]
    count, replies, leaves = 0, {}, 0

    def walk(node, bad):
        nonlocal count, leaves
        if not node.variations and not bad:
            leaves += 1
        for ch in node.variations:
            count += 1
            b = node.board()
            name = f"{b.fullmove_number}{'.' if b.turn else '...'}{b.san(ch.move)}"
            now_bad = bad or (b.turn and bool(BAD & ch.nags))
            if b.turn and not now_bad and not any("Autre choix" in c for c in ch.comments):
                replies.setdefault(b.epd(), set()).add(b.san(ch.move))
            spans = seen.get(ch.board().board_fen())
            if not spans and any("Choix personnel" in c for c in ch.comments):
                print(f"{name} : choix personnel, hors vidéo")
            elif not spans:
                errors.append(f"{name} : position jamais vue à l'écran")
            m = re.search(r"\[t=(\d+)\]", " ".join(ch.comments))
            if m and spans and not any(s - 8 <= int(m[1]) <= e + 3 for s, e in spans):
                errors.append(f"{name} : t={m[1]} mais vu à {[round(s) for s, _ in spans][:6]}")
            walk(ch, now_bad)

    walk(game, False)
    errors += [f"plusieurs réponses blanches {v} dans {k}" for k, v in replies.items() if len(v) > 1]
    print(f"{count} coups, {len(replies)} positions où les blancs doivent répondre, {leaves} fins de ligne")
    print("\n".join(errors) or "Aucune anomalie")
    return bool(errors)


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:3]))
