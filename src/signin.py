"""Connexion avec un compte Google dans le navigateur.

Google renvoie directement la preuve d'identité à la page d'accueil d'un petit serveur local. Pas d'échange de code :
il demanderait un secret, qui n'a pas sa place dans un code public.
"""
import hashlib
import http.server
import secrets
import socket
import threading
import time
import urllib.parse

from cloud import CloudError

CLIENT = "388441168469-uh7rpn3tn72qdsu0rd7k60ejnung5j21.apps.googleusercontent.com"     # public, client « Web » du projet
PORT = 47610              # http://localhost:47610 est l'adresse de retour enregistrée chez Google
PAGE = "https://accounts.google.com/o/oauth2/v2/auth"
PATIENCE = 300            # secondes laissées pour choisir son compte
# La réponse de Google est après le # de l'adresse : le navigateur ne l'envoie pas, il faut la lire dans la page.
RETURN = """<!doctype html><html lang="fr"><meta charset="utf-8"><title>Cubissimo</title>
<body style="font:20px sans-serif;text-align:center;margin-top:20vh"><p id="t">Un instant…</p><script>
const answer = location.hash.slice(1), say = text => document.getElementById("t").textContent = text
history.replaceState(null, "", "/")
fetch("/retour", {method: "POST", body: answer}).then(r => r.ok ? r.text() : Promise.reject()).then(say)
  .catch(() => say("La connexion n'a pas abouti. Recommence depuis Cubissimo."))
</script>"""
DONE = "{} Tu peux fermer cette page et revenir dans Cubissimo."


class _Server(http.server.ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True


class _Server6(_Server):
    address_family = socket.AF_INET6


def identify(open_page, cancelled, port=PORT):
    """Ouvre la page de Google et attend le retour. Rend la preuve d'identité et son code à usage unique. Bloque."""
    answer, state, nonce = {}, secrets.token_urlsafe(24), secrets.token_urlsafe(24)

    class Return(http.server.BaseHTTPRequestHandler):
        timeout = 5

        def do_GET(self):
            if urllib.parse.urlsplit(self.path).path == "/":
                self.reply(RETURN, "text/html")
            else:
                self.send_error(404)

        def do_POST(self):
            size = int(self.headers.get("Content-Length") or 0)
            form = dict(urllib.parse.parse_qsl(self.rfile.read(min(size, 20_000)).decode("utf-8", "replace")))
            if not secrets.compare_digest(form.get("state", "").encode(), state.encode()):
                self.send_error(403)
                return
            self.reply(DONE.format("Connexion réussie." if "id_token" in form else "Connexion annulée."), "text/plain")
            answer.update(form)

        def reply(self, text, kind):
            body = text.encode()
            self.send_response(200)
            self.send_header("Content-Type", f"{kind}; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_):
            pass

    servers = _listen(Return, port)
    try:
        open_page(PAGE + "?" + urllib.parse.urlencode({
            "client_id": CLIENT, "redirect_uri": f"http://localhost:{port}", "response_type": "id_token",
            "scope": "openid email profile", "state": state, "nonce": hashlib.sha256(nonce.encode()).hexdigest(),
            "prompt": "select_account"}))
        limit = time.monotonic() + PATIENCE
        while not answer:
            if cancelled.wait(.1) or time.monotonic() > limit:
                raise CloudError("Connexion annulée")
    finally:
        for server in servers:
            server.shutdown()
            server.server_close()
    if "id_token" not in answer:
        raise CloudError("Connexion annulée")
    return answer["id_token"], nonce


def _listen(handler, port):
    """localhost désigne 127.0.0.1 ou ::1 selon le navigateur. Le second peut manquer."""
    servers = []
    for kind, address in ((_Server, "127.0.0.1"), (_Server6, "::1")):
        try:
            servers.append(kind((address, port), handler))
        except OSError as e:
            if not servers:
                raise CloudError(f"Le port {port} est déjà utilisé par un autre programme") from e
    for server in servers:
        threading.Thread(target=server.serve_forever, args=(.1,), daemon=True).start()
    return servers
