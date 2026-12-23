#!/usr/bin/env python3
"""Le Lobby Actu : exporte les stats Zernio (posts et abonnés) dans state/stats.json. Lecture seule chez Zernio, sans IA.

Lancé par veille.yml, lu par scripts/revue.py (revue du mercredi et du dimanche, docs/revue.md). Même format que
scripts/stats.py du dépôt lelobbyactu/sport, dont le compte Zernio est distinct. Le commit est fait par le workflow.

  stats.py           # seulement si le dernier export a plus de 6 h
  stats.py --force
"""
import datetime as dt, json, os, re, sys, urllib.parse, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lobby as L

ZR = "https://zernio.com/api/v1"
STATS = f"{L.ROOT}/state/stats.json"
AGE_MAX_H, JOURS = 6, 90
MESURES = ("views", "reach", "likes", "comments", "shares", "saves", "follows", "igReelsAvgWatchTime",
           "reelsSkipRate", "completionRate", "videoDurationSeconds", "lastUpdated")
DETAILS = ("retentionCurve", "impressionSources", "audienceCountries", "audienceTypes")


def lire(path, **params):
    req = urllib.request.Request(f"{ZR}{path}?{urllib.parse.urlencode(params)}", headers={
        "Authorization": f"Bearer {os.environ['ZERNIO_API_KEY'].strip()}", "User-Agent": "lelobby/1.0"})
    with urllib.request.urlopen(req, timeout=60) as r: return json.load(r)

def cle(url):
    """Identifiant du post dans son URL : Zernio et published.json n'écrivent pas l'URL TikTok pareil."""
    m = re.search(r"/(?:reel|p|video)/([\w-]+)", url or "")
    return m.group(1) if m else None

def fiche(p, ids):
    """Réduit un post Zernio à ce que la revue utilise ; `post` = id du post dans state/published.json."""
    a = p.get("analytics") or {}
    return {"post": ids.get(cle(p.get("platformPostUrl"))), "plateforme": p.get("platform"),
            "publie_utc": p.get("publishedAt"), "url": (p.get("platformPostUrl") or "").split("?")[0],
            "legende": (p.get("content") or "")[:120],
            **{k: a[k] for k in MESURES + DETAILS if a.get(k) is not None}}

def exporter():
    depuis = (L.now() - dt.timedelta(days=JOURS)).date().isoformat()
    ids = {cle(p.get(k)): p["id"] for p in L.pload()["posts"] for k in ("instagram", "tiktok") if cle(p.get(k))}
    posts, page = [], 1
    while True:
        j = lire("/analytics", fromDate=depuis, limit=50, page=page, sortBy="date", order="desc")
        posts += [fiche(p, ids) for p in j.get("posts", [])]
        if page >= (j.get("pagination") or {}).get("pages", 1): break
        page += 1
    f = lire("/accounts/follower-stats", fromDate=depuis, granularity="daily")
    return {"maj_utc": L.iso(L.now()), "posts": posts, "abonnes": f.get("stats"),
            "comptes": [{k: a.get(k) for k in ("_id", "platform", "username", "currentFollowers", "growth")}
                        for a in f.get("accounts", [])]}

def main():
    maj = L.parse(L.load(STATS, {}).get("maj_utc"))
    if "--force" not in sys.argv and maj and L.now() - maj < dt.timedelta(hours=AGE_MAX_H):
        return print("stats récentes, rien à faire")
    data = exporter(); L.save(STATS, data)
    print(f"{len(data['posts'])} posts, comptes : {data['comptes']}")

if __name__ == "__main__": main()
