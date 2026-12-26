#!/usr/bin/env python3
"""Le Lobby : appels Gemini (API gratuite) pour la veille et la production, sans Claude.

Quotas gratuits (AI Studio, relevés le 18 déc. 2026) : ils sont comptés PAR PROJET et PAR MODÈLE.
  - modèles Flash (3.8, 3.6, 3…) : 5 requêtes/min, 20/jour chacun  → réservés à ce qui demande de regarder la vidéo ;
  - modèles Flash Lite : 15 requêtes/min, 500/jour                  → tri de la veille, garde-fou, sous-titres.
Quand un modèle répond 429 (quota du jour épuisé), on passe au suivant de la même famille.
Clé : secret GEMINI_API_KEY (projet Google « Lobby Actu », un projet par compte).
"""
import base64, json, os, re, subprocess, time, urllib.error, urllib.request

API = "https://generativelanguage.googleapis.com/v1beta"
_MODELES = None
_EPUISES = set()
STATS = {"appels": 0, "tokens": 0, "modeles": {}}


def _http(method, url, body=None, timeout=240):
    req = urllib.request.Request(url, data=json.dumps(body).encode() if body is not None else None, method=method,
                                 headers={"Content-Type": "application/json", "x-goog-api-key": os.environ["GEMINI_API_KEY"].strip()})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r: return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        try: return e.code, json.loads(e.read() or b"{}")
        except Exception: return e.code, {}
    except OSError as e: return 0, {"error": {"message": f"pas de réponse ({e})"}}   # délai dépassé, connexion coupée


def modeles(famille):
    """Modèles disponibles pour la clé, du préféré au moins bon. famille : 'flash' ou 'lite'."""
    global _MODELES
    if _MODELES is None:
        code, j = _http("GET", f"{API}/models?pageSize=200", timeout=60)
        _MODELES = [m["name"].split("/", 1)[1] for m in j.get("models", [])
                    if "generateContent" in m.get("supportedGenerationMethods", [])] if code == 200 else []
    def version(n):
        m = re.search(r"gemini-(\d+(?:\.\d+)?)", n); return float(m.group(1)) if m else 0
    if famille == "lite":
        alias, motif = "gemini-flash-lite-latest", r"^gemini-[\d.]+-flash-lite(-preview)?(-\d\d-\d{4})?$"
    else:
        alias, motif = "gemini-flash-latest", r"^gemini-[\d.]+-flash(-preview)?(-\d\d-\d{4})?$"
    trouves = sorted((n for n in _MODELES if re.match(motif, n)), key=lambda n: (-version(n), "preview" in n))
    ordre = [alias] + [n for n in trouves if n != alias]
    return [n for n in ordre if n not in _EPUISES]


def video_part(path, max_mo=15):
    """Vidéo réduite (360p, 15 i/s, son mono) en ligne dans la requête : Gemini voit l'image ET entend le son."""
    out = path.rsplit(".", 1)[0] + "_gemini.mp4"
    for crf in (30, 36, 42):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", path, "-vf", "scale=-2:360,fps=15", "-c:v", "libx264",
                        "-preset", "veryfast", "-crf", str(crf), "-c:a", "aac", "-ac", "1", "-b:a", "48k", out], check=True)
        if os.path.getsize(out) < max_mo * 1e6: break
    return {"inline_data": {"mime_type": "video/mp4", "data": base64.b64encode(open(out, "rb").read()).decode()}}


def image_part(path):
    mime = "image/png" if path.endswith(".png") else "image/jpeg"
    return {"inline_data": {"mime_type": mime, "data": base64.b64encode(open(path, "rb").read()).decode()}}


def demander(parts, famille="lite", systeme=None, temperature=0.3, essais_par_modele=3):
    """Envoie `parts` (textes, images, vidéo) et renvoie l'objet JSON produit par Gemini (toujours un dict)."""
    parts = [{"text": p} if isinstance(p, str) else p for p in parts]
    body = {"contents": [{"role": "user", "parts": parts}],
            "generationConfig": {"responseMimeType": "application/json", "temperature": temperature}}
    if systeme: body["systemInstruction"] = {"parts": [{"text": systeme}]}
    derniere = ""
    for m in modeles(famille):
        for essai in range(essais_par_modele):
            code, j = _http("POST", f"{API}/models/{m}:generateContent", body)
            if code == 200:
                try:
                    txt = "".join(p.get("text", "") for p in j["candidates"][0]["content"]["parts"])
                    res = json.loads(re.sub(r"^```(?:json)?\s*|\s*```$", "", txt.strip()))
                    if isinstance(res, list) and len(res) == 1: res = res[0]   # objet attendu, parfois rendu entre crochets (#0141)
                    if not isinstance(res, dict): raise ValueError("objet JSON attendu")
                except Exception as e:
                    derniere = f"{m} : réponse illisible ({e})"; continue
                u = j.get("usageMetadata", {}).get("totalTokenCount") or 0
                STATS["appels"] += 1; STATS["tokens"] += u; STATS["modeles"][m] = STATS["modeles"].get(m, 0) + 1
                return res
            msg = str(j.get("error", {}).get("message", ""))[:200]; derniere = f"{m} {code} : {msg}"
            if code == 429 and ("day" in msg.lower() or "per_day" in msg.lower() or "PerDay" in msg):
                _EPUISES.add(m); break                       # quota du jour épuisé : modèle suivant
            if code == 0: _EPUISES.add(m); break             # modèle muet : modèle suivant, et on ne l'attend plus de tout le passage
            if code in (429, 500, 503): time.sleep(20 * (essai + 1)); continue
            if code == 404: _EPUISES.add(m); break           # modèle inconnu pour cette clé
            raise RuntimeError(f"Gemini {derniere}")
        else:
            _EPUISES.add(m)
    raise RuntimeError(f"Gemini indisponible (quota du jour ?) — dernier : {derniere}")


if __name__ == "__main__":
    import sys
    if sys.argv[1:] == ["modeles"]:
        print(json.dumps({"flash": modeles("flash"), "lite": modeles("lite")}, indent=1))
