"""Ablauf: python bot.py video | zahlen | seite | posten"""
import base64, datetime as dt, hashlib, html, json, os, shutil, sys, time
from pathlib import Path
from zoneinfo import ZoneInfo
import requests

API = os.environ.get("IG_API", "https://graph.instagram.com"); V = os.environ.get("IG_VERSION", "v25.0")
D = Path("daten"); POSTS, STATS, TOK = D / "videos.json", D / "zahlen.json", D / "schluessel.enc"
HEUTE = dt.datetime.now(ZoneInfo("Europe/Berlin")).date(); NR = (HEUTE - dt.date(2026, 12, 29)).days
WAIT = float(os.environ.get("IG_WAIT", 10))


class Fehler(Exception): pass


def load(p, default): return json.loads(p.read_text("utf8")) if p.exists() else default
def save(p, x): p.parent.mkdir(exist_ok=True); p.write_text(json.dumps(x, ensure_ascii=False, indent=1), "utf8")


def call(method, path, **params):
    """Fehlertexte enthalten nie die Adresse, weil darin der Schlüssel steckt."""
    try: r = requests.request(method, API + path, params=params if method == "GET" else None, data=params if method == "POST" else None, timeout=60)
    except requests.RequestException as e: raise Fehler(f"Instagram ist nicht erreichbar ({type(e).__name__})") from None
    try: j = r.json()
    except ValueError: j = {}
    if r.status_code >= 400 or "error" in j:
        e = j.get("error", {}); raise Fehler(f"Instagram meldet {r.status_code}: {e.get('message', 'unbekannter Fehler') if isinstance(e, dict) else e}")
    return j


def token():
    """Der Schlüssel gilt 60 Tage. Er wird wöchentlich erneuert und nur verschlüsselt gespeichert.
    Entschlüsseln kann ihn nur, wer das GitHub-Secret IG_TOKEN kennt."""
    from cryptography.fernet import Fernet, InvalidToken
    first = os.environ.get("IG_TOKEN", "").strip()
    if not first: return None
    f = Fernet(base64.urlsafe_b64encode(hashlib.sha256(b"satisfying-bot" + first.encode()).digest())); st = None
    if TOK.exists():
        try: st = json.loads(f.decrypt(TOK.read_bytes()))
        except InvalidToken: pass  # neues Secret eingetragen
    if st is None: st = {"t": first, "am": time.time()}; TOK.write_bytes(f.encrypt(json.dumps(st).encode()))
    if time.time() - st["am"] > 7 * 86400:
        try:
            st = {"t": call("GET", "/refresh_access_token", grant_type="ig_refresh_token", access_token=st["t"])["access_token"], "am": time.time()}
            TOK.write_bytes(f.encrypt(json.dumps(st).encode()))
        except Fehler as e: print("::warning::Schlüssel konnte nicht erneuert werden:", e)
    print("::add-mask::" + st["t"]); return st["t"]


def video():
    from video import Video
    cfg = load(Path("einstellungen.json"), {}); l = cfg.get("sprache", "de"); v = Video(NR, l, cfg.get("hashtags_" + l, "")); v.render("video.mp4")
    save(Path("seite/heute.json"), {"nr": NR, "datum": str(HEUTE), "motiv": v.motiv, "caption": v.caption}); print("Video fertig:", v.motiv, v.T, "Sekunden")


def zahlen():
    t = token()
    if not t: print("Noch kein IG_TOKEN eingetragen, Zahlen werden übersprungen."); return
    st = load(STATS, {"tage": {}, "videos": {}}); me = call("GET", f"/{V}/me", fields="user_id,username,followers_count", access_token=t); uid = me["user_id"]
    st["konto"] = me.get("username"); tag = st["tage"].setdefault(str(HEUTE), {}); tag["follower"] = me.get("followers_count")
    try:
        now = int(time.time())
        for m in call("GET", f"/{V}/{uid}/insights", metric="reach", period="day", since=now - 28 * 86400, until=now, access_token=t)["data"]:
            for x in m.get("values", []):
                # end_time ist das Ende des Messtags, der Wert gehört also zum Tag davor
                d = dt.datetime.strptime(x["end_time"], "%Y-%m-%dT%H:%M:%S%z").date() - dt.timedelta(days=1); st["tage"].setdefault(str(d), {})["reichweite"] = x["value"]
    except Fehler as e: print("::warning::Tagesreichweite fehlt:", e)
    for p in load(POSTS, [])[-60:]:
        o = st["videos"].setdefault(p["id"], {})
        for m in ("views", "reach", "likes", "comments", "saved", "shares"):
            try: o[m] = call("GET", f"/{V}/{p['id']}/insights", metric=m, access_token=t)["data"][0]["values"][0]["value"]
            except (Fehler, KeyError, IndexError): pass
    st["stand"] = dt.datetime.now(ZoneInfo("Europe/Berlin")).strftime("%d.%m.%Y, %H:%M"); st["tage"] = dict(sorted(st["tage"].items())); save(STATS, st); print("Zahlen aktualisiert.")


def seite():
    out = Path("seite"); out.mkdir(exist_ok=True)
    if Path("video.mp4").exists(): shutil.copy("video.mp4", out / f"video-{HEUTE}.mp4")
    data = {**load(STATS, {"tage": {}, "videos": {}}), "posts": load(POSTS, []), "heute": f"video-{HEUTE}.mp4"}
    (out / "index.html").write_text(Path("dashboard.html").read_text("utf8").replace("/*DATEN*/null", json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")), "utf8")


def posten():
    posts = load(POSTS, [])
    if any(p["datum"] == str(HEUTE) for p in posts): print("Heute wurde schon ein Video veröffentlicht."); return
    t = token()
    if not t: print("::warning::IG_TOKEN fehlt noch, es wurde nichts veröffentlicht."); return
    info = load(Path("seite/heute.json"), None); url = os.environ["SEITEN_URL"].rstrip("/") + f"/video-{HEUTE}.mp4"
    for _ in range(30):
        try:
            if requests.head(url, timeout=20, allow_redirects=True).ok: break
        except requests.RequestException: pass
        time.sleep(WAIT)
    else: raise Fehler("Das Video ist über GitHub Pages nicht erreichbar.")
    uid = call("GET", f"/{V}/me", fields="user_id", access_token=t)["user_id"]
    c = call("POST", f"/{V}/{uid}/media", media_type="REELS", video_url=url, caption=info["caption"], share_to_feed="true", access_token=t)["id"]
    for _ in range(60):
        s = call("GET", f"/{V}/{c}", fields="status_code,status", access_token=t)
        if s["status_code"] == "FINISHED": break
        if s["status_code"] in ("ERROR", "EXPIRED"): raise Fehler("Instagram konnte das Video nicht verarbeiten: " + str(s.get("status")))
        time.sleep(WAIT)
    else: raise Fehler("Instagram braucht zu lange für die Verarbeitung.")
    mid = call("POST", f"/{V}/{uid}/media_publish", creation_id=c, access_token=t)["id"]
    posts.append({"id": mid, "datum": str(HEUTE), "motiv": info["motiv"], "titel": info["caption"].split("\n")[0]}); save(POSTS, posts); print("Veröffentlicht.")
    try: posts[-1]["link"] = call("GET", f"/{V}/{mid}", fields="permalink", access_token=t)["permalink"]; save(POSTS, posts)
    except Fehler: pass


if __name__ == "__main__":
    try: {"video": video, "zahlen": zahlen, "seite": seite, "posten": posten}[sys.argv[1]]()
    except Fehler as e: print(f"::error::{e}"); sys.exit(1)
