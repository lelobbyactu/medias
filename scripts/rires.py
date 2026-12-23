#!/usr/bin/env python3
"""Le Lobby : repère les rires dans le son d'un clip (critère « gros rire » d'Alix, 23 déc. 2026).
Whisper n'écrit pas les rires ; YAMNet (modèle de sons de Google, gratuit, CPU, ~0,1 s par clip) les entend.

  rires.py <vidéo>   -> {"secondes": 3.4, "a": [12, 13, 14]} : durée totale de rire et instants (s)

Mesuré le 23 déc. : 12 rires réels sur 20 (ESC-50, extraits de 5 s) dépassent 1,5 s ; sur 24 vidéos du dépôt, 23 à zéro et une
à 3,9 s (0036, non réécoutée). Un rire couvert par une voix passe souvent inaperçu : pas de rire détecté ≠ personne ne rit.
"""
import json, os, subprocess, sys

MODELE = os.environ.get("YAMNET", "/tmp/yamnet.tflite")
CLASSES = [13, 15, 16, 17, 18]   # rire, gloussement, ricanement, fou rire, petit rire (14 = bébé, exclu)
FENETRE, PAS, HZ = 15600, 7800, 16000
SEUIL = 0.1
_I = None


def rires(video, duree=60):
    global _I
    import numpy as np
    from ai_edge_litert.interpreter import Interpreter
    if _I is None:
        _I = Interpreter(MODELE); _I.allocate_tensors()
    e, s = _I.get_input_details()[0], _I.get_output_details()[0]
    brut = subprocess.run(["ffmpeg", "-v", "error", "-i", video, "-t", str(duree), "-vn", "-ac", "1", "-ar", str(HZ), "-f", "f32le", "-"],
                          capture_output=True, check=True, timeout=60).stdout
    son = np.frombuffer(brut, np.float32); instants = []
    for k in range(0, max(1, len(son) - FENETRE + 1), PAS):
        x = son[k:k + FENETRE]
        _I.set_tensor(e["index"], np.pad(x, (0, FENETRE - len(x))).reshape(e["shape"])); _I.invoke()
        if _I.get_tensor(s["index"]).reshape(-1)[CLASSES].max() >= SEUIL: instants.append(k / HZ)
    return {"secondes": round(len(instants) * PAS / HZ, 1), "a": sorted({round(t) for t in instants})}


if __name__ == "__main__": print(json.dumps(rires(sys.argv[1])))
