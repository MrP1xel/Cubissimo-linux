"""Compte en ligne : connexion par compte Google et temps gardés chez Firebase, avec la seule bibliothèque standard.

Tout ici bloque en attendant le réseau : à appeler hors du fil de l'interface.
Un joueur a un seul document, joueurs/<identifiant>, avec ses temps compressés. Voir docs/COMPTE.md.
"""
import base64
import gzip
import json
import os
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request

import sync

PROJECT = "cubissimo"
API_KEY = "AIzaSyDLZ25g3KtxCY6hBwhl3nl1kqqqpxBPz64"              # désigne le projet ; ce n'est pas un secret, les règles du serveur protègent les temps
AUTH = "https://identitytoolkit.googleapis.com/v1/accounts"
TOKEN = "https://securetoken.googleapis.com/v1/token"
STORE = "https://firestore.googleapis.com/v1"
CERTIFICATES = ("/etc/ssl/certs/ca-certificates.crt", "/etc/pki/tls/certs/ca-bundle.crt", "/etc/ssl/ca-bundle.pem")
MESSAGES = {
    "TOO_MANY_ATTEMPTS_TRY_LATER": "Trop d'essais : attends quelques minutes",
    "USER_DISABLED": "Ce compte est désactivé",
}
EXPIRED = {"TOKEN_EXPIRED", "USER_DISABLED", "USER_NOT_FOUND", "INVALID_REFRESH_TOKEN"}
PHOTO = 2_000_000       # taille lue au plus, en octets
CONFLICT = {"FAILED_PRECONDITION", "ALREADY_EXISTS", "ABORTED"}


class CloudError(Exception):
    """Le message est fait pour être affiché."""

    def __init__(self, message, code=""):
        super().__init__(message)
        self.code = code


class Offline(CloudError):
    pass


class SignedOut(CloudError):
    pass


class Cloud:
    def __init__(self, folder, project=PROJECT, key=API_KEY, auth=AUTH, token=TOKEN, store=STORE):
        self.file, self.photo_file = folder / "compte.json", folder / "compte.photo"
        self.project, self.key, self.auth, self.token_url, self.store = project, key, auth, token, store
        self.account = json.loads(self.file.read_text()) if self.file.exists() else None
        self.token, self.expires = None, 0.0
        self.looked = False            # profil déjà demandé à Firebase depuis le lancement

    available = bool(PROJECT and API_KEY)

    @property
    def email(self):
        return self.account["email"] if self.account else None

    @property
    def name(self):
        """Le nom du joueur, ou son adresse si Google n'a pas donné de nom."""
        return self.account.get("nom") or self.email if self.account else None

    @property
    def photo(self):
        return self.photo_file if self.account and self.photo_file.exists() else None

    # --- Compte ---

    def sign_in(self, google_token, nonce):
        self._open(self._identify(google_token, nonce), _claims(google_token))

    def _identify(self, google_token, nonce):
        proof = urllib.parse.urlencode({"id_token": google_token, "nonce": nonce, "providerId": "google.com"})
        return self._post(":signInWithIdp", postBody=proof, requestUri="http://localhost", returnSecureToken=True)

    def sign_out(self):
        self.account, self.token = None, None
        self.file.unlink(missing_ok=True)
        self.photo_file.unlink(missing_ok=True)

    def delete_account(self, google_token, nonce):
        """Efface les temps en ligne puis le compte. Ceux de l'appareil restent."""
        answer = self._identify(google_token, nonce)       # Firebase exige une connexion récente
        if answer["localId"] != self.account["uid"]:
            raise CloudError(f"Choisis le compte Google {self.email}")
        self._open(answer, _claims(google_token))
        self._commit({"delete": self._name()})
        self._post(":delete", idToken=self.token)
        self.sign_out()

    def _open(self, answer, claims):
        self.token, self.expires = answer["idToken"], time.monotonic() + int(answer["expiresIn"]) - 60
        self.photo_file.unlink(missing_ok=True)        # elle a pu changer
        self._keep({"email": answer["email"], "uid": answer["localId"], "jeton": answer["refreshToken"],
                    "nom": claims.get("name") or answer.get("displayName", ""),
                    "photo": claims.get("picture") or answer.get("photoUrl", "")})
        self.looked = False

    def load_profile(self):
        """Complète le nom et la photo, s'il en manque."""
        if not (self.account.get("nom") and self.account.get("photo")) and not self.looked:
            user = self._post(":lookup", idToken=self._valid_token())["users"][0]
            self.looked = True
            sources = [self.account, user, *user.get("providerUserInfo", [])]
            pick = lambda *keys: next((s[k] for s in sources for k in keys if s.get(k)), "")
            self._keep(self.account | {"nom": pick("nom", "displayName"), "photo": pick("photo", "photoUrl")})
        url = self.account["photo"].replace("http://", "https://", 1)
        if not url:
            raise CloudError("Google n'a pas donné de photo")
        if not self.photo_file.exists():
            try:
                with urllib.request.urlopen(url, timeout=15, context=_context()) as answer:
                    self.photo_file.write_bytes(answer.read(PHOTO))
            except (OSError, ValueError) as e:
                raise Offline(f"photo refusée : {e}") from e

    def _keep(self, account):
        self.account = account
        self.file.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.file.with_suffix(".tmp")
        tmp.unlink(missing_ok=True)
        with open(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as f:   # lisible par toi seul
            json.dump(self.account, f)
        tmp.replace(self.file)

    def _valid_token(self):
        if self.account is None:
            raise SignedOut("Connecte-toi à ton compte")
        if self.token is None or time.monotonic() > self.expires:
            form = urllib.parse.urlencode({"grant_type": "refresh_token", "refresh_token": self.account["jeton"]})
            try:
                answer = send(f"{self.token_url}?key={self.key}", form.encode(), "application/x-www-form-urlencoded")
            except CloudError as e:
                if e.code in EXPIRED:
                    self.sign_out()
                    raise SignedOut("Reconnecte-toi à ton compte") from e
                raise
            self.token, self.expires = answer["id_token"], time.monotonic() + int(answer["expires_in"]) - 60
            if answer["refresh_token"] != self.account["jeton"]:
                self._keep(self.account | {"jeton": answer["refresh_token"]})
        return self.token

    # --- Temps ---

    def exchange(self, solves, deleted):
        """Réunit nos temps et ceux du compte, des deux côtés. Rend le document commun."""
        for _ in range(5):
            remote, version = self._pull()
            if remote is not None:
                solves, deleted = sync.merge(solves, deleted, remote)
            document = sync.document(solves, deleted)
            if document == remote:
                return document
            data = gzip.compress(json.dumps(document, ensure_ascii=False, separators=(",", ":")).encode(), mtime=0)
            write = {"update": {"name": self._name(), "fields": {"temps": {"bytesValue": base64.b64encode(data).decode()}}},
                     "currentDocument": {"updateTime": version} if version else {"exists": False}}
            try:
                self._commit(write)
                return document
            except CloudError as e:
                if e.code not in CONFLICT:
                    raise                       # sinon un autre appareil vient d'écrire : on recommence avec ses temps
        raise CloudError("Synchronisation trop disputée, nouvel essai plus tard")

    def _name(self):
        return f"projects/{self.project}/databases/(default)/documents/joueurs/{self.account['uid']}"

    def _pull(self):
        token = self._valid_token()
        try:
            answer = send(f"{self.store}/{self._name()}", token=token)
        except CloudError as e:
            if e.code == "NOT_FOUND":
                return None, None
            raise
        return json.loads(gzip.decompress(base64.b64decode(answer["fields"]["temps"]["bytesValue"]))), answer["updateTime"]

    def _commit(self, write):
        token = self._valid_token()
        url = f"{self.store}/projects/{self.project}/databases/(default)/documents:commit"
        send(url, json.dumps({"writes": [write]}).encode(), token=token)

    # --- Réseau ---

    def _post(self, method, **body):
        return send(f"{self.auth}{method}?key={self.key}", json.dumps(body).encode())


def send(url, data=None, kind="application/json", token=None):
    headers = {"Content-Type": kind, "X-Firebase-Locale": "fr"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data, headers), timeout=15, context=_context()) as answer:
            return json.load(answer)
    except urllib.error.HTTPError as e:
        raise _explain(e) from e
    except (OSError, ValueError) as e:      # coupure, délai dépassé, page d'un portail Wi-Fi
        raise Offline("Pas de connexion à internet") from e


def _claims(google_token):
    """Le nom et la photo sont écrits dans la preuve d'identité. Firebase en vérifie la signature, pas nous."""
    try:
        payload = google_token.split(".")[1]
        return json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
    except (IndexError, ValueError):
        return {}


def _context():
    context = ssl.create_default_context()
    if not context.cert_store_stats()["x509_ca"]:       # version portable : les certificats sont rangés selon la distribution
        for path in filter(os.path.exists, CERTIFICATES):
            context.load_verify_locations(path)
            break
    return context


def _explain(error):
    try:
        details = json.load(error)["error"]
        # L'authentification met le code dans le message, Firestore dans le statut.
        word = details["message"].split()[0]
        code = word if word.isupper() and "_" in word else details.get("status", "")
    except (ValueError, KeyError, TypeError, IndexError):
        code = ""
    if error.code >= 500 or error.code == 429 and code not in MESSAGES:
        return Offline("Le service est indisponible, nouvel essai plus tard")
    return CloudError(MESSAGES.get(code, f"Erreur du service ({code or error.code})"), code)
