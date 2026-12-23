#!/usr/bin/env python3
"""Chiffres de la revue des stats (mercredi et dimanche, docs/revue.md), pour tous les comptes. Ne modifie rien, sans IA.

  revue.py                 # tous les comptes
  revue.py --local <dir>   # lit le dépôt sport dans <dir> au lieu de GitHub (essai)

Un compte de plus = une ligne dans COMPTES, avec le même state/stats.json (voir scripts/stats.py).
"""
import datetime as dt, json, math, os, statistics as S, sys, urllib.request
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PARIS = ZoneInfo("Europe/Paris")
RAW = "https://raw.githubusercontent.com/lelobbyactu/sport/main"
COMPTES = [("Lobby Actu", ROOT, "state/published.json"), ("Lobby SPORT", RAW, "state/posts.json")]
MUR_H = 48          # un post plus jeune n'est pas jugé : ses vues montent encore
RECENT_J, REF_J, GROUPE_J = 7, 28, 60
# Un groupe ne « sort du lot » que s'il a N_MIN posts, une médiane ECART fois plus haute ou plus basse que le reste, et moins
# de P_MAX de chances que ce soit le hasard. Sans ce test, des vues tirées au sort donnaient 3 « tendances » sur 4 axes.
N_MIN, ECART, P_MAX = 8, 1.5, 0.01


def charger(base, rel):
    try:
        if base.startswith("http"):
            with urllib.request.urlopen(f"{base}/{rel}", timeout=60) as r: return json.load(r)
        with open(f"{base}/{rel}", encoding="utf-8") as f: return json.load(f)
    except Exception as e: return {"erreur": f"{rel} : {e}"}

def heure(s): return dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
def med(v): return round(S.median(v)) if v else None
def moy(v): return round(S.mean(v), 1) if v else None

def retention3(p):
    """% encore là après 3 s : courbe TikTok (en % ou en fraction), sinon 100 - taux de passage Instagram."""
    c = p.get("retentionCurve") or {}
    v = c.get("3") if isinstance(c, dict) else None
    if v is not None: return v * 100 if v <= 1 else v
    return 100 - p["reelsSkipRate"] if p.get("reelsSkipRate") else None

def france(p):
    c = p.get("audienceCountries") or {}
    v = c.get("FR") if isinstance(c, dict) else None
    return None if v is None else v * 100 if v <= 1 else v

def resume(posts):
    v = [p["views"] for p in posts]
    f = lambda g: moy([x for x in map(g, posts) if x is not None])
    return {"n": len(v), "mediane": med(v), "total": sum(v), ">1000": sum(x > 1000 for x in v), ">10000": sum(x > 10000 for x in v),
            "reste_3s_%": f(retention3), "visionnage_s": f(lambda p: (p.get("igReelsAvgWatchTime") or 0) / 1000 or None),
            "france_%": f(france)}

def creneau(p):
    h = heure(p["publie_utc"]).astimezone(PARIS).hour
    return "nuit 0-7 h" if h < 7 else "matin 7-11 h" if h < 11 else "midi 11-15 h" if h < 15 else "fin d'aprem 15-20 h" if h < 20 else "soir 20-24 h"

def duree(p):
    d = p.get("videoDurationSeconds")
    return None if not d else "< 15 s" if d < 15 else "15-35 s" if d <= 35 else "> 35 s"

def note(p):
    try: n = float(str(p["fiche"].get("judge_score")).split("/")[0])
    except ValueError: return None
    return "juge ≥ 8" if n >= 8 else "juge ≤ 6,5" if n <= 6.5 else "juge 7-7,5"

AXES = {"créneau": creneau, "durée": duree, "note du juge": note,
        "nature": lambda p: p["fiche"].get("nature"), "format": lambda p: p["fiche"].get("format")}

def p_hasard(a, b):
    """Mann-Whitney bilatéral (approximation normale) : compare les rangs, donc un seul post viral ne suffit pas."""
    u = sum((x > y) + 0.5 * (x == y) for x in a for y in b)
    n, m = len(a), len(b)
    z = (abs(u - n * m / 2) - 0.5) / math.sqrt(n * m * (n + m + 1) / 12)
    return math.erfc(max(z, 0) / math.sqrt(2))

def groupes(posts):
    """Pour chaque axe : médiane par groupe, et les seuls groupes dont l'écart avec le reste n'est pas du bruit."""
    for nom, axe in AXES.items():
        g = {}
        for p in posts:
            if axe(p): g.setdefault(axe(p), []).append(p["views"])
        if len(g) < 2: continue
        forts, testables = [], 0
        for k, v in g.items():
            reste = [x for j, w in g.items() if j != k for x in w]
            if len(v) < N_MIN or len(reste) < N_MIN: continue
            testables += 1
            r = max(S.median(v), 1) / max(S.median(reste), 1)
            if max(r, 1 / r) >= ECART and p_hasard(v, reste) < P_MAX: forts.append(f"{k} ×{r:.1f}")
        verdict = "SIGNAL : " + ", ".join(forts) if forts else "pas d'écart fiable" if testables else "trop peu de posts"
        print(f"  {nom} [{verdict}] : " + " · ".join(f"{k} {med(v)} (n={len(v)})" for k, v in sorted(g.items(), key=lambda x: -S.median(x[1]))))

def abonnes(stats, pf, vues7):
    for c in stats.get("comptes") or []:
        if c["platform"] != pf: continue
        serie = sorted(((stats.get("abonnes") or {}).get(c["_id"]) or []), key=lambda x: x["date"])
        t = f"{c.get('currentFollowers')}"
        if serie:
            limite = (heure(stats["maj_utc"]) - dt.timedelta(days=RECENT_J)).date().isoformat()
            avant = [x for x in serie if x["date"] <= limite] or serie[:1]
            gain = serie[-1]["followers"] - avant[-1]["followers"]
            t += f" ({gain:+.0f} depuis le {avant[-1]['date']}" + (f", {gain / vues7 * 1000:.2f} pour 1 000 vues)" if vues7 else ")")
        print(f"  abonnés : {t}")

def ligne(p):
    r = retention3(p)
    return (f"{p['views']} vues · {heure(p['publie_utc']).astimezone(PARIS):%d/%m %Hh%M} · {(p['legende'] or '')[:70]}"
            f" · reste à 3 s {'?' if r is None else round(r)} % · {p.get('videoDurationSeconds') or '?'} s · {p.get('url')}")

def compte(nom, base, rel_posts, t):
    print(f"\n===== {nom} =====")
    stats, etat = charger(base, "state/stats.json"), charger(base, rel_posts)
    if "erreur" in stats: return print(f"⚠️ stats absentes ({stats['erreur']})")
    age = (t - heure(stats["maj_utc"])).total_seconds() / 3600
    print(f"relevé du {heure(stats['maj_utc']).astimezone(PARIS):%d/%m %Hh%M} Paris" + (f" ⚠️ vieux de {age:.0f} h" if age > 24 else ""))
    fiches = {p["id"]: p for p in etat.get("posts", [])}
    tous = [{**p, "views": p.get("views") or 0, "fiche": fiches.get(p.get("post")) or {}} for p in stats["posts"] if p.get("publie_utc")]
    for pf in ("instagram", "tiktok"):
        pp = [p for p in tous if p["plateforme"] == pf]
        if not pp and not any(c["platform"] == pf for c in stats.get("comptes") or []): continue
        jours = lambda p: (t - heure(p["publie_utc"])).total_seconds() / 86400
        murs = [p for p in pp if jours(p) >= MUR_H / 24]
        rec = [p for p in murs if jours(p) < RECENT_J + MUR_H / 24]
        ref = [p for p in murs if RECENT_J + MUR_H / 24 <= jours(p) < RECENT_J + MUR_H / 24 + REF_J]
        print(f"\n--- {nom} / {pf} ---")
        print(f"  7 derniers jours mûrs : {json.dumps(resume(rec), ensure_ascii=False)}")
        print(f"  {REF_J} jours d'avant    : {json.dumps(resume(ref), ensure_ascii=False)}")
        abonnes(stats, pf, sum(p["views"] for p in pp if jours(p) < RECENT_J))
        if len(pp) > len(murs): print("  trop jeunes (< 48 h, non jugés) :"); [print("   ", ligne(p)) for p in pp if p not in murs]
        tri = sorted(rec, key=lambda p: -p["views"])
        print("  posts de la période, du plus au moins vu :"); [print("   ", ligne(p)) for p in tri]
        groupes([p for p in murs if jours(p) < GROUPE_J])

def main():
    t = dt.datetime.now(dt.timezone.utc)
    local = sys.argv[sys.argv.index("--local") + 1] if "--local" in sys.argv else None
    for nom, base, rel in COMPTES: compte(nom, local if local and base == RAW else base, rel, t)

if __name__ == "__main__": main()
