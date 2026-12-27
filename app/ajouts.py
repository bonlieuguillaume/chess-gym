"""Enregistre ce que l'explorateur modifie : les lignes ajoutées (repertoire/mes-ajouts.pgn) et les
commentaires sur n'importe quel coup (repertoire/mes-commentaires.json).

Une partie par ouverture : [Event] reprend le nom d'une ouverture existante pour la compléter, ou en
crée une nouvelle. Les autres fichiers du répertoire ne sont jamais modifiés.
"""
import json
import os
import re

import chess
import chess.pgn

import build

FILE = build.REPERTOIRE / build.OWN_FILE


class Refused(ValueError):
    """Demande invalide ; le message est montré à l'utilisateur."""


def clean(text, limit):
    text = re.sub(r"\[t=\d+\]", "", str(text or "")).replace("{", "(").replace("}", ")")
    return re.sub(r"\s+", " ", text).strip()[:limit]


def load():
    games = []
    if FILE.exists():
        with open(FILE, encoding="utf-8-sig") as f:
            while (game := chess.pgn.read_game(f)) is not None:
                if game.errors:
                    raise Refused(f"{FILE.name} : {game.errors[0]}")
                games.append(game)
    return games


def save(games):
    games = [g for g in games if g.variations]
    if not games:
        FILE.unlink(missing_ok=True)
        return
    write(FILE, "\n\n".join(str(g) for g in games) + "\n")


def write(path, text):
    """Écrit à côté puis remplace, pour ne jamais laisser un fichier à moitié écrit."""
    temp = path.with_suffix(".tmp")
    temp.write_text(text, encoding="utf-8")
    os.replace(temp, path)


def color_of(game):
    return "b" if game.headers.get("Black") == "Répertoire" else "w"


def add(name, color, moves, comment=""):
    name = re.sub(r'["\\]', "'", clean(name, 80))
    if not name or color not in ("w", "b") or not isinstance(moves, list) or not 0 < len(moves) <= 200:
        raise Refused("Ligne ou nom d'ouverture manquant.")
    board, parsed, before = chess.Board(), [], None
    for uci in moves:
        try:
            move = board.parse_uci(str(uci))
        except ValueError:
            raise Refused(f"Coup impossible : {uci}") from None
        parsed.append(move)
        before = board.epd()
        board.push(move)
    if board.turn == (chess.WHITE if color == "w" else chess.BLACK):
        raise Refused("La ligne doit se terminer par un de tes coups.")
    games = load()
    game = next((g for g in games if g.headers.get("Event") == name and color_of(g) == color), None)
    if game is None:
        game = chess.pgn.Game()
        game.headers.clear()
        me, other = "Répertoire", "Adversaire"
        for key, value in {"Event": name, "Site": "?", "Date": "????.??.??", "Round": "?", "White": me if color == "w" else other,
                           "Black": other if color == "w" else me, "Result": "*"}.items():
            game.headers[key] = value
        games.append(game)
    node = game
    for move in parsed:
        node = node.variation(move) if node.has_variation(move) else node.add_variation(move)
    save(games)
    if clean(comment, 1000):
        note(color, before, parsed[-1].uci(), comment)


def matches(game, epd, uci):
    """Les coups d'une partie joués dans cette position, sans descendre sous un coup trouvé."""
    found, stack = [], [game]
    while stack:
        node = stack.pop()
        if node.parent and node.move.uci() == uci and node.parent.board().epd() == epd:
            found.append(node)
        else:
            stack.extend(node.variations)
    return found


def note(color, epd, uci, text):
    """Écrit le commentaire d'un coup, ou l'efface si le texte est vide."""
    board = chess.Board()
    try:
        board.set_epd(str(epd))
        board.parse_uci(str(uci))
    except ValueError:
        raise Refused("Coup ou position invalide.") from None
    if color not in ("w", "b"):
        raise Refused("Couleur invalide.")
    epd, text = board.epd(), clean(text, 1000)
    notes = build.read_notes()
    moves = notes.setdefault(color, {}).setdefault(epd, {})
    moves[uci] = text
    # Un commentaire vide n'est pas gardé, ni les positions et couleurs qui n'en ont plus.
    notes = {c: kept for c, by in notes.items() if (kept := {e: k for e, m in by.items() if (k := {u: t for u, t in m.items() if t})})}
    if notes:
        write(build.NOTES, json.dumps(notes, ensure_ascii=False, indent=1, sort_keys=True) + "\n")
    else:
        build.NOTES.unlink(missing_ok=True)
    # Les premiers ajouts gardaient leur commentaire dans le PGN : le nouveau le remplace.
    games, changed = load(), False
    for game in games:
        for node in matches(game, epd, uci) if color_of(game) == color else []:
            if node.comments:
                node.comments, changed = [], True
    if changed:
        save(games)


def remove(name, color, epd, uci):
    """Retire un coup ajouté et toute sa suite, partout où il apparaît dans cette ouverture."""
    games, found = load(), False
    for game in games:
        if game.headers.get("Event") != name or color_of(game) != color:
            continue
        side = chess.WHITE if color == "w" else chess.BLACK
        for node in matches(game, epd, uci):
            found, parent = True, node.parent
            parent.remove_variation(node)
            # Une réponse adverse restée sans suite n'apprend rien : elle part aussi.
            while parent.parent and not parent.variations and parent.parent.turn() != side:
                parent, last = parent.parent, parent
                parent.remove_variation(last)
    if not found:
        raise Refused("Ce coup n'est pas dans tes ajouts.")
    save(games)
