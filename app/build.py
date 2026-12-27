"""Construit app/chess-gym.html, une page autonome, à partir de repertoire/*.pgn.

Format attendu des PGN :
- [Event] = nom de l'ouverture, [Site] = lien de la vidéo ;
- commentaire « [t=secondes] texte français » après le coup expliqué ;
- [Black "Répertoire"] = on joue les noirs ; sinon, on joue les blancs ;
- coup du joueur marqué $2, $4 ou $6 = coup déconseillé ;
- plusieurs coups du joueur dans une même position = tous acceptés.
repertoire/mes-ajouts.pgn est écrit par l'explorateur : chaque partie y complète l'ouverture de même nom
(et de même couleur), ou en crée une nouvelle.
repertoire/mes-commentaires.json contient les commentaires écrits dans l'explorateur :
couleur du répertoire → position (EPD) → coup → texte.
Le fichier repertoire/README.md (choix d'ouverture) est affiché sous l'échiquier.
"""
import json
import os
import re
import sys
from pathlib import Path

import chess
import chess.pgn
import chess.svg

APP = Path(__file__).resolve().parent
REPERTOIRE = Path(os.environ.get("CHESS_GYM_REPERTOIRE", APP.parent / "repertoire"))  # la variable sert aux essais
OWN_FILE = "mes-ajouts.pgn"
NOTES = REPERTOIRE / "mes-commentaires.json"
LEGAL = {}  # coups légaux déjà calculés, pour reconstruire vite quand le serveur tourne
BAD = {chess.pgn.NAG_MISTAKE, chess.pgn.NAG_BLUNDER, chess.pgn.NAG_DUBIOUS_MOVE}

# Coups adverses courants, pour que les surprises du mode général restent crédibles au début.
# Ailleurs, la surprise est un coup légal quelconque.
COMMON = {
    "": "e4 d4 Nf3 c4 g3 b3 f4 Nc3",
    "e4 d5": "exd5 e5 Nc3 d3 Nf3 d4",
    "e4 d5 exd5 Qxd5": "Nc3 d4 Nf3 c4 Qf3",
    "d4 d5": "c4 Nf3 Bf4 Nc3 e3 Bg5 g3 e4",
    "d4 d5 c4 c6": "Nf3 Nc3 cxd5 e3 g3 Bf4 c5",
    "e4": "e5 c5 e6 c6 d5 d6 Nf6 g6 Nc6 b6 a6",
    "e4 e5 Nf3": "Nc6 Nf6 d6 Bc5 f6 Qf6 Qe7 d5 f5",
    "e4 e5 Nf3 Nc6 d4": "exd4 d6 Nxd4 f6 Nf6 Bd6",
    "e4 e5 Nf3 Nc6 d4 exd4 Nxd4": "Nf6 Bc5 Nxd4 Qh4 Bb4+ Qf6 d6 Nge7 g6",
}


def explain(node):
    """Texte français et horodatage du commentaire d'un coup."""
    text = " ".join(node.comments)
    t = re.search(r"\[t=(\d+)\]", text)
    text = re.sub(r"\s+", " ", re.sub(r"\[t=\d+\]", "", text)).strip()
    return {"text": text, "t": int(t[1]) if t else None}


def describe(board):
    """Coups légaux d'une position : notation et position obtenue."""
    key = board.epd()
    if key not in LEGAL:
        legal = {}
        for move in board.legal_moves:
            after = board.copy(stack=False)
            after.push(move)
            legal[move.uci()] = [board.san(move), after.epd()]
        LEGAL[key] = {"legal": legal, "check": board.is_check(), "mate": board.is_checkmate()}
    return LEGAL[key]


def add_position(positions, board):
    key = board.epd()
    if key not in positions:
        positions[key] = {**describe(board), "book": {}}
    return positions[key]


def add_game(game, chapter, color, positions, own=False):
    def walk(node):
        board = node.board()
        pos = add_position(positions, board)
        for child in node.variations:
            uci = child.move.uci()
            bad = board.turn == color and bool(BAD & child.nags)
            info = explain(child)
            if bad:
                line, n = [], child
                while n.variations:
                    n = n.variations[0]
                    line.append({"san": n.san(), **explain(n)})
                info["refutation"] = line
            entry = pos["book"].setdefault(uci, {})
            old = entry.get(chapter)
            if old and old["text"]:  # même position atteinte deux fois dans le fichier
                info = {**info, "text": old["text"], "t": old["t"]}
            if not (own and old and not old["bad"] and not old.get("own")):  # un ajout ne remplace pas l'existant
                entry[chapter] = {**info, "bad": bad, **({"own": True} if own else {})}
            if not bad:
                walk(child)

    walk(game)


def find_cases(game, color):
    """Premier embranchement adverse du chapitre : ce sont les cas qu'on peut travailler seuls."""
    node = game
    while node.variations:
        if node.turn() != color and len(node.variations) > 1:
            return {
                "epd": node.board().epd(),
                "number": node.board().fullmove_number,
                "moves": [c.move.uci() for c in node.variations],
                "path": [m.uci() for m in node.board().move_stack],
            }
        node = node.variations[0]
    return None


def read_notes():
    return json.loads(NOTES.read_text(encoding="utf-8")) if NOTES.exists() else {}


def read_choices():
    """Découpe repertoire/README.md en blocs simples : titres, paragraphes, listes et tableaux."""
    path = REPERTOIRE / "README.md"
    blocks = []
    if not path.exists():
        return blocks
    new = True
    for raw in path.read_text(encoding="utf-8-sig").splitlines():
        line = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", raw.strip())
        if not line:
            new = True
            continue
        if m := re.match(r"(#+) (.*)", line):
            kind, cells = f"h{min(len(m[1]), 4)}", [m[2]]
        elif m := re.match(r"[-*] (.*)", line):
            kind, cells = "ul", [m[1]]
        elif m := re.match(r"\d+\. (.*)", line):
            kind, cells = "ol", [m[1]]
        elif line.startswith("|"):
            kind, cells = "table", [c.strip() for c in line.strip("|").split("|")]
            if all(re.fullmatch(r":?-+:?", c) for c in cells):
                continue
        else:
            kind, cells = "p", [line]
        last = blocks[-1] if blocks else None
        if not new and last and last["kind"] == kind and kind in ("ul", "ol", "table"):
            last["rows"].append(cells)
        elif not new and last and last["kind"] in ("p", "ul", "ol") and kind == "p":
            last["rows"][-1][0] += " " + line  # suite d'un paragraphe ou d'un élément
        else:
            blocks.append({"kind": kind, "rows": [cells]})
        new = False
    return blocks


def build():
    chapters, positions, texts = [], {}, set()
    warnings = []
    for path in sorted(REPERTOIRE.glob("*.pgn"), key=lambda p: (p.name == OWN_FILE, p.name)):  # les ajouts en dernier
        with open(path, encoding="utf-8-sig") as f:
            while (game := chess.pgn.read_game(f)) is not None:
                if game.errors:
                    sys.exit(f"{path.name} : {game.errors[0]}")
                own = path.name == OWN_FILE
                black = game.headers.get("Black", "").strip().lower() == "répertoire"
                color = chess.BLACK if black else chess.WHITE
                name = game.headers.get("Event", path.stem)
                chapter = len(chapters)
                if own:
                    same = (i for i, c in enumerate(chapters) if (c["name"], c["color"]) == (name, "b" if black else "w"))
                    chapter = next(same, chapter)
                add_game(game, chapter, color, positions, own)
                if chapter < len(chapters):
                    continue
                chapters.append({
                    "name": name,
                    "url": game.headers.get("Site", ""),
                    "color": "b" if black else "w",
                    "cases": find_cases(game, color),
                })
    if not chapters:
        sys.exit("Aucun répertoire trouvé dans repertoire/*.pgn")

    for color, by_position in read_notes().items():
        for epd, by_move in by_position.items():
            for uci, note in by_move.items():
                for i, info in positions.get(epd, {"book": {}})["book"].get(uci, {}).items():
                    if chapters[i]["color"] == color:
                        info["note"] = note
                        texts.add(note)

    for i, chapter in enumerate(chapters):  # les réponses adverses ajoutées à l'embranchement sont des cas aussi
        if cases := chapter["cases"]:
            replies = positions[cases["epd"]]["book"].items()
            cases["moves"] += [u for u, entry in replies if i in entry and u not in cases["moves"]]

    for pos in positions.values():
        for entry in pos["book"].values():
            for info in entry.values():
                texts.update(x["text"] for x in [info, *info.get("refutation", [])] if x["text"])

    choices = read_choices()
    texts.update(cell for b in choices for row in b["rows"] for cell in row if cell)

    for line, replies in COMMON.items():
        board = chess.Board()
        for san in line.split():
            board.push_san(san)
        if board.epd() in positions:
            positions[board.epd()]["common"] = [board.parse_san(s).uci() for s in replies.split()]

    translations = json.loads((APP / "traductions.json").read_text(encoding="utf-8"))
    missing = sorted(texts - translations.keys())
    warnings += [f"traduction manquante : {t}" for t in missing]

    data = {
        "start": chess.Board().epd(),
        "chapters": chapters,
        "positions": positions,
        "choices": choices,
        "translations": {t: translations[t] for t in sorted(texts & translations.keys())},
        "pieces": {s: chess.svg.piece(chess.Piece.from_symbol(s)) for s in "KQRBNPkqrbnp"},
    }
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    html = (APP / "template.html").read_text(encoding="utf-8").replace("/*DATA*/null", payload)
    (APP / "chess-gym.html").write_text(html, encoding="utf-8")
    return chapters, positions, warnings


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    chapters, positions, warnings = build()
    print(f"{len(chapters)} ouverture(s), {len(positions)} positions")
    for w in warnings:
        print("Attention :", w)
