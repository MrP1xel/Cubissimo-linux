"""Le vrai client contre les émulateurs Firebase. Usage : voir docs/COMPTE.md ; sans émulateur, rien n'est testé."""
import base64, hashlib, json, os, socket, sys, tempfile, threading, unittest, urllib.parse, urllib.request, uuid
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parents[1] / "src"))
import cloud, signin
from session import Session

AUTH, STORE = os.environ.get("FIREBASE_AUTH_EMULATOR_HOST"), os.environ.get("FIRESTORE_EMULATOR_HOST")

@unittest.skipUnless(AUTH and STORE, "émulateurs Firebase absents")
class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.email = f"{uuid.uuid4().hex}@example.com"
    def proof(self, email=None):                  # l'émulateur accepte une identité non signée
        email = email or self.email
        return json.dumps({"sub": email, "email": email, "email_verified": True, "name": "Zoé", "picture": "http://photo.test/z"}), "code"
    def device(self, name, *times):
        folder = Path(self.tmp.name) / name
        s = Session(folder)
        s.solves = [dict(date=f"2026-12-{d}T10:00:00", temps=t, mouvements=60, approximatif=False, manuel=False, coupure=False) for d, t in times]
        return s, cloud.Cloud(folder, "demo-cubissimo", "cle", f"http://{AUTH}/identitytoolkit.googleapis.com/v1/accounts",
                              f"http://{AUTH}/securetoken.googleapis.com/v1/token", f"http://{STORE}/v1")
    def swap(self, s, c): return s.absorb(c.exchange(s.solves, s.deleted))
    def fails(self, text, action, *a):
        with self.assertRaises(cloud.CloudError) as e: action(*a)
        self.assertIn(text, str(e.exception))

    def test_deux_appareils(self):
        (a, ca), (b, cb) = self.device("a", (20, 50.0)), self.device("b", (21, 40.0))
        self.fails("Connecte-toi", ca.exchange, [], {})
        ca.sign_in(*self.proof()); self.assertEqual((ca.email, ca.name, ca.photo), (self.email, "Zoé", None))
        old = {k: v for k, v in ca.account.items() if k not in ("nom", "photo")}; ca._keep(old); self.assertEqual(ca.name, self.email)
        self.fails("photo", ca.load_profile); self.assertEqual((ca.name, ca.account["photo"]), ("Zoé", "http://photo.test/z"))      # compte d'une version précédente
        self.assertEqual((Path(self.tmp.name) / "a/compte.json").stat().st_mode & 0o777, 0o600)
        cb.sign_in(*self.proof())
        self.assertFalse(self.swap(a, ca)); self.assertTrue(self.swap(b, cb)); self.assertTrue(self.swap(a, ca))
        self.assertEqual([s["temps"] for s in a.solves], [50.0, 40.0]); self.assertEqual(a.solves, b.solves)
        self.assertFalse(self.swap(a, ca))
        # Écriture simultanée : b écrit entre la lecture et l'écriture de a.
        b.penalize(b.solves[0], "+2"); a.delete(a.solves[1]); pull = ca._pull
        def late():
            ca._pull = pull; seen = pull(); cb.exchange(b.solves, b.deleted); return seen
        ca._pull = late; self.swap(a, ca); self.swap(b, cb)
        self.assertEqual(a.solves, b.solves); self.assertEqual([(s["temps"], s["penalite"]) for s in a.solves], [(50.0, "+2")])
        # Au lancement suivant, le jeton gardé suffit.
        again = self.device("a")[1]; self.assertEqual(again.email, self.email)
        self.assertEqual(len(again.exchange([], {})["resolutions"]), 1)
        # Un autre joueur ne peut ni lire ni écrire ces temps.
        other, co = self.device("c"); co.sign_in(*self.proof("x" + self.email)); co.account["uid"] = ca.account["uid"]
        with self.assertRaises(cloud.CloudError) as e: co.exchange([], {})
        self.assertEqual(e.exception.code, "PERMISSION_DENIED")
        self.fails("Choisis le compte", cb.delete_account, *self.proof("x" + self.email)); self.assertEqual(cb.email, self.email)
        cb.delete_account(*self.proof()); self.assertIsNone(cb.email); self.assertEqual(len(b.solves), 1)
        self.assertFalse((Path(self.tmp.name) / "b/compte.json").exists())
        with self.assertRaises(cloud.SignedOut): ca.token = None; ca.exchange([], {})
        self.assertIsNone(ca.email)

class Preuve(unittest.TestCase):
    def test_nom_et_photo(self):
        body = base64.urlsafe_b64encode(json.dumps({"name": "Zoé", "picture": "https://photo.test/z"}).encode()).decode().rstrip("=")
        self.assertEqual(cloud._claims(f"a.{body}.c")["picture"], "https://photo.test/z"); self.assertEqual(cloud._claims("rien"), {})

class Google(unittest.TestCase):
    """La connexion dans le navigateur, sans Google : on rejoue son retour."""
    PORT = 47611
    def identify(self, visit, cancelled=None):
        def browser(address):
            self.asked = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(address).query))
            threading.Thread(target=visit, args=(self.asked,), daemon=True).start()
        return signin.identify(browser, cancelled or threading.Event(), self.PORT)
    def post(self, **answer):
        try: return urllib.request.urlopen(f"http://localhost:{self.PORT}/retour", urllib.parse.urlencode(answer).encode()).read().decode()
        except urllib.error.HTTPError as e: return e.code
    def test_connexion(self):
        seen = []
        def visit(q):
            seen.append(urllib.request.urlopen(q["redirect_uri"]).read().decode())
            seen.append(self.post(state="autre", id_token="pirate")); self.post(state=q["state"], id_token="preuve")
        proof, nonce = self.identify(visit)
        self.assertEqual(proof, "preuve"); self.assertEqual(hashlib.sha256(nonce.encode()).hexdigest(), self.asked["nonce"])
        self.assertIn("location.hash", seen[0]); self.assertEqual(seen[1], 403)
    def test_refus_annulation_et_port_pris(self):
        with self.assertRaisesRegex(cloud.CloudError, "annulée"): self.identify(lambda q: self.post(state=q["state"], error="access_denied"))
        stop = threading.Event()
        with self.assertRaisesRegex(cloud.CloudError, "annulée"): self.identify(lambda q: stop.set(), stop)
        with socket.create_server(("127.0.0.1", self.PORT)), self.assertRaisesRegex(cloud.CloudError, "déjà utilisé"): self.identify(print)
    def test_hors_ligne(self):
        with tempfile.TemporaryDirectory() as folder:
            c = cloud.Cloud(Path(folder), "demo", "cle", "http://127.0.0.1:9/v1/accounts")
            with self.assertRaises(cloud.Offline): c.sign_in("preuve", "code")

if __name__ == "__main__": unittest.main()
