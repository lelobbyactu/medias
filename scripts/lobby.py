#!/usr/bin/env python3
"""Le Lobby : plomberie du pipeline (file d'attente, journal, ménage, git).
Les tâches Claude ne font plus ces calculs à la main : elles appellent ces commandes.

  lobby.py queries              -> requêtes Apify prêtes (fenêtre depuis la dernière veille)
  lobby.py sources [-n 20]      -> clips hors X (Twitch, Reddit) apparus depuis la
                                   dernière veille (state/sources.json, collecté par GitHub Actions) ; à lancer AVANT `add`
  lobby.py add [fichier.json]   -> ajoute/fusionne des sujets dans la file (stdin si pas de fichier), ménage, commit, push
  lobby.py lot                  -> session de production : les choix d'Alix d'abord (tous), puis les meilleurs candidats
  lobby.py proposer <post> <fiche.json> [--urgent] -> envoi en validation Telegram, sujet retiré de la file
  lobby.py slot [--hot]         -> contrôles (réseau, plafond, 45 min) + 3 meilleurs candidats (JSON court)
  lobby.py take <id>            -> passe le sujet en 'pris' + télécharge le clip dans /tmp/clip.mp4
                                   (+ remplace par la version Twitch 1080p60 si trouvée, champ "twitch" ; --no-twitch pour l'éviter)
  lobby.py reserve <id> reel Clips  -> réserve le numéro de post, journal 'en_cours'
  lobby.py done <post> [--ig U --tiktok U --zernio ID --judge 8/10 --slot 12h | --hot drama --note T]
  lobby.py fail <post> <raison>  | lobby.py drop <id> <raison> [--technique, obligatoire pour un choix d'Alix]
  lobby.py push "<message>" <chemins...>  -> commit + push de fichiers (posts/…)
  lobby.py status               -> compte rapide
Variable LOBBY_NOPUSH=1 : n'écrit que localement (tests).
"""
import argparse, datetime as dt, json, os, re, shutil, subprocess, sys
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
Q, P, M, C = (f"{ROOT}/state/queue.json", f"{ROOT}/state/published.json",
              f"{ROOT}/state/meta.json", f"{ROOT}/config.json")
PARIS = ZoneInfo("Europe/Paris")
NOPUSH = bool(os.environ.get("LOBBY_NOPUSH"))
CLOSED = ("publie", "expire", "ecarte")
# statuts d'un post du journal : en_cours (montage) → [a_juger (juge Claude, 18 déc. 2026)] → a_valider (envoyé à Alix) → valide → publication → publie
# (ou programme : drama urgent daté par Zernio) ; fins possibles : refuse, expire, echec
PRIS = ("en_cours", "a_juger", "retouche", "a_valider", "valide", "publication", "programme", "publie", "refuse", "expire")  # sujet déjà traité
PARTI = ("publication", "programme", "publie")   # compte dans le plafond du jour et l'espacement


# Clips « choix d'Alix » (règle du 28 nov. 2026) : envoyés par elle via « Lobby inspi ». Ils passent toujours en
# production, avant tous les autres, quelle que soit la note du juge ; Alix tranche sur Telegram (jamais de départ auto).
RAW = "https://raw.githubusercontent.com/lelobbyactu/medias/main"
ALIX_DIR = "posts/_alix"   # vidéos sources des reels choisis (hors du clone léger : `take` les reprend par leur URL)
ACTIF = ("en_cours", "a_juger", "retouche", "a_valider", "valide", "publication", "programme", "publie")

def note_choix(x):
    """Ordre entre les choix d'Alix : sa note /10, sinon 10 (elle l'a choisi sans le noter)."""
    n = x.get("note_alix"); return 10.0 if n is None else float(n)


# ---------- utilitaires ----------
def now(): return dt.datetime.now(dt.timezone.utc)
def iso(d): return d.strftime("%Y-%m-%dT%H:%M:%SZ")
def parse(s):
    if not s: return None
    try: d = dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:   # format X « Sun Dec 20 01:16:57 +0000 2026 » (acteur scweet, 20 déc. 2026)
        d = dt.datetime.strptime(s, "%a %b %d %H:%M:%S %z %Y")
    return d if d.tzinfo else d.replace(tzinfo=dt.timezone.utc)
def load(path, default=None):
    try:
        with open(path, encoding="utf-8") as f: return json.load(f)
    except FileNotFoundError: return default
def save(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1); f.write("\n")
def out(obj): print(json.dumps(obj, ensure_ascii=False, indent=1))
def cfg(): return load(C, {})
def auto_pub():
    """Tout en auto (règle d'Alix, 26 déc. 2026) : le juge Claude décide seul, sans validation Telegram, jusqu'à la date de config.json."""
    a = cfg().get("auto_publication") or {}
    return bool(a.get("on")) and now().astimezone(PARIS).date().isoformat() <= (a.get("jusqu_au") or "")
def sh(cmd, check=True):
    r = subprocess.run(cmd, shell=True, cwd=ROOT, capture_output=True, text=True)
    if check and r.returncode: raise RuntimeError(f"{cmd}\n{r.stdout}{r.stderr}")
    return r

def network_ok():
    r = sh('curl -s -m 15 -o /dev/null -w "%{http_code}" https://video.twimg.com/', check=False)
    return r.stdout.strip() == "400"


# ---------- git ----------
GIT = 'git -c user.name="Le Lobby bot" -c user.email="lelobbyactu@gmail.com"'
def sync():
    if NOPUSH: return
    sh("git fetch -q --depth 1 origin main"); sh("git reset -q --mixed origin/main")
    sh("git checkout -q origin/main -- state")
def commit_push(msg, paths):
    if NOPUSH: return True
    sh(f"git add -A --sparse -- {paths}")  # --sparse : posts/ exclu du clone léger (2 déc. 2026)
    if not sh("git diff --cached --quiet", check=False).returncode: return True
    sh(f'{GIT} commit -q -m "{msg}"')
    if NOPUSH: return True
    return sh("git push -q origin HEAD:main", check=False).returncode == 0
def transact(fn, msg, paths="state queue"):
    """Rejoue fn sur l'état distant frais jusqu'à ce que le push passe (4 essais)."""
    for _ in range(4):
        sync()
        res = fn()
        if commit_push(msg, paths): return res
    raise RuntimeError("push impossible après 4 essais")
def push_paths(msg, paths):
    # config.json : le montage n'y ajoute que la webcam des chaînes (tiktok_layouts). On reporte cela sur la version du
    # dépôt : pousser la copie du runner annulait les réglages changés pendant la production (23 déc. 2026).
    webcams = load(C, {}).get("tiktok_layouts") if "config.json" in paths.split() else None
    for _ in range(4):
        sync()
        if "config.json" in paths.split() and not NOPUSH:
            sh("git checkout -q origin/main -- config.json")
            c = load(C, {})
            if webcams and webcams != c.get("tiktok_layouts"): c["tiktok_layouts"] = {**c.get("tiktok_layouts", {}), **webcams}; save(C, c)
        if commit_push(msg, paths): return True
    raise RuntimeError("push impossible après 4 essais")


# ---------- état ----------
def qload():
    q = load(Q, {"_doc": "", "candidates": []}); return q
def pload(): return load(P, {"_doc": "", "posts": []})
def post_time(p): return parse(p.get("published_at_utc") or p.get("reserved_at_utc"))

def today_stats(posts):
    mid = now().astimezone(PARIS).replace(hour=0, minute=0, second=0, microsecond=0)
    live = [p for p in posts if p.get("status") in PARTI and post_time(p) and post_time(p) >= mid]
    last = max((post_time(p) for p in live), default=None)
    return len(live), last

def ménage(q, p):
    t = now(); n_exp = n_del = 0
    for e in q["candidates"]:
        st = e.get("status")
        if st == "en_attente" and parse(e.get("expires_at_utc")) and parse(e["expires_at_utc"]) < t:
            e["status"] = "expire"; e["closed_at_utc"] = iso(t); n_exp += 1
        elif st == "pris" and (t - parse(e.get("taken_at_utc") or e["added_at_utc"])).total_seconds() > 90 * 60:
            e["status"] = "en_attente"
    keep = []
    for e in q["candidates"]:
        if e.get("status") in CLOSED:
            ref = parse(e.get("closed_at_utc") or e.get("expires_at_utc") or e.get("added_at_utc"))
            if ref and (t - ref).total_seconds() > 48 * 3600:
                mp = e.get("media_repo_path")
                if mp and os.path.exists(f"{ROOT}/{mp}"): os.remove(f"{ROOT}/{mp}")
                n_del += 1; continue
        keep.append(e)
    q["candidates"] = keep[-300:]
    # mp4 montés des vieux posts (>3 j) : inutiles une fois publiés (les covers restent)
    for post in p["posts"]:
        pt = post_time(post)
        age_max = {"publie": 3, "refuse": 1, "expire": 1}.get(post.get("status"))
        if age_max and pt and (t - pt).days >= age_max:
            d = f"{ROOT}/posts/{post['id']}"
            if os.path.isdir(d):
                for f in os.listdir(d):
                    if f.endswith((".mp4", "_fond.png")): os.remove(f"{d}/{f}")
    p["posts"] = p["posts"][-200:]
    return n_exp, n_del

def covered(e, posts):
    pris = ACTIF if e.get("choix_alix") else PRIS   # un choix d'Alix renvoyé après un refus ou une expiration repasse
    for x in posts:
        if x.get("status") in pris:
            if e.get("topic_key") and e["topic_key"] == x.get("topic_key"): return True
            if e.get("source_tweet") and e["source_tweet"] == x.get("source_tweet"): return True
            if e.get("id") and e["id"] == x.get("queue_id"): return True
    return False


# ---------- doublons (règle d'Alix, 2 déc. 2026) ----------
_STOP = set("les des une un le la de du et en au aux pour par sur dans avec son ses sa qui que quoi est sont pas plus tout tous the and for with from his her its this that live stream streamer clip video vidéo".split())
def _mots(s):
    import unicodedata
    s = unicodedata.normalize("NFKD", (s or "").lower()).encode("ascii", "ignore").decode()
    return {w for w in re.findall(r"[a-z0-9]+", s) if len(w) >= 3 and w not in _STOP}
def proche(it, e):
    """Même sujet sous un autre nom : au moins 3 mots clés du sujet en commun et la moitié des mots du plus court (40 % si même origine)."""
    a = _mots(it.get("topic", "") + " " + it.get("topic_key", "").replace("-", " "))
    b = _mots(e.get("topic", "") + " " + e.get("topic_key", "").replace("-", " "))
    if not a or not b: return False
    n = len(a & b); j = n / min(len(a), len(b))
    meme = (it.get("origin") or "").lower() == (e.get("origin") or "").lower()
    return n >= 3 and (j >= 0.5 or (meme and j >= 0.4))

def autre_moment(it, e):
    """Deux clips Twitch d'un même streamer qui montrent des moments DIFFÉRENTS : ni fusion, ni refus « déjà traité » (25 déc. 2026).
    Même live : comparés à la seconde près dans le live ; sinon à leur heure de création, puis aux mots du sujet."""
    u, v = it.get("source_tweet") or "", e.get("source_tweet") or ""
    if "twitch.tv" not in u or "twitch.tv" not in v or u == v: return False
    if it.get("live_id") and e.get("live_id"):
        if it["live_id"] != e["live_id"]: return True
        if it.get("live_s") is not None and e.get("live_s") is not None: return abs(it["live_s"] - e["live_s"]) > 120
    a, b = parse(it.get("source_time_utc")), parse(e.get("source_time_utc"))
    if a and b and abs((a - b).total_seconds()) <= 600: return False
    m, n = _mots(it.get("topic")), _mots(e.get("topic"))
    return not m or not n or len(m & n) / min(len(m), len(n)) < 0.5

# ---------- commandes ----------
def cmd_queries(a):
    c = cfg(); m = load(M, {}); t = now()
    # Chaque recherche repart de SA dernière lecture réussie (`x_lus` dans meta.json), 24 h max : une recherche refusée par
    # Apify garde sa période et la reprend au passage suivant (22 déc. 2026).
    lus = m.get("x_lus", {}); max_h = t - dt.timedelta(hours=24)
    def depuis(n):
        d = parse(lus.get(str(n))); d = max(max_h, d - dt.timedelta(minutes=5)) if d else max_h
        return d.strftime("%Y-%m-%d_%H:%M:%S_UTC")
    since = min(depuis(n) for n in range(len(c["query_groups"])))
    qs = [f"({' OR '.join('from:' + x for x in g)}) since:{depuis(n)} -filter:retweets" for n, g in enumerate(c["query_groups"])]
    nb_comptes = len(qs); xt = c.get("x_trends", {})
    if xt.get("on"):
        qs += [f"{q}{'' if 'min_faves:' in q else ' min_faves:' + str(xt.get('min_faves', 500))} since:{depuis(nb_comptes + j)} -filter:retweets"
               for j, q in enumerate(xt.get("queries", []))]
    # La recherche lue il y a le plus longtemps d'abord (jamais lue en premier) : le budget coupe le passage avant la fin, et
    # un ordre fixe laissait toujours les mêmes de côté (22 déc. 2026). Deux recherches de comptes, puis une par mots-clés.
    def anciennes(ns): return sorted(ns, key=lambda n: lus.get(str(n), ""))
    comptes, cles = anciennes(range(nb_comptes)), anciennes(range(nb_comptes, len(qs)))
    ordre = []
    while comptes or cles:
        ordre += comptes[:2] + cles[:1]; comptes, cles = comptes[2:], cles[1:]
    recherches = [{"n": n, "comptes": n < nb_comptes, "terme": qs[n]} for n in ordre]
    q = load(Q, {"candidates": []})
    ouverts = [{"topic_key": e["topic_key"], "topic": e["topic"], "status": e["status"]} for e in q.get("candidates", [])
               if e["status"] == "en_attente" or (t - parse(e["added_at_utc"])).total_seconds() < 48 * 3600]
    to = c.get("apify_timeout_s", 480)
    out({"debut_utc": since, "maxItems": c.get("apify_max_items", 300), "searchTerms": qs, "recherches": recherches,
         "callOptions": {"timeout": to},
         "consigne_apify": (f"call-actor xquik/x-tweet-scraper avec callOptions.timeout={to} (OBLIGATOIRE : sans lui le run "
                            "n'a pas de limite et reste facturé ~1 h quand Xquik bloque). Attendre l'état final "
                            "(SUCCEEDED ou TIMED-OUT), puis lire le dataset : à TIMED-OUT, les tweets déjà trouvés y sont. "
                            "Si le run tourne encore quand tu abandonnes : abort-actor-run avant de partir. Jamais de relance "
                            "dans la même veille."),
         "sujets_deja_en_file": ouverts[-60:]})

def cmd_sources(a):
    sys.path.insert(0, f"{ROOT}/scripts"); import sources as S
    m = load(M, {}); last = parse(m.get("last_veille_utc"))
    lues = parse(m.get("sources_lues_utc"))   # dernière collecte déjà triée (notée par auto.py) : aucun élément jugé deux fois, aucun perdu
    since = lues + dt.timedelta(seconds=1) if lues else (last - dt.timedelta(minutes=5)) if last else now() - dt.timedelta(hours=2, minutes=15)
    data = load(f"{ROOT}/state/sources.json", {"items": []})
    res = S.brief(data["items"], since, a.n)
    upd = parse(data.get("updated_utc"))
    res["collecte"] = {"derniere_utc": data.get("updated_utc"), "retard_min": int((now() - upd).total_seconds() / 60) if upd else None,
                       "rapport": {k: v for k, v in (data.get("report") or {}).items() if "erreur" in str(v) or "ignoré" in str(v)}}
    out(res)

def cmd_add(a):
    raw = open(a.file, encoding="utf-8").read() if a.file else sys.stdin.read()
    items = json.loads(raw) if raw.strip() else []
    if isinstance(items, dict): items = [items]
    c = cfg(); res = {"ajoutes": [], "fusionnes": [], "ignores": [], "hot": []}

    def apply():
        res.update({"ajoutes": [], "fusionnes": [], "ignores": [], "hot": [], "rouverts": []})
        q, p = qload(), pload(); t = now()
        n_exp, n_del = ménage(q, p)
        for it in items:
            if not it.get("source_tweet") and it.get("source_url"): it["source_tweet"] = it["source_url"]
            if it.get("score") is None or not all(it.get(k) for k in ("type", "topic", "topic_key", "origin", "source_tweet", "source_time_utc")):
                res["ignores"].append((it.get("topic_key"), "champs manquants")); continue
            alix = bool(it.get("choix_alix"))
            if any(x.get("topic_key") == it["topic_key"] and autre_moment(it, x) for x in q["candidates"] + p["posts"]):
                it["topic_key"] += "-" + parse(it["source_time_utc"]).strftime("%d%H%M")   # clé d'un autre moment du même streamer
            if any(x.get("source_tweet") == it["source_tweet"] or x.get("topic_key") == it["topic_key"]
                   for x in p["posts"] if x.get("status") in (ACTIF if alix else PRIS)):
                res["ignores"].append((it["topic_key"], "déjà monté ou publié")); continue
            ex = next((e for e in q["candidates"] if e.get("topic_key") == it["topic_key"] or e.get("source_tweet") == it["source_tweet"]), None)
            if not ex:   # même sujet sous un autre nom, encore ouvert ou fermé depuis moins de 48 h → fusion, pas de doublon
                ex = next((e for e in q["candidates"] if proche(it, e) and not autre_moment(it, e) and (e["status"] == "en_attente"
                           or (t - parse(e.get("closed_at_utc") or e["added_at_utc"])).total_seconds() < 48 * 3600)), None)
            ttl_h = c["ttl_hours"]
            if ex:
                if ex["status"] in CLOSED and (not alix or ex["status"] == "publie"):
                    if it.get("rouvrir") and ex["status"] != "publie":   # rebuzz : on rouvre (règle d'Alix, 4 déc. 2026)
                        ancien = ex["status"]; ex["status"] = "en_attente"; ex.pop("closed_at_utc", None)
                        for k in ("source_tweet", "source_time_utc", "media_url", "stats", "angle", "titles", "pistes"):
                            if it.get(k): ex[k] = it[k]
                        ex["a_sourcer"] = bool(it.get("a_sourcer")); ex["rouvert_utc"] = iso(t)
                        ttl = ttl_h.get(it.get("nature") or ex.get("nature") or "defaut", ttl_h.get("defaut", 12))
                        ex["expires_at_utc"] = iso(parse(ex["source_time_utc"]) + dt.timedelta(hours=ttl))
                        res.setdefault("rouverts", []).append((ex["id"], ancien))
                    else:
                        res["ignores"].append((it["topic_key"], f"déjà {ex['status']}")); continue
                if alix:   # son choix passe avant tout : le sujet est marqué, rouvert s'il avait été écarté ou expiré
                    if ex["status"] in CLOSED: ex["status"] = "en_attente"; ex.pop("closed_at_utc", None)
                    ex.update({"choix_alix": True, "note_alix": it.get("note_alix"), "expires_at_utc": iso(t + dt.timedelta(hours=ttl_h.get("alix", 168)))})
                    for k in ("avertissement", "angle", "note", "reprise", "credit", "media_url"):
                        if it.get(k): ex[k] = it[k]
                if it.get("stats") and not ex.get("stats"): ex["stats"] = it["stats"]
                ex["mentions"] = sorted(set(ex.get("mentions", [])) | set(it.get("mentions", [it["origin"]])))
                ex["score"] = max(ex["score"], it["score"]); res["fusionnes"].append(ex["id"]); e = ex
            else:
                src = parse(it["source_time_utc"])
                ttl = ttl_h.get("alix", 168) if alix else ttl_h.get(it.get("nature") or "defaut", ttl_h.get("defaut", 12))
                if alix: src_exp = t          # pas de règle de fraîcheur : le délai court à partir de son envoi en file
                else: src_exp = src
                sid = re.sub(r"[^a-z0-9]+", "-", it["topic_key"].lower())[:40].strip("-")
                e = {"id": f"c-{t.strftime('%Y%m%d-%H%M')}-{sid}", "added_at_utc": iso(t),
                     "found_by": it.get("found_by", "veille"), "type": it["type"], "nature": it.get("nature", ""), "topic": it["topic"],
                     "topic_key": it["topic_key"], "origin": it["origin"], "source_tweet": it["source_tweet"],
                     "primary_source": it.get("primary_source", it["source_tweet"]), "source_time_utc": it["source_time_utc"],
                     "expires_at_utc": iso(src_exp + dt.timedelta(hours=ttl)), "fiabilite": it.get("fiabilite", "🟡"),
                     "score": it["score"], "mentions": sorted(set(it.get("mentions", [it["origin"]]))),
                     "media_url": it.get("media_url", ""), "media_repo_path": "", "angle": it.get("angle", ""),
                     "titles": it.get("titles", []), "checks": it.get("checks", []),
                     "photo_needed": it.get("photo_needed", ""), "a_sourcer": bool(it.get("a_sourcer")), "pistes": it.get("pistes", ""), "status": "en_attente", "note": it.get("note", ""),
                     "stats": it.get("stats", {})}
                if alix:
                    e.update({"choix_alix": True, "note_alix": it.get("note_alix")})
                    for k in ("avertissement", "reprise", "credit"):
                        if it.get(k): e[k] = it[k]
                for k in ("live_id", "live_s"):
                    if it.get(k) is not None: e[k] = it[k]
                q["candidates"].append(e); res["ajoutes"].append(e["id"])
            if alix and it.get("local_file"):   # vidéo du reel choisi : rangée dans le dépôt, dans la même transaction
                rel = f"{ALIX_DIR}/{re.sub(r'[^a-z0-9]+', '-', it['topic_key'].lower()).strip('-')}.mp4"
                os.makedirs(f"{ROOT}/{ALIX_DIR}", exist_ok=True); shutil.copy(it["local_file"], f"{ROOT}/{rel}")
                e["media_url"] = f"{RAW}/{rel}"; e["media_repo_path"] = rel
                if not NOPUSH: sh(f"git add -f --sparse -- '{rel}'")
            hr = it.get("hot_reason")
            age_h = (t - parse(e["source_time_utc"])).total_seconds() / 3600
            if hr and not e.get("hot") and e["status"] == "en_attente":
                e["hot"] = True; e["hot_reason"] = hr; res["hot"].append({"id": e["id"], "reason": hr, "topic": e["topic"]})
        m = load(M, {}); m["last_veille_utc"] = iso(t); save(M, m)
        save(Q, q); save(P, p)
        res["menage"] = {"expires": n_exp, "supprimes": n_del, "en_attente": sum(1 for e in q["candidates"] if e["status"] == "en_attente")}
    transact(apply, f"queue: +{len(res['ajoutes'])} fusion {len(res['fusionnes'])}")
    out(res)

def rank(q, p):
    """Les choix d'Alix d'abord (sa note), puis les autres par note + fraîcheur."""
    c = cfg(); t = now(); posts = p["posts"]
    cands = []
    for e in q["candidates"]:
        if e["status"] != "en_attente" or covered(e, posts) or e.get("photo_needed"): continue
        age = (t - parse(e["source_time_utc"])).total_seconds() / 3600
        bonus = 1 if age < 2 else (0 if age < 4 else -1)
        cands.append((e["score"] + bonus, e, age))
    cands.sort(key=lambda x: (0, -note_choix(x[1]), x[1]["added_at_utc"]) if x[1].get("choix_alix") else (1, -x[0], x[2]))   # à note égale, le plus frais
    return cands

def cmd_slot(a):
    c = cfg(); res = {"reseau_ok": network_ok()}
    def apply():
        q, p = qload(), pload(); ménage(q, p); save(Q, q); save(P, p)
    transact(apply, "queue: ménage (créneau)")
    q, p = qload(), pload(); n, last = today_stats(p["posts"]); t = now()
    h = t.astimezone(PARIS).hour + t.astimezone(PARIS).minute / 60
    slot = min(c["slots"], key=lambda s: abs(sum(x / y for x, y in zip(slot_hm(s), (1, 60))) - h))
    res.update({"heure_paris": t.astimezone(PARIS).strftime("%H:%M"), "creneau": slot, "posts_aujourdhui": n})
    stop = None
    if not res["reseau_ok"]: stop = "réseau bloqué (video.twimg.com)"
    elif n >= c["cap_per_day"]: stop = f"plafond de {c['cap_per_day']} posts atteint"
    elif not a.hot and last and (t - last).total_seconds() < c["min_gap_min"] * 60: stop = f"post publié il y a {int((t - last).total_seconds() / 60)} min"
    busy = [x for x in p["posts"] if x.get("status") == "en_cours" and post_time(x) and (t - post_time(x)).total_seconds() < 1800]
    if not stop and busy: stop = f"post en cours ({busy[0]['id']})"
    if stop: res["stop"] = stop; out(res); return
    cands = rank(q, p)
    if a.hot: cands = [x for x in cands if x[1].get("hot")]
    res["candidats"] = [{"id": e["id"], "type": e["type"], "score": e["score"], "score_fraicheur": round(s, 1),
                         "age_h": round(age, 1), "topic": e["topic"], "origin": e["origin"], "fiabilite": e["fiabilite"],
                         "mentions": len(e["mentions"]), "angle": e["angle"], "titles": e["titles"], "checks": e["checks"],
                         "source_tweet": e["source_tweet"], "mp4_repo": e.get("media_repo_path") or None,
                         "media_url": bool(e.get("media_url"))} for s, e, age in cands[:3]]
    res["en_attente_total"] = len(cands)
    out(res)

def slot_hm(s):
    """« 18h » -> (18, 0) ; « 12h30 » -> (12, 30)."""
    h, m = s.split("h")
    return int(h), int(m or 0)

def next_slot(t, slots):
    """Prochain créneau de publication (heure de Paris) après t."""
    loc = t.astimezone(PARIS)
    for d in (0, 1):
        for h, m in sorted(map(slot_hm, slots)):
            x = (loc + dt.timedelta(days=d)).replace(hour=h, minute=m, second=0, microsecond=0)
            if x > loc: return x.astimezone(dt.timezone.utc)

def est_evt(x):
    """Soirée Fokus de Kaatsup (demande d'Alix du 5 déc. 2026) : 2 clips par heure, hors plafond des sessions de production. Expire le 7 déc."""
    if now() > parse("2026-12-07T00:00:00Z"): return False
    return str(x.get("topic_key", "")).startswith("fokus-") or str(x.get("origin", "")).lower().lstrip("@") == "kaatsup"

def evt_recents(posts, t):
    return [x for x in posts if est_evt(x) and x.get("status") in PRIS and x.get("proposed_at_utc")
            and (t - parse(x["proposed_at_utc"])).total_seconds() < 45 * 60]

def produits_session(posts, t):
    """Vidéos (hors urgences) montées depuis moins de 3 h = session de production en cours (règle d'Alix, 2 déc. 2026 : 4 h → 3 h)."""
    return [x for x in posts if not x.get("urgent") and not est_evt(x) and x.get("status") in PRIS and x.get("proposed_at_utc")
            and (t - parse(x["proposed_at_utc"])).total_seconds() < 3 * 3600]

def cmd_lot(a):
    """Session de production : les meilleurs candidats encore frais au prochain créneau (4 vidéos max)."""
    c = cfg(); res = {"reseau_ok": network_ok()}
    def apply():
        q, p = qload(), pload(); ménage(q, p); save(Q, q); save(P, p)
    transact(apply, "queue: ménage (production)")
    q, p = qload(), pload(); t = now(); maxi = c.get("lot_max", 4)
    # stock = vidéos montées pas encore parties (à valider, validées, en retouche), hors urgences : on ne monte que le manque
    stock = [x for x in p["posts"] if x.get("status") in ("a_juger", "a_valider", "valide", "retouche") and not x.get("urgent")
             and parse(x.get("expires_at_utc")) and parse(x["expires_at_utc"]) > t]
    reste = min(maxi - len(produits_session(p["posts"], t)), c.get("stock_cible", 5) - len(stock))
    slot = next_slot(t, c["slots"])
    res.update({"a_produire": max(0, reste), "stock": len(stock), "prochain_creneau_paris": slot.astimezone(PARIS).strftime("%d/%m %H:%M"),
                "en_validation": sum(1 for x in p["posts"] if x.get("status") in ("a_valider", "valide"))})
    res["retouches"] = [{"post": x["id"], "demande": x.get("demande"), "titre": x.get("titre"), "clip": x.get("clip")}
                        for x in p["posts"] if x.get("status") == "retouche"]
    cands = [x for x in rank(q, p) if parse(x[1]["expires_at_utc"]) > slot + dt.timedelta(minutes=5)]
    choix = [x for x in cands if x[1].get("choix_alix")]; autres = [x for x in cands if not x[1].get("choix_alix")]
    # les choix d'Alix passent tous, même stock plein ou plafond de session atteint ; le reste complète le manque
    res["choix_alix"] = len(choix); res["a_produire"] = max(0, reste, len(choix))
    if not res["reseau_ok"]: res["stop"] = "réseau bloqué (video.twimg.com)"
    elif reste <= 0 and not choix: res["stop"] = (f"stock suffisant : {len(stock)} vidéos à valider ou validées (cible {c.get('stock_cible', 5)})"
                                    if len(stock) >= c.get("stock_cible", 5) else f"déjà {maxi} vidéos produites pour cette session")
    if res.get("stop"): out(res); return
    libre = reste - len(choix)
    retenus = choix + (autres[:libre + 2] if libre > 0 else [])
    res["candidats"] = [{**({"choix_alix": True, "note_alix": e.get("note_alix"), "reprise": e.get("reprise", False),
                             "credit": e.get("credit"), "avertissement": e.get("avertissement")} if e.get("choix_alix") else {}),
                         "id": e["id"], "score": e["score"], "nature": e.get("nature"), "age_h": round(age, 1),
                         "expire_paris": parse(e["expires_at_utc"]).astimezone(PARIS).strftime("%d/%m %H:%M"),
                         "topic": e["topic"], "origin": e["origin"], "mentions": len(e["mentions"]), "angle": e["angle"],
                         "titles": e["titles"], "checks": e["checks"], "source_tweet": e["source_tweet"]}
                        for s, e, age in retenus]
    res["en_attente_total"] = len(cands)
    out(res)

def cmd_proposer(a):
    """Le montage est fait et poussé : envoi en validation. Le sujet SORT de la file (demande d'Alix)."""
    d = json.load(open(a.fiche, encoding="utf-8"))
    for k in ("titre", "legende", "judge"):
        if not d.get(k): raise SystemExit(f"fiche incomplète : « {k} » manque")
    meta = load(f"{ROOT}/posts/{a.post}/{a.post}_montage.json")
    if not meta: raise SystemExit("pas de _montage.json : lancer le montage puis `push` avant `proposer`")
    verdict = (d.get("garde_fou") or "").upper()
    if meta["format"] == "9:16" and verdict not in ("OK", "SPONSOR"): raise SystemExit("garde_fou OK ou SPONSOR requis en 9:16")
    def apply():
        q, p = qload(), pload(); x = next(i for i in p["posts"] if i["id"] == a.post); t = now(); c = cfg()
        if x["status"] != "en_cours": raise SystemExit(f"{a.post} est {x['status']}")
        e = next((i for i in q["candidates"] if i["id"] == x.get("queue_id")), None)
        alix = bool(e and e.get("choix_alix"))
        if a.urgent and alix: raise SystemExit("choix d'Alix : jamais en urgence, elle valide elle-même sur Telegram")
        evt = bool(e and est_evt(e))
        if evt and not alix and len(evt_recents(p["posts"], t)) >= 2:
            raise SystemExit("soirée Fokus : 2 vidéos déjà envoyées cette heure")
        prioritaire = bool(e and e.get("hot")) and auto_pub()   # drama brûlant en auto : passe au juge, hors plafond de session
        if not a.urgent and not alix and not evt and not prioritaire and len(produits_session(p["posts"], t)) >= c.get("lot_max", 4):
            raise SystemExit(f"plafond de {c.get('lot_max', 4)} vidéos par session atteint")
        if alix:
            x.update({"choix_alix": True, "note_alix": e.get("note_alix")})
            if e.get("avertissement"): x["avertissement"] = e["avertissement"]
        if e and e.get("clip"): x["clip"] = e["clip"]
        if e: x["topic_key"] = e["topic_key"]; x["expires_at_utc"] = e["expires_at_utc"]; x["nature"] = e.get("nature", "")
        x.setdefault("expires_at_utc", iso(t + dt.timedelta(hours=12)))
        x.update({"status": "a_juger" if (a.a_juger and (not alix or auto_pub()) and not a.urgent) else "a_valider", "proposed_at_utc": iso(t), "titre": d["titre"], "legende": d["legende"],
                  "titres_alt": [s for s in d.get("titres_alt", []) if s and s != d["titre"]][:2],
                  "judge_score": str(d["judge"]), "format": meta["format"], "garde_fou": verdict or "SECOURS"})
        if a.urgent: x["urgent"] = True; x["hot_reason"] = "drama"
        q["candidates"] = [i for i in q["candidates"] if i["id"] != x.get("queue_id")]
        save(P, p); save(Q, q)
    transact(apply, f"validation: {a.post} {'au juge' if a.a_juger else 'à valider'}"); out({"ok": a.post, "statut": "a_juger" if a.a_juger else "a_valider"})

def cmd_juger(a):
    """Juge Claude (18 déc. 2026) : entre la production automatique (Gemini) et Alix. Sans argument : les posts à juger.
    Mode auto (`auto_pub`) : ok → validé, publié au prochain créneau sans Alix ; une V2 repasse au juge.
    Avec un post : ok → part sur Telegram (a_valider) ; v2 → remonté par la prochaine production avec les consignes du juge,
    puis part sur Telegram sans repasser au juge (une seule V2) ; non → écarté avec la raison (jamais pour un choix d'Alix)."""
    if not a.post:
        p = pload()
        return out({"mode_auto": auto_pub(),
                    "a_juger": [{"post": x["id"], "version": x.get("version", 1), "choix_alix": bool(x.get("choix_alix")),
                                  "consignes_v2": (x.get("juge_claude") or {}).get("consignes"), "titre": x.get("titre"), "titres_alt": x.get("titres_alt", []), "legende": x.get("legende"),
                                  "note_gemini": x.get("judge_score"), "format": x.get("format"), "garde_fou": x.get("garde_fou"),
                                  "sujet": x.get("topic"), "streamer": x.get("origin"), "source": x.get("source_tweet"), "nature": x.get("nature"),
                                  "gemini": x.get("gemini", {}), "expire_paris": parse(x["expires_at_utc"]).astimezone(PARIS).strftime("%d/%m %H:%M") if x.get("expires_at_utc") else None,
                                  "planche": f"{RAW}/posts/{x['id']}/{x['id']}_planche.jpg", "cover": f"{RAW}/posts/{x['id']}/{x['id']}_cover.jpg",
                                  "video": f"{RAW}/posts/{x['id']}/{x['id']}.mp4"}
                                 for x in p["posts"] if x.get("status") == "a_juger"],
                    # la DA d'Alix par l'exemple : ses derniers posts publiés (validés ensemble) et ses derniers refus
                    "references_publies": [{"titre": x.get("titre"), "legende": x.get("legende"), "format": x.get("format"),
                                            "planche": f"{RAW}/posts/{x['id']}/{x['id']}_planche.jpg"}
                                           for x in [i for i in p["posts"] if i.get("status") == "publie"][-12:]],
                    "references_refus": [{"titre": x.get("titre"), "raison": x.get("note") or x.get("refus") or ""}
                                         for x in [i for i in p["posts"] if i.get("status") == "refuse"][-8:]]})
    if a.verdict not in ("ok", "v2", "non"): raise SystemExit("verdict : ok, v2 ou non")
    if a.verdict == "v2" and not a.consignes: raise SystemExit("v2 : --consignes obligatoire (quoi changer dans le montage)")
    def apply():
        p = pload(); x = next(i for i in p["posts"] if i["id"] == a.post)
        if x["status"] != "a_juger": raise SystemExit(f"{a.post} est {x['status']}")
        if a.verdict == "v2" and x.get("version", 1) >= 2: raise SystemExit(f"{a.post} est déjà une V2 : ok ou non")
        x["juge_claude"] = {"verdict": a.verdict, "raison": a.raison or "", "note": a.note or "", "utc": iso(now())}
        if a.verdict in ("ok", "v2"):
            if a.titre and a.titre != x["titre"]:
                # le titre est aussi incrusté dans la vidéo : `validation.py envoyer` l'y remplace avant l'envoi (une V2 est remontée avec)
                if a.verdict == "ok": x["titre_incruste"] = x["titre"]
                x["titres_alt"] = [s for s in [x["titre"]] + x.get("titres_alt", []) if s != a.titre][:2]; x["titre"] = a.titre
            if a.legende: x["legende"] = a.legende
        if a.verdict == "v2":
            x["juge_claude"]["consignes"] = a.consignes
            x.update({"status": "retouche", "demande": a.consignes, "demande_par": "juge", "version": 2})
        elif a.verdict == "ok":
            x["status"] = "a_valider"
            if auto_pub() and not x.get("titre_incruste"):   # titre corrigé : `validation.py envoyer` l'incruste d'abord, puis valide
                x.update({"status": "valide", "validated_at_utc": iso(now()), "valide_par": "juge"})
            if a.note: x["judge_score"] = a.note
        else:
            x["status"] = "ecarte_juge"; x["note"] = a.raison or ""
        save(P, p)
    transact(apply, f"juge: {a.post} {a.verdict}"); out({"ok": a.post, "verdict": a.verdict})

def fetch_media(mu, dest, offset=0, dur=None):
    """Retélécharge la vidéo source d'un montage (retouche demandée depuis Telegram)."""
    tmp = dest + ".src.mp4"
    if "v.redd.it" in mu:
        base = re.sub(r"/[^/]*\.m3u8$", "", mu.rstrip("/")); ua = "-A 'Mozilla/5.0'"
        for r in (1080, 720, 480, 360):
            if sh(f"curl -sf {ua} -o '{tmp}.v' {base}/CMAF_{r}.mp4 || curl -sf {ua} -o '{tmp}.v' {base}/DASH_{r}.mp4", check=False).returncode == 0: break
        has_a = any(sh(f"curl -sf {ua} -o '{tmp}.a' {base}/{n}.mp4", check=False).returncode == 0
                    for n in ("CMAF_AUDIO_128", "CMAF_AUDIO_64", "DASH_AUDIO_128", "DASH_AUDIO_64"))
        amap = f"-i '{tmp}.a' -map 0:v -map 1:a -c:a aac" if has_a else "-an"
        sh(f"ffmpeg -v error -y -i '{tmp}.v' {amap} -c:v copy '{tmp}'")
    elif re.search(r"twitch\.tv|youtube\.com|youtu\.be|streamable\.com|kick\.com", mu):
        sh(f"yt-dlp -q -f 'bv*[height<=1080]+ba/b[height<=1080]/b' --merge-output-format mp4 -o '{tmp}' '{mu}'")
    else: sh(f"curl -sSfL --retry 3 -A 'Mozilla/5.0' -o '{tmp}' '{mu}'")
    cut = f"-t {dur:.2f}" if dur else ""
    sh(f"ffmpeg -v error -y -ss {max(offset, 0):.2f} -i '{tmp}' {cut} -c:v libx264 -preset veryfast -crf 17 -pix_fmt yuv420p -c:a aac -b:a 192k '{dest}'")

def cmd_renvoyer(a):
    """Retouche libre faite et poussée : la vidéo repart en validation."""
    meta = load(f"{ROOT}/posts/{a.post}/{a.post}_montage.json") or {}
    def apply():
        p = pload(); x = next(i for i in p["posts"] if i["id"] == a.post)
        if x["status"] != "retouche": raise SystemExit(f"{a.post} est {x['status']}")
        x.update({"status": "a_juger" if auto_pub() else "a_valider", "format": meta.get("format", x.get("format"))})
        for k in ("telegram_msg", "envoi_utc", "demande", "demande_par"): x.pop(k, None)
        save(P, p)
    transact(apply, f"validation: {a.post} retouché"); out({"ok": a.post})

def cmd_take(a):
    e = {}
    def apply():
        q = qload(); x = next(i for i in q["candidates"] if i["id"] == a.id)
        if x["status"] != "en_attente": raise SystemExit(f"{a.id} est {x['status']}")
        x["status"] = "pris"; x["taken_at_utc"] = iso(now()); e.update(x); save(Q, q)
    transact(apply, f"queue: pris {a.id}")
    if e["type"] == "clip":
        src = f"{ROOT}/{e['media_repo_path']}" if e.get("media_repo_path") and os.path.exists(f"{ROOT}/{e['media_repo_path']}") else None
        mu = e.get("media_url") or ""
        tw = {"found": False, "reason": "pas d'heure source"}
        native_twitch = bool(re.search(r"clips\.twitch\.tv/|twitch\.tv/[^/]+/clip/", mu))
        if src: sh(f"cp '{src}' /tmp/clip.mp4")
        elif native_twitch or re.search(r"youtube\.com|youtu\.be|streamable\.com|kick\.com|(?:x|twitter)\.com/[^/]+/status/\d+", mu):
            # clip trouvé directement à la source (veille Twitch / Reddit) : version d'origine en qualité max
            sh("pip install -q --break-system-packages -U yt-dlp >/dev/null 2>&1 || true", check=False)
            sh(f"rm -f /tmp/clip_dl.*; yt-dlp -q -f 'bv*[height<=1080]+ba/b[height<=1080]/b' --merge-output-format mp4 -o '/tmp/clip_dl.%(ext)s' '{mu}'")
            sh("ffmpeg -v error -y -i /tmp/clip_dl.mp4 -c:v libx264 -preset veryfast -crf 17 -pix_fmt yuv420p -c:a aac -b:a 192k /tmp/clip.mp4")
            if native_twitch:
                ch = re.search(r"twitch\.tv/([^/]+)/clip/", mu); ch = ch.group(1).lower() if ch else (e.get("origin") or "").lower()
                tw = {"found": True, "source": "twitch_direct", "twitch_url": mu, "channel": ch, "credit": f"twitch.tv/{ch}"}
        elif "v.redd.it" in mu:
            # Reddit refuse ffmpeg : fichiers CMAF directs (meilleure définition dispo + son), puis fusion
            base = re.sub(r"/[^/]*\.m3u8$", "", mu.rstrip("/")); ua = "-A 'Mozilla/5.0'"
            for r in (1080, 720, 480, 360):
                if sh(f"curl -sf {ua} -o /tmp/rv.mp4 {base}/CMAF_{r}.mp4 || curl -sf {ua} -o /tmp/rv.mp4 {base}/DASH_{r}.mp4", check=False).returncode == 0: break
            has_a = any(sh(f"curl -sf {ua} -o /tmp/ra.mp4 {base}/{n}.mp4", check=False).returncode == 0
                        for n in ("CMAF_AUDIO_128", "CMAF_AUDIO_64", "DASH_AUDIO_128", "DASH_AUDIO_64"))
            amap = "-i /tmp/ra.mp4 -map 0:v -map 1:a -c:a aac -b:a 192k" if has_a else "-an"
            sh(f"ffmpeg -v error -y -i /tmp/rv.mp4 {amap} -c:v libx264 -preset veryfast -crf 17 -pix_fmt yuv420p /tmp/clip.mp4")
        else: sh(f"curl -sSfL --retry 3 -A 'Mozilla/5.0' -o /tmp/clip.mp4 '{mu}'")
        # source d'origine Twitch (1080p60 + version verticale) si le même moment existe en clip Twitch ; sinon on garde X
        if not tw.get("found") and not e.get("reprise") and e.get("source_time_utc") and not getattr(a, "no_twitch", False) and "x.com" in (e.get("source_tweet") or "") + (e.get("primary_source") or ""):
            r = subprocess.run([sys.executable, f"{ROOT}/scripts/twitch_source.py", "upgrade", "--clip", "/tmp/clip.mp4",
                                "--origin", e.get("origin", ""), "--time", e["source_time_utc"]],
                               capture_output=True, text=True, timeout=900)
            try: tw = json.loads(r.stdout.strip().splitlines()[-1])
            except Exception: tw = {"found": False, "reason": (r.stderr or "sortie illisible")[-300:]}
        d = sh("ffprobe -v error -show_entries format=duration,size:stream=width,height -of default=nw=1 /tmp/clip.mp4").stdout.split()
        # d'où vient exactement /tmp/clip.mp4 : permet une retouche sans Claude
        if tw.get("found"): src_info = {"url": tw["twitch_url"], "offset": tw.get("offset_s", 0),
                                        "dur": None if tw.get("source") == "twitch_direct" else float(next(l.split("=")[1] for l in d if l.startswith("duration=")))}
        else: src_info = {"url": mu, "offset": 0, "dur": None}
        if src_info["url"]:
            def note():
                q = qload(); x = next(i for i in q["candidates"] if i["id"] == a.id); x["clip"] = src_info; save(Q, q)
            transact(note, f"queue: source {a.id}")
        out({"id": a.id, "clip": "/tmp/clip.mp4", "ffprobe": d, "origin": e["origin"], "titles": e["titles"], "twitch": tw})
    else: out({"id": a.id, "type": "actu", "topic": e["topic"], "checks": e["checks"], "titles": e["titles"]})

def next_number(p):
    nums = [int(m.group(1)) for x in p["posts"] if (m := re.match(r"(\d{4})-", x["id"]))]
    if os.path.isdir(f"{ROOT}/posts"):
        nums += [int(m.group(1)) for d in os.listdir(f"{ROOT}/posts") if (m := re.match(r"(\d{4})-", d))]
    return max(nums, default=0) + 1

def cmd_reserve(a):
    name = {}
    def apply():
        q, p = qload(), pload(); e = next((i for i in q["candidates"] if i["id"] == a.id), None)
        nm = f"{next_number(p):04d}-{now().astimezone(PARIS).strftime('%d_%m_%Y')}-{a.categorie}"
        p["posts"].append({"id": nm, "status": "en_cours", "type": a.type, "topic": (e or {}).get("topic", a.id),
                           "origin": (e or {}).get("origin", ""), "source_tweet": (e or {}).get("source_tweet", ""),
                           "queue_id": a.id, "reserved_at_utc": iso(now())})
        if e: e["post_id"] = nm
        save(P, p); save(Q, q); name["n"] = nm
    transact(apply, f"journal: réserve {a.id}")
    out({"post": name["n"]})

def cmd_done(a):
    def apply():
        q, p = qload(), pload(); x = next(i for i in p["posts"] if i["id"] == a.post)
        x.update({"status": "publie", "published_at_utc": iso(now())})
        for k, v in (("instagram", a.ig), ("tiktok", a.tiktok), ("zernio_post_id", a.zernio), ("judge_score", a.judge), ("slot", a.slot), ("note", a.note)):
            if v: x[k] = v
        if a.hot: x["hot"] = True; x["hot_reason"] = a.hot
        e = next((i for i in q["candidates"] if i["id"] == x.get("queue_id")), None)
        if e: e["status"] = "publie"; e["post_id"] = a.post; e["closed_at_utc"] = iso(now())
        save(P, p); save(Q, q)
    transact(apply, f"journal: publié {a.post}"); out({"ok": a.post})

def cmd_fail(a):
    def apply():
        q, p = qload(), pload(); x = next(i for i in p["posts"] if i["id"] == a.post)
        x["status"] = "echec"; x["note"] = a.raison
        e = next((i for i in q["candidates"] if i["id"] == x.get("queue_id")), None)
        if e and e["status"] == "pris": e["status"] = "en_attente"
        save(P, p); save(Q, q)
    transact(apply, f"journal: échec {a.post}"); out({"ok": a.post})

def cmd_drop(a):
    def apply():
        q = qload(); e = next(i for i in q["candidates"] if i["id"] == a.id)
        if e.get("choix_alix") and not a.technique:
            raise SystemExit(f"{a.id} est un choix d'Alix : à produire quelle que soit la note. "
                             "Impossibilité technique ou contenu interdit seulement : --technique, et le lui dire dans le rapport.")
        e["status"] = "ecarte"; e["note"] = a.raison; e["closed_at_utc"] = iso(now()); save(Q, q)
    transact(apply, f"queue: écarté {a.id}"); out({"ok": a.id})

def cmd_push(a):
    push_paths(a.message, " ".join(a.paths)); out({"ok": True})

VUS = f"{ROOT}/state/vus.json"

def cmd_vus(a):
    """Journal de veille (30 nov. 2026) : chaque clip / sujet vidéo vu et écarté, gardé 7 jours, pour diagnostiquer les RATÉ d'Alix."""
    new = load(a.file, []) if a.file else []
    def fn():
        d = load(VUS, {"_doc": "Clips et sujets vidéo vus par la veille puis écartés (7 jours). Écrit par `lobby.py vus`, lu par la tâche Inspirations pour les RATÉ.", "items": []})
        t = now(); keep = [x for x in d["items"] if (t - parse(x["vu_utc"])).total_seconds() < 7 * 86400]
        seen = {x.get("url") for x in keep}
        for x in new:
            if x.get("url") and x["url"] not in seen:
                keep.append({"vu_utc": iso(t), **{k: x.get(k, "") for k in ("url", "compte", "sujet", "raison", "score")}}); seen.add(x["url"])
        d["items"] = keep; save(VUS, d); return len(keep)
    n = transact(fn, f"vus: +{len(new)}", "state/vus.json") if new else 0
    out({"ok": True, "ajoutes": len(new), "total": n})

TAIPEI = ZoneInfo("Asia/Taipei")
JDIR = f"{ROOT}/state/journal"

def cmd_journal(a):
    """Trace de chaque passage d'une tâche planifiée (1er déc. 2026), lue par le bilan quotidien de 11 h 35 (Taipei). Gardée 10 jours."""
    e = json.loads(open(a.file, encoding="utf-8").read())
    if not e.get("tache"): raise SystemExit("champ tache manquant")
    def fn():
        t = now(); os.makedirs(JDIR, exist_ok=True)
        f = f"{JDIR}/{t.astimezone(TAIPEI):%Y-%m-%d}.json"
        d = load(f, {"_doc": "Journal des tâches planifiées du Lobby (date de Taipei). Écrit par `lobby.py journal`, lu par `lobby.py bilan`.", "entrees": []})
        d["entrees"].append({"utc": iso(t), **e}); save(f, d)
        for x in os.listdir(JDIR):
            if x.endswith(".json") and x[:10] < f"{(t - dt.timedelta(days=10)).astimezone(TAIPEI):%Y-%m-%d}": os.remove(f"{JDIR}/{x}")
        return f
    f = transact(fn, f"journal: {e['tache']}", "state/journal")
    out({"ok": True, "fichier": os.path.relpath(f, ROOT)})

def cmd_bilan(a):
    """Matière du bilan quotidien : totaux des passages des dernières N heures, file, vus, ratés, questions."""
    t = now(); dep = t - dt.timedelta(hours=a.heures); entrees = []
    if os.path.isdir(JDIR):
        for x in sorted(os.listdir(JDIR)):
            if x.endswith(".json"):
                entrees += [e for e in load(f"{JDIR}/{x}", {}).get("entrees", []) if parse(e["utc"]) >= dep]
    passages = {}
    for e in entrees: passages.setdefault(e["tache"], []).append(e["utc"])
    veille = [e for e in entrees if e["tache"] == "veille"]
    S = lambda k: sum(int((e.get("stats") or {}).get(k) or 0) for e in veille)
    clips = {}
    for e in veille:
        for c in (e.get("stats") or {}).get("clips_vus", []):
            if c.get("url"): clips[c["url"]] = c
    streamers = {}
    for c in clips.values():
        k = (c.get("streamer") or "").strip() or "?"
        streamers[k] = streamers.get(k, 0) + 1
    tendances = [dict(x, passage_utc=e["utc"]) for e in veille for x in (e.get("stats") or {}).get("tendances", [])]
    tendances.sort(key=lambda x: (x.get("reactions") or 0), reverse=True)
    q = qload()
    en_file = [{"id": c["id"], "titre": (c.get("titles") or [c["topic"]])[0], "sujet": c["topic"], "streamer": c.get("origin"),
                "stats": c.get("stats", {}), "date_post_utc": c.get("source_time_utc"), "ajoute_utc": c["added_at_utc"],
                "score": c.get("score"), "a_sourcer": c.get("a_sourcer", False), "statut": c.get("status"),
                "found_by": c.get("found_by"), "lien": c.get("source_tweet")}
               for c in q["candidates"] if parse(c["added_at_utc"]) >= dep and not c.get("choix_alix")]
    vus = [x for x in load(VUS, {}).get("items", []) if parse(x["vu_utc"]) >= dep]
    rates = []
    rp = f"{ROOT}/juge/rates.md"
    if os.path.exists(rp):
        jours = {f"{(t - dt.timedelta(days=i)):%Y-%m-%d}" for i in range(a.heures // 24 + 2)}
        rates = [l[2:].strip() for l in open(rp, encoding="utf-8") if l.startswith("- ") and l[2:12] in jours]
    out({"fenetre": {"debut_utc": iso(dep), "fin_utc": iso(t)},
         "passages": {k: len(v) for k, v in passages.items()}, "passages_detail": passages,
         "veille": {"passages": len(veille), "tweets_lus": S("tweets_lus"), "tweets_tendance": S("tweets_tendance"),
                    "sources_hors_x": S("sources_hors_x"), "clips_vus": len(clips),
                    "top_streamers": sorted(streamers.items(), key=lambda x: -x[1])[:3], "tendances": tendances,
                    "collectes_partielles": [e["utc"] for e in veille if (e.get("stats") or {}).get("collecte_partielle")]},
         "en_file": en_file, "ecartes_journalises": len(vus), "rates": rates,
         "anomalies": [{"tache": e["tache"], "utc": e["utc"], "anomalie": e["anomalie"]} for e in entrees if e.get("anomalie")],
         "questions": [{"tache": e["tache"], "utc": e["utc"], "question": qq} for e in entrees for qq in e.get("questions", [])],
         "rapports": [{"tache": e["tache"], "utc": e["utc"], "rapport": e.get("rapport", "")} for e in entrees],
         "file_actuelle": {s: sum(1 for e in q["candidates"] if e["status"] == s) for s in ("en_attente", "pris", "publie", "expire", "ecarte")}})

def cmd_status(a):
    q, p = qload(), pload(); n, last = today_stats(p["posts"])
    out({"file": {s: sum(1 for e in q["candidates"] if e["status"] == s) for s in ("en_attente", "pris", "publie", "expire", "ecarte")},
         "posts_aujourdhui": n, "dernier_post": iso(last) if last else None})


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); sp = ap.add_subparsers(dest="cmd", required=True)
    for n in ("queries", "status"): sp.add_parser(n)
    s = sp.add_parser("sources"); s.add_argument("-n", type=int, default=20)
    s = sp.add_parser("slot"); s.add_argument("--hot", action="store_true")
    sp.add_parser("lot")
    s = sp.add_parser("proposer"); s.add_argument("post"); s.add_argument("fiche"); s.add_argument("--urgent", action="store_true"); s.add_argument("--a-juger", action="store_true")
    s = sp.add_parser("juger"); s.add_argument("post", nargs="?"); s.add_argument("verdict", nargs="?")
    for k in ("raison", "note", "titre", "legende", "consignes"): s.add_argument(f"--{k}")
    s = sp.add_parser("add"); s.add_argument("file", nargs="?")
    s = sp.add_parser("vus"); s.add_argument("file", nargs="?")
    s = sp.add_parser("journal"); s.add_argument("file")
    s = sp.add_parser("bilan"); s.add_argument("--heures", type=int, default=24)
    s = sp.add_parser("take"); s.add_argument("id"); s.add_argument("--no-twitch", action="store_true")
    s = sp.add_parser("reserve"); s.add_argument("id"); s.add_argument("type", choices=["reel"]); s.add_argument("categorie")
    s = sp.add_parser("done"); s.add_argument("post")
    for k in ("ig", "tiktok", "zernio", "judge", "slot", "hot", "note"): s.add_argument(f"--{k}")
    s = sp.add_parser("fail"); s.add_argument("post"); s.add_argument("raison")
    s = sp.add_parser("drop"); s.add_argument("id"); s.add_argument("raison"); s.add_argument("--technique", action="store_true")
    s = sp.add_parser("renvoyer"); s.add_argument("post")
    s = sp.add_parser("push"); s.add_argument("message"); s.add_argument("paths", nargs="+")
    a = ap.parse_args(); globals()["cmd_" + a.cmd](a)
