"""Sert l'interface sur ce PC seulement, pour que l'explorateur puisse compléter le répertoire.

Lancé par jouer.bat. La page est reconstruite à chaque ouverture ou rechargement.
"""
import json
import sys
import threading
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import chess

import ajouts
import build

PORT = 8765  # fixe : le navigateur range les réglages de la page par adresse
LOCK = threading.Lock()


class Handler(BaseHTTPRequestHandler):
    def reply(self, code, body, kind="application/json"):
        data = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", f"{kind}; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def local(self):
        """Refuse les demandes venues d'un autre site ouvert dans le navigateur."""
        host = f"127.0.0.1:{self.server.server_port}"
        if self.headers.get("Host") != host or self.headers.get("Origin", f"http://{host}") != f"http://{host}":
            self.reply(403, {"error": "Accès refusé."})
            return False
        return True

    def do_GET(self):
        if not self.local():
            return
        url = urlparse(self.path)
        if url.path == "/":
            try:
                with LOCK:
                    build.build()
                    page = (build.APP / "chess-gym.html").read_bytes()
            except (SystemExit, Exception) as e:
                return self.reply(500, f"Répertoire illisible : {e}".encode(), "text/plain")
            self.reply(200, page, "text/html")
        elif url.path == "/ping":
            self.reply(200, {"app": "chess-gym"})
        elif url.path == "/coups":
            try:
                board = chess.Board()
                board.set_epd(parse_qs(url.query)["epd"][0])
                if not board.is_valid():
                    raise ValueError
            except (KeyError, ValueError):
                return self.reply(400, {"error": "Position invalide."})
            self.reply(200, build.describe(board))
        else:
            self.reply(404, {"error": "Page inconnue."})

    def do_POST(self):
        if not self.local():
            return
        try:
            size = int(self.headers.get("Content-Length", 0))
            if self.headers.get("Content-Type") != "application/json" or not 0 < size < 100_000:
                raise ajouts.Refused("Demande invalide.")
            q = json.loads(self.rfile.read(size))
            with LOCK:
                if self.path == "/ajouter":
                    ajouts.add(q["name"], q["color"], q["moves"], q.get("comment"))
                elif self.path == "/retirer":
                    ajouts.remove(q["name"], q["color"], q["epd"], q["uci"])
                else:
                    return self.reply(404, {"error": "Page inconnue."})
        except ajouts.Refused as e:
            return self.reply(400, {"error": str(e)})
        except (KeyError, TypeError, ValueError):
            return self.reply(400, {"error": "Demande invalide."})
        except OSError as e:
            return self.reply(500, {"error": f"Écriture impossible : {e}"})
        self.reply(200, {"ok": True})

    def log_message(self, *args):
        pass


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = False  # sous Windows, True laisserait deux serveurs sur le même port


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    port = int(sys.argv[1]) if len(sys.argv) > 1 else PORT
    # Au port habituel, on passe par ouvrir.html, qui transmet les réglages de l'ancienne page.
    address = (build.APP / "ouvrir.html").as_uri() if port == PORT else f"http://127.0.0.1:{port}/"
    try:
        server = Server(("127.0.0.1", port), Handler)
    except OSError:
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/ping", timeout=5) as r:
                assert json.load(r)["app"] == "chess-gym"
        except Exception:
            input(f"Un autre programme utilise déjà l'adresse 127.0.0.1:{port}. Ferme-le, puis relance jouer.bat.")
            sys.exit(1)
        webbrowser.open(address)  # déjà lancé : on rouvre seulement la page
        return
    print("chess-gym est ouvert dans le navigateur.")
    print("Garde cette fenêtre ouverte pendant que tu joues, puis ferme-la.")
    if "--sans-ouvrir" not in sys.argv:
        webbrowser.open(address)
    server.serve_forever()


if __name__ == "__main__":
    main()
