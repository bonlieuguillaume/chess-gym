"""Lit l'échiquier (style Chess.com) dans une vidéo et reconstruit l'arbre des coups joués.

Usage : python read_board.py video.mp4 positions.json
Chaque changement de position est relié à une position déjà vue par des coups légaux.
"""
import json
import subprocess
import sys
from pathlib import Path

import chess
import numpy as np

from board_grid import find_grid

SQ = 45  # taille d'une case après mise à l'échelle
N = 8 * SQ
GLYPHS = "RNBQKBNR"


def frames(path, grid, fps=4):
    x, y, size = (round(2 * v) for v in grid)  # agrandi 2 fois : cadrage au demi-pixel
    cmd = ["ffmpeg", "-v", "error", "-i", path, "-vf",
           f"fps={fps},scale=1280:720,crop={size}:{size}:{x}:{y}:exact=1,scale={N}:{N}",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE)
    i = 0
    while len(buf := p.stdout.read(N * N * 3)) == N * N * 3:
        yield i / fps, np.frombuffer(buf, np.uint8).reshape(N, N, 3).astype(np.int16)
        i += 1
    p.wait()


def masks(img, r, c):
    s = img[r * SQ + 3:(r + 1) * SQ - 3, c * SQ + 3:(c + 1) * SQ - 3]
    white = s.min(axis=2) > 228
    black = (s.max(axis=2) < 115) & (s.max(axis=2) - s.min(axis=2) < 25)
    return white, black


def learn(img):
    """Modèles des pièces, appris sur une image de la position de départ."""
    t = {}
    for c, g in enumerate(GLYPHS):
        t.setdefault(g, []).append(masks(img, 7, c)[0])
        t.setdefault(g.lower(), []).append(masks(img, 0, c)[1])
    for c in range(8):
        t.setdefault("P", []).append(masks(img, 6, c)[0])
        t.setdefault("p", []).append(masks(img, 1, c)[1])
    return t


def templates():
    """Pièces « Neo » de Chess.com, gardées dans pieces.npz (la casse devient un préfixe)."""
    with np.load(Path(__file__).with_name("pieces.npz")) as z:
        return {k[1] if k[0] == "b" else k[1].upper(): list(z[k]) for k in z.files}


def read(img, templates):
    """Renvoie (placement FEN, confiance minimale)."""
    b = chess.Board(None)
    conf = 1.0
    for r in range(8):
        for c in range(8):
            w, k = masks(img, r, c)
            if max(w.mean(), k.mean()) < 0.10:
                continue
            m, up = (w, True) if w.mean() > k.mean() else (k, False)
            best = sorted(((max((m & t).sum() / max((m | t).sum(), 1) for t in ts), g)
                           for g, ts in templates.items() if g.isupper() == up), reverse=True)
            conf = min(conf, best[0][0])
            b.set_piece_at(chess.square(c, 7 - r), chess.Piece.from_symbol(best[0][1]))
    return b.board_fen(), conf


def diff(fen, cells):
    return sum(x != y for x, y in zip(expand(fen), cells))


def expand(fen):
    return "".join("." * int(ch) if ch.isdigit() else ch for ch in fen if ch != "/")


def link(boards, target, maxply=3):
    """Plus court chemin légal depuis une position connue (la plus récente d'abord).

    Un coup change au plus 4 cases : on élague tout ce qui est trop loin de la cible.
    """
    cells = expand(target)
    known = [(i, b, diff(b.board_fen(), cells)) for i, b in reversed(list(enumerate(boards)))]
    for depth in range(1, maxply + 1):
        layer = [(i, b, []) for i, b, d in known if d <= 4 * depth]
        for left in range(depth - 1, -1, -1):
            nxt = []
            for i, b, path in layer:
                for mv in b.legal_moves:
                    # le coup doit arriver sur, ou quitter, une case qui diffère de la cible
                    nb = b.copy(stack=False)
                    nb.push(mv)
                    d = diff(nb.board_fen(), cells)
                    if d == 0:
                        return i, path + [mv]
                    # hors roque et prise en passant, un coup corrige au plus 2 cases
                    if left and d <= 2 * left + 1:
                        nxt.append((i, nb, path + [mv]))
            layer = nxt
    return None


def read_runs(video):
    """Suite des positions affichées, avec leur début et leur fin en secondes."""
    runs, tpl, prev = [], templates(), None
    for t, board in frames(video, find_grid(video)):
        if prev is not None and np.abs(board - prev).max() < 40 and runs:
            runs[-1]["end"] = t
            continue
        prev = board
        fen, conf = read(board, tpl)
        if runs and runs[-1]["fen"] == fen:
            runs[-1]["end"] = t
            runs[-1]["conf"] = max(runs[-1]["conf"], conf)
        else:
            runs.append({"start": t, "end": t, "fen": fen, "conf": conf})
    return runs


def main(video, out):
    cache = Path(out).with_suffix(".runs.json")
    if cache.exists():
        runs = json.loads(cache.read_text())
    else:
        runs = read_runs(video)
        cache.write_text(json.dumps(runs))
    nodes = [{"id": 0, "parent": None, "san": None, "t": 0.0, "visits": [0.0]}]
    boards = [chess.Board()]
    index = {boards[0].board_fen(): 0}
    lost = []
    for r in runs:
        if r["fen"] in index:
            nodes[index[r["fen"]]]["visits"].append(r["start"])
            continue
        # 3 coups d'affilée : seulement pour l'ouverture jouée vite au début de la vidéo.
        # Ensuite, c'est presque toujours une pièce cachée par une flèche ou une case coloriée.
        found = link(boards, r["fen"], 3 if len(boards) < 8 else 2) if r["conf"] > 0.2 and r["end"] - r["start"] >= 0.5 else None
        if not found:
            lost.append(r)
            continue
        i, path = found
        for mv in path:
            nb = boards[i].copy(stack=False)
            san = nb.san(mv)
            nb.push(mv)
            j = index.get(nb.board_fen())
            if j is None:
                j = len(boards)
                boards.append(nb)
                index[nb.board_fen()] = j
                nodes.append({"id": j, "parent": i, "san": san, "t": r["start"],
                              "inferred": len(path) > 1, "visits": [r["start"]]})
            i = j
    json.dump({"nodes": nodes, "lost": lost}, open(out, "w", encoding="utf8"), indent=1)

    def line(i):
        s = []
        while i:
            s.append(nodes[i]["san"])
            i = nodes[i]["parent"]
        return s[::-1]
    print("runs", len(runs), "noeuds", len(nodes), "non reliés", len(lost))
    for n in nodes[1:]:
        l = line(n["id"])
        txt = " ".join((f"{k//2+1}." if k % 2 == 0 else "") + s for k, s in enumerate(l))
        print(f"{int(n['t'])//60}:{int(n['t'])%60:02d}{' ?' if n['inferred'] else ''} | {txt}")
    slow = [r for r in lost if r["end"] - r["start"] >= 1]
    print("non reliés de 1 s ou plus :", len(slow))
    for r in slow[:40]:
        print(f"{int(r['start'])//60}:{int(r['start'])%60:02d} {r['end']-r['start']:.1f}s {r['conf']:.2f} {r['fen']}")


if __name__ == "__main__":
    main(*sys.argv[1:3])
