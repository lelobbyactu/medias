#!/usr/bin/env python3
"""Le Lobby — contrôle des livraisons Telegram après chaque production, Actu et SPORT (procédure : docs/controle.md).

Lecture seule, sans IA : lit l'état des deux dépôts et leurs workflows par l'API GitHub (commande `gh`), pour la dernière
session de production (11 h, 15 h ou 20 h Taipei).

  controle.py [--session 2026-12-23T07:00:00Z]
  -> JSON : ok (rien à réparer), en_cours (rappeler plus tard), problemes [{compte, code, detail}], recu, infos
"""
import argparse, base64, datetime as dt, json, re, subprocess

ACTU, SPORT = "lelobbyactu/medias", "lelobbyactu/sport"
SESSIONS_UTC = (3, 7, 12)      # production.yml des deux comptes : PLANNING dans worker/index.js
JUGE_MIN = 50                  # le juge Actu passe à :41, le juge SPORT à :50
VEILLE_MAX_MIN, BOT_MAX_MIN = 90, 45
ERREUR_SPORT = re.compile(r"ERREUR|Traceback|Error:|V2 rejetée|quota Gemini du jour|vidéo absente|manquant")
TAIPEI = dt.timezone(dt.timedelta(hours=8))


def parse(s): return dt.datetime.fromisoformat(s.replace("Z", "+00:00")) if s else None


def gh(path):
    r = subprocess.run(["gh", "api", path], capture_output=True, text=True)
    if r.returncode: raise RuntimeError(f"GitHub {path} : {(r.stderr or r.stdout).strip()[:200]}")
    return r.stdout


def fichier(repo, path):
    j = json.loads(gh(f"repos/{repo}/contents/{path}?ref=main"))
    if not j.get("content"): j = json.loads(gh(f"repos/{repo}/git/blobs/{j['sha']}"))   # plus de 1 Mo
    return json.loads(base64.b64decode(j["content"]))


def runs(repo, wf, n=10):
    return json.loads(gh(f"repos/{repo}/actions/workflows/{wf}/runs?per_page={n}"))["workflow_runs"]


def derniere_session(t):
    s = [(t - dt.timedelta(days=d)).replace(hour=h, minute=0, second=0, microsecond=0) for d in (0, 1) for h in SESSIONS_UTC]
    return max(x for x in s if x <= t)


def etat_production(rs, debut):
    """(etat, run) du dernier passage lancé depuis le début de la session : absent | en_cours | echec | ok."""
    rs = [r for r in rs if parse(r["created_at"]) >= debut]
    if not rs: return "absent", None
    r = max(rs, key=lambda x: x["created_at"])
    if r["status"] != "completed": return "en_cours", r
    return ("ok" if r["conclusion"] == "success" else "echec"), r


def bilan_production(compte, etat, r, pb):
    lien = r["html_url"] if r else ""
    if etat == "absent": pb(compte, "production_absente", "production.yml n'a pas été lancé pour cette session")
    if etat == "echec": pb(compte, "production_echec", f"{r['conclusion']} : {lien}")


def actu(debut, t, posts, entrees, etat, pb, infos, recu):
    juge_passe = t >= debut + dt.timedelta(minutes=JUGE_MIN)
    prod = [e for e in entrees if e["tache"] == "production" and parse(e["utc"]) >= debut]
    if etat == "ok" and not prod: pb("actu", "production_sans_trace", "le passage a réussi mais n'a rien écrit au journal")
    if prod:
        e = prod[-1]; infos.append("actu, production : " + e["rapport"][:900])
        rates = [l for l in e["rapport"].splitlines() if l.startswith("⚠️")]
        if rates or e.get("anomalie"): pb("actu", "montage_rate", " | ".join(rates) or e["anomalie"])
    for x in posts:
        s, nom = x["status"], f"{x['id']} « {(x.get('titre') or x.get('topic') or '').replace('|', ' ').replace('*', '')} »"
        cree, exp = parse(x.get("proposed_at_utc") or x.get("reserved_at_utc")), parse(x.get("expires_at_utc"))
        if exp and exp < t and s in ("a_juger", "a_valider", "retouche"): continue      # trop tard pour le rattraper
        verdict = parse((x.get("juge_claude") or {}).get("utc"))
        if s == "a_juger" and juge_passe: pb("actu", "juge_manque", f"{nom} attend encore le juge")
        if s == "a_valider" and not x.get("telegram_msg"): pb("actu", "telegram_manque", f"{nom} validé par le juge, pas envoyé")
        if s == "a_valider" and x.get("titre_rate"): pb("actu", "titre_rate", f"{nom} envoyé sans le titre du juge : {x['titre_rate']}")
        if s == "retouche" and etat != "en_cours" and (not verdict or verdict < debut): pb("actu", "v2_manquee", f"{nom} : retouche pas faite")
        if s == "en_cours" and etat != "en_cours" and cree and t - cree < dt.timedelta(days=1): pb("actu", "montage_coince", nom)
        if s == "echec" and cree and cree >= debut: pb("actu", "post_en_echec", f"{nom} : {x.get('note', '')}")
        if s == "ecarte_juge" and verdict and verdict >= debut: infos.append(f"actu : {nom} écarté par le juge ({x.get('note', '')[:150]})")
        if s == "retouche" and verdict and verdict >= debut: infos.append(f"actu : {nom} en V2, livrée à la prochaine production")
        # ce que cette session a livré : monté, jugé ou retouché (V2 citée au journal) depuis son début, et arrivé sur Telegram
        remonte = any(x["id"] in e["rapport"] for e in prod)
        if x.get("telegram_msg") and (remonte or any(d and d >= debut for d in (cree, verdict))): recu.append(f"Actu {nom}")


def sport(debut, t, posts, etat, log, pb, infos, recu):
    juge_passe = t >= debut + dt.timedelta(minutes=JUGE_MIN + 10)      # juge à :50, puis juge.yml applique ses verdicts
    livre = attend = False
    for x in posts:
        s, nom, cree = x["status"], f"{x['id']} « {x['titre']} »", parse(x["cree_utc"])
        envoi, frais = parse(x.get("envoi_utc")), parse(x["expires_utc"]) > t
        if envoi and envoi >= debut: livre = True; recu.append(f"SPORT {nom}")
        if not frais: continue
        if s in ("a_valider", "valide"): attend = True
        if s == "a_juger" and juge_passe: pb("sport", "juge_manque", f"{nom} attend encore le juge")
        if s == "a_valider" and not x.get("telegram_msg"): pb("sport", "telegram_manque", f"{nom} prêt, pas envoyé")
        if s == "v2_demandee" and etat != "en_cours" and juge_passe: pb("sport", "v2_manquee", f"{nom} : V2 pas remontée")
        if s == "rejete" and x.get("rejet") and cree >= debut: pb("sport", "post_en_echec", f"{nom} : {x['rejet']}")
    lignes = [l for l in log.splitlines() if l.strip()]
    erreurs = [l.strip()[:300] for l in lignes if ERREUR_SPORT.search(l)]
    if etat == "ok" and erreurs and not livre: pb("sport", "montage_rate", " | ".join(erreurs[:4]))
    attente = [l.strip() for l in lignes if "attend ta décision" in l]
    if attente: infos.append(f"sport : {attente[-1]}")
    elif etat == "ok" and not livre and not attend and not erreurs: infos.append("sport : rien de produit, sans erreur (" + " | ".join(lignes[-3:])[:300] + ")")


def log_production(repo, r):
    """Journal de l'étape Production, sans l'horodatage ni la commande affichée par GitHub."""
    job = json.loads(gh(f"repos/{repo}/actions/runs/{r['id']}/jobs"))["jobs"][0]["id"]
    txt = re.sub(r"(?m)^\ufeff?\d{4}-\d\d-\d\dT\S+Z ", "", gh(f"repos/{repo}/actions/jobs/{job}/logs"))
    i = txt.rfind("scripts/produire.py")
    j = txt.find("##[endgroup]", i); txt = txt[j + 12 if j >= 0 else max(i, 0):]
    return txt.split("Post job cleanup.")[0]


def controler(debut, t):
    problemes, infos, recu = [], [], []
    def pb(compte, code, detail): problemes.append({"compte": compte, "code": code, "detail": detail[:700]})
    en_cours = []

    e_actu, r = etat_production(runs(ACTU, "production.yml"), debut); bilan_production("actu", e_actu, r, pb)
    if e_actu == "en_cours": en_cours.append(f"production Actu : {r['html_url']}")
    entrees = []
    for jour in sorted({d.astimezone(TAIPEI).date().isoformat() for d in (debut, t)}):
        try: entrees += fichier(ACTU, f"state/journal/{jour}.json").get("entrees", [])
        except RuntimeError as ex:
            if "404" not in str(ex): raise
    actu(debut, t, fichier(ACTU, "state/published.json")["posts"], entrees, e_actu, pb, infos, recu)
    vu = parse(fichier(ACTU, "state/meta.json").get("last_veille_utc"))
    if not vu or t - vu > dt.timedelta(minutes=VEILLE_MAX_MIN): pb("actu", "veille_arretee", f"dernier passage : {vu}")

    e_sport, r = etat_production(runs(SPORT, "production.yml"), debut); bilan_production("sport", e_sport, r, pb)
    if e_sport == "en_cours": en_cours.append(f"production SPORT : {r['html_url']}")
    log = log_production(SPORT, r) if e_sport in ("ok", "echec") else ""
    sport(debut, t, fichier(SPORT, "state/posts.json")["posts"], e_sport, log, pb, infos, recu)
    for wf in ("bot.yml", "juge.yml"):      # bot : envoi, clics et publication ; juge : verdicts et V2
        ok = [parse(x["created_at"]) for x in runs(SPORT, wf) if x["conclusion"] == "success"]
        if not ok or t - max(ok) > dt.timedelta(minutes=BOT_MAX_MIN):
            pb("sport", f"{wf[:-4]}_arrete", f"dernier passage réussi de {wf} : {max(ok) if ok else 'aucun'}")
    return {"session_taipei": debut.astimezone(TAIPEI).strftime("%d/%m %H:%M"), "ok": not problemes and not en_cours,
            "en_cours": en_cours, "problemes": problemes, "recu": recu, "infos": infos}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--session", help="début de session UTC (défaut : la dernière)")
    a = ap.parse_args(); t = dt.datetime.now(dt.timezone.utc)
    print(json.dumps(controler(parse(a.session) if a.session else derniere_session(t), t), ensure_ascii=False, indent=1))
