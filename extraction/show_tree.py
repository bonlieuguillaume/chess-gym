"""Affiche l'arbre des coups d'une vidéo de façon compacte : (minute:seconde) aux embranchements.

Usage : python show_tree.py positions.json
"""
import json
import sys

d = json.load(open(sys.argv[1], encoding="utf8"))
nodes = d["nodes"]
kids = {}
for n in nodes[1:]:
    kids.setdefault(n["parent"], []).append(n)
ply = {0: 0}
for n in nodes[1:]:
    ply[n["id"]] = ply[n["parent"]] + 1


def label(n, first):
    p = ply[n["id"]]
    num = f"{(p + 1) // 2}." if p % 2 else (f"{p // 2}..." if first else "")
    t = int(n["t"])
    return f"{num}{n['san']}({t // 60}:{t % 60:02d})" + ("?" if n.get("inferred") else "")


def show(i, indent, line, first):
    while True:
        ch = kids.get(i, [])
        if len(ch) != 1:
            break
        line += " " + label(ch[0], first)
        first, i = False, ch[0]["id"]
    print("  " * indent + line.strip())
    for c in ch:
        show(c["id"], indent + 1, label(c, True), False)


show(0, 0, "", True)
