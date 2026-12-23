#!/usr/bin/env python3
"""Le Lobby : ce qui est DIT (et les RIRES) dans les nouveaux clips Twitch, pour que le tri de la veille ne juge plus sur le seul titre
(accord d'Alix, 23 déc. 2026). Sans IA payante ni quota Gemini : même outil que nos sous-titres (faster-whisper, CPU).

  transcrire.py liste   -> choisit les clips à écouter → /tmp/lot/a_ecouter.json (et `nombre=N` pour GitHub Actions)
  transcrire.py run     -> télécharge et transcrit → /tmp/lot/parole.json {id: {"parole": texte, "rire": {…}}}, lu par auto.py veille

Réglages : config.json → sources.twitch.transcription. Un clip en échec est ignoré : le tri a lieu quand même.
"""
import json, os, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lobby as L

LOT = "/tmp/lot"; LISTE, PAROLE = f"{LOT}/a_ecouter.json", f"{LOT}/parole.json"


def reglages(): return L.cfg()["sources"]["twitch"].get("transcription", {})

def a_ecouter(items, r):
    """Clips Twitch du passage, les plus récents d'abord (l'avance se joue là), puis la pré-note mécanique."""
    clips = [i for i in items if i.get("kind") == "twitch_clip" and L.parse(i.get("created_utc"))]
    age = lambda i: (L.now() - L.parse(i["created_utc"])).total_seconds() / 3600
    clips.sort(key=lambda i: (age(i) > 36, -(i.get("hint") or 0), age(i)))
    return clips[:r.get("max_clips", 10)]

def liste():
    os.makedirs(LOT, exist_ok=True); r = reglages(); choix = []
    if r.get("on"):
        s = subprocess.run([sys.executable, f"{L.ROOT}/scripts/lobby.py", "sources", "-n", "40"], capture_output=True, text=True, check=True)
        choix = [{"id": i["id"], "url": i["url"]} for i in a_ecouter(json.loads(s.stdout).get("items", []), r)]
    json.dump(choix, open(LISTE, "w"))
    print(f"{len(choix)} clip(s) à écouter")
    if os.environ.get("GITHUB_OUTPUT"): print(f"nombre={len(choix)}", file=open(os.environ["GITHUB_OUTPUT"], "a"))

def run():
    import rires, subtitles
    from faster_whisper import WhisperModel
    r = reglages(); fin = time.time() + r.get("duree_max_s", 420); textes = {}; modele = None
    for n, c in enumerate(json.load(open(LISTE))):
        if time.time() > fin: print("durée maximale atteinte"); break
        p = f"{LOT}/ecoute_{n}.mp4"
        try:
            subprocess.run(["yt-dlp", "-q", "--no-warnings", "-f", "360/480/worst", "-o", p, c["url"]], check=True, timeout=60)
            modele = modele or WhisperModel(subtitles.MODEL, device="cpu", compute_type="int8")
            x = {"parole": " ".join(w[2] for w in subtitles.transcribe(p, 0, 60, modele))[:r.get("max_caracteres", 900)]}
            try: x["rire"] = rires.rires(p)
            except Exception as e: print(f"rires non mesurés : {type(e).__name__} {str(e)[:150]}")
            textes[c["id"]] = x
        except Exception as e: print(f"{c['url']} : {type(e).__name__} {str(e)[:150]}")
        finally:
            if os.path.exists(p): os.remove(p)
        json.dump(textes, open(PAROLE, "w", encoding="utf-8"), ensure_ascii=False)   # à chaque clip : rien de perdu si on coupe
    print(f"{len(textes)} clip(s) transcrit(s)")

if __name__ == "__main__": {"liste": liste, "run": run}[sys.argv[1]]()
