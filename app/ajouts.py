"""Ajoute ou retire des lignes dans repertoire/mes-ajouts.pgn, le fichier rempli par l'explorateur.

Une partie par ouverture : [Event] reprend le nom d'une ouverture existante pour la compléter, ou en
crée une nouvelle. Les autres fichiers du répertoire ne sont jamais modifiés.
"""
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
    # Écrit à côté puis remplace, pour ne jamais laisser un fichier à moitié écrit.
    temp = FILE.with_suffix(".tmp")
    temp.write_text("\n\n".join(str(g) for g in games) + "\n", encoding="utf-8")
    os.replace(temp, FILE)


def color_of(game):
    return "b" if game.headers.get("Black") == "Répertoire" else "w"


def add(name, color, moves, comment=""):
    name = re.sub(r'["\\]', "'", clean(name, 80))
    if not name or color not in ("w", "b") or not isinstance(moves, list) or not 0 < len(moves) <= 200:
        raise Refused("Ligne ou nom d'ouverture manquant.")
    board, parsed = chess.Board(), []
    for uci in moves:
        try:
            move = board.parse_uci(str(uci))
        except ValueError:
            raise Refused(f"Coup impossible : {uci}") from None
        parsed.append(move)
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
    if comment := clean(comment, 1000):
        node.comments = [comment]
    save(games)


def remove(name, color, epd, uci):
    """Retire un coup ajouté et toute sa suite, partout où il apparaît dans cette ouverture."""
    games, found = load(), False
    for game in games:
        if game.headers.get("Event") != name or color_of(game) != color:
            continue
        side = chess.WHITE if color == "w" else chess.BLACK
        nodes, stack = [], [game]
        while stack:
            node = stack.pop()
            if node.parent and node.move.uci() == uci and node.parent.board().epd() == epd:
                nodes.append(node)
            else:
                stack.extend(node.variations)
        for node in nodes:
            found, parent = True, node.parent
            parent.remove_variation(node)
            # Une réponse adverse restée sans suite n'apprend rien : elle part aussi.
            while parent.parent and not parent.variations and parent.parent.turn() != side:
                parent, last = parent.parent, parent
                parent.remove_variation(last)
    if not found:
        raise Refused("Ce coup n'est pas dans tes ajouts.")
    save(games)
