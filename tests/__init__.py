"""Les tests d'EloBot. Ils ne chargent aucun modèle et n'écrivent que dans un dossier temporaire :

    python -m unittest discover -t . -s tests       avec le Python du moteur (PolyStrata/terminal/.venv)

Un faux serveur répond à la place du vrai : aucune carte graphique n'est nécessaire.
"""
import atexit
import json
import os
import shutil
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

APP = Path(__file__).resolve().parents[1]
HOME = Path(tempfile.mkdtemp(prefix="elobot-tests-"))
atexit.register(shutil.rmtree, HOME, ignore_errors=True)
MODEL = {"service": "strata", "model": "essai-35b-a3b-q3_k", "loaded": True, "max_context": 65536, "images": True}


LIST = {"object": "list", "data": [{"id": MODEL["model"], "object": "model", "status": {"value": "loaded"}, "context_length": 65536}]}
asked: list[dict] = []                                # ce que les programmes essayés ont demandé au modèle
turns: list[dict] = []                                # ce qu'il répond, dans l'ordre : {"content": …} ou {"tool": nom, "input": {…}}


class _Fake(BaseHTTPRequestHandler):
    def do_POST(self) -> None:
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
        if self.path != "/v1/chat/completions":
            return self.do_GET()
        asked.append(body)
        turn = turns.pop(0) if turns and body.get("tools") else {"content": "Essai"}      # sans outils : la demande d'un titre
        delta = {"content": turn["content"]} if "content" in turn else {"tool_calls": [
            {"index": 0, "id": "appel_1", "type": "function", "function": {"name": turn["tool"], "arguments": json.dumps(turn["input"])}}]}
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        for d, end in ((delta, None), ({}, "stop" if "content" in turn else "tool_calls")):
            chunk = {"id": "essai", "object": "chat.completion.chunk", "model": MODEL["model"], "choices": [{"index": 0, "delta": d, "finish_reason": end}]}
            self.wfile.write(f"data: {json.dumps(chunk)}\n\n".encode())
        self.wfile.write(b"data: [DONE]\n\n")

    def do_GET(self) -> None:
        found = {"/health": MODEL, "/v1/models": LIST}.get(self.path)
        body = json.dumps(found or {}).encode()
        self.send_response(200 if found else 404)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_args) -> None:
        pass


server = ThreadingHTTPServer(("127.0.0.1", 0), _Fake)
threading.Thread(target=server.serve_forever, daemon=True).start()
# posé avant le premier import d'elobot : ses vraies discussions et son vrai serveur ne sont jamais touchés
os.environ.update(ELOBOT_DATA=str(HOME / "data"), ELOBOT_PORT=str(server.server_address[1]), PYTHONUTF8="1", PYTHONPATH=str(APP))
sys.path.insert(0, str(APP))
