# Montage et envoi en validation

## 7. Montage d'un clip
Deux formats, choisis par la qualité de la source (ligne éditoriale d'Alix) :
- **9:16 (format principal)**, `make_reel_916.py`, même vidéo sur Instagram et TikTok : **titre en haut**, webcam du streamer, **sous-titres au milieu** (bande noire), **gameplay en bas** (recadré en 4:3). Seulement si la webcam ET le gameplay recadré sont de qualité acceptable.
- **16:9 (secours)**, `make_reel.py` : le clip tel qu'on le voit en live, **titre en haut**, **sous-titres en bas** (sous la vidéo). **Instagram + TikTok (depuis le 2 déc. 2026).**
Dans les deux cas : **uniquement nos sous-titres** (sous-titres incrustés d'un tiers : version brute ou zone masquée, jamais gardés) (règle d'Alix, 2 déc. 2026) ; pas de crédit ni de nombre de vues à l'écran (crédit dans la légende), sous-titres DA (Unbounded ExtraBold 58 px, capitales, blanc à contour noir, mot prononcé en jaune, une ligne sans mot coupé, gros mots masqués sauf la 1re lettre).

1. Le clip est dans `/tmp/clip.mp4` (fait par `python3 scripts/lobby.py take <id>`). `take` cherche le même moment en clip Twitch et, s'il le trouve, remplace `/tmp/clip.mp4` par la version d'origine 1080p60 ou plus (original X dans `/tmp/clip_x.mp4`). Champ `twitch` : si `found`, crédit `twitch.tv/<chaîne>` et `twitch.channel` sert au montage ; sinon crédit X. `found: false` n'est jamais bloquant.
2. Numéro et nom du post : `python3 scripts/lobby.py reserve <id> reel Clips` → `NNNN-JJ_MM_AAAA-Clips`.
3. **Montage 9:16** : `python3 scripts/make_reel_916.py --video /tmp/clip.mp4 --post <nom> --title "Ligne 1|Ligne 2 *mot*" [--start S --end E] [--channel <twitch.channel>] 2>&1 | grep -v WARN` (~1 min ; couper les temps morts). Il trouve seul la webcam (pleine largeur, ou plus petite et centrée ; mise en page sans webcam s'il n'y en a pas) et place le cadre du jeu à côté. Transcription ~10 s (+ installation de faster-whisper et ~1,6 Go de modèle au premier montage d'une exécution).
   **Relecture des sous-titres** (avant le garde-fou) : lire `sous_titres` et `mots_incertains`. Mot faux ou absurde → le retirer de `posts/<nom>/<nom>_soustitres.json` (ou corriger seulement le champ `mot` si le bon mot est certain ; retirer aussi les petits mots orphelins), puis relancer la même commande avec `--subs-json posts/<nom>/<nom>_soustitres.json`. Dans le doute, on retire. « A » → « À » quand c'est évident. Texte majoritairement faux ou personne ne parle (musique, jeu) → `--no-subs`.
4. **Garde-fou** (`docs/juge.md` §6bis) sur `posts/<nom>/<nom>_planche.jpg` (une seule image) :
   - **OK** → Instagram + TikTok (même vidéo).
   - **SPONSOR** (logo de marque d'overlay, QR ; aussi si le script renvoie `"qr": true`) → même vidéo, Instagram + TikTok (décision d'Alix du 26 nov. : le sponsor d'overlay passe aussi sur TikTok).
   - **NON** (le format ne change plus les réseaux : tout part sur Instagram + TikTok) → une seule correction si le défaut est le cadrage (`--cam x,y,w,h`, `--no-cam` ou `--game-x X`, espace 1920x1080) puis nouveau garde-fou ; sinon **16:9** (étape 5).
5. **16:9** (si `make_reel_916.py` renvoie `"ok": false` — cinématique, zoom excessif, pas de place pour le 4:3 — ou garde-fou NON après correction) : `python3 scripts/make_reel.py --video /tmp/clip.mp4 --post <nom> --title "<même titre>" [--start S --end E]` (sous-titres automatiques en bas, même relecture qu'à l'étape 3 avec `--subs-json` ou `--no-subs`), relire `<nom>_cover.jpg`, puis **Instagram + TikTok** (décision d'Alix du 2 déc. 2026 : tout part partout, quel que soit le format). Rapport : « 16:9 : <raison> ».
6. Après un OK ou un SPONSOR, si la chaîne n'est pas encore dans `config.json` → `tiktok_layouts` : `python3 scripts/make_reel_916.py --video /tmp/clip.mp4 --post <nom> --channel <chaîne> --check-only --save-layout --out-dir /tmp/chk 2>&1 | grep -v WARN` (mémorise la webcam ; `config.json` part avec le push du post).
7. Vérifier la durée, le son (`has_audio`), la taille (**< 49 Mo**, limite Telegram de 50 Mo : sinon recompresser avant `proposer` ; règle d'Alix, 4 déc. 2026). `_planche.jpg` et `_fond.png` restent dans le dossier du post (archive), jamais publiés.

### Règles d'Alix du 3 déc. 2026
- **Actus GTA VI en anglais** : sous-titres FR traduits à la main et relus (ex. l'acteur qui le révèle à son fils : ça marche bien). (règle d'Alix, 3 déc. 2026)
- **Crédit** : si on voit et entend clairement le créateur parler (ex. La Menace), on le crédite lui, même sans avoir retrouvé son clip d'origine (pas le relais). (règle d'Alix, 3 déc. 2026)
- **Clips déjà montés par d'autres** : enlever tout ajout de montage non indispensable (noms de coups, touches de manette, textes incrustés). TikTok a retiré du « Pour toi » le clip des coups de Lucia (« pas assez original ») ; on évite de reprendre des montages tout faits. (règle d'Alix, 3 déc. 2026)

### Règles d'Alix du 14 déc. 2026 (audit des stats, priment sur ce qui précède en cas d'écart)
- **Démarrer sur l'action** : couper les 1 à 3 premières secondes de mise en contexte (`--start`) pour que l'image 1 montre l'action ou la phrase choc. Chez nous, la moitié du public part avant 3 s sur un clip ordinaire.
- **Durée cible 15 à 35 s** (couper après la réaction, `--end`). Jusqu'à 50 s seulement pour un moment d'événement ou un clip qui garde la tension jusqu'au bout.
- **Titre de 5 à 7 mots**, lisible en 1 seconde (toujours 2 à 4 lignes, un seul surligneur).
- **Nom recherchable** : le nom de l'événement, du streamer ou du jeu figure dans le titre ou la 1re phrase de la légende, et en hashtag (ex. #fokus, #laink, #zevent). Les vues venues de la recherche ont porté les meilleurs posts TikTok.

## 7ter. Reprise d'un post choisi par Alix (`reprise: true`)
Pas de clip Twitch brut : la source est la vidéo du post (déjà recadrée si besoin ; `take` la télécharge).
- Toujours `make_reel.py` (jamais `make_reel_916.py`) : `python3 scripts/make_reel.py --video /tmp/clip.mp4 --post <nom> --title "…" [--start S --end E]`. Vertical → plein écran avec titre ; sinon cadre sous le titre. Format noté 16:9 → **Instagram + TikTok** (règle du 2 déc. 2026) (une vidéo reprise est le cas « non original » que TikTok pénalise).
- **Filigranes, signatures et bandeaux d'un tiers : retirés** (recadrage ou masquage) ; on ne garde que les éléments de notre DA, la source va dans la légende (règle d'Alix, 2 déc. 2026), remplace la règle du 28 nov. Chercher d'abord la version brute. Couper aussi écran de fin et temps morts.
- Plus de 60 s : garder les 20 à 60 meilleures secondes (90 maximum).
- Notre titre en français, jamais celui du post mot pour mot (reprendre l'idée ou l'humour qu'Alix a aimé : champ `angle`). Sous-titres seulement si quelqu'un parle (`--no-subs` sinon, ou si c'est une musique).
- Légende : texte + question, puis `Vidéo : <credit>`, puis hashtags.
- Fiche sans `garde_fou`. Qualité ou cadrage limite : le clip part quand même, Alix juge sur Telegram (le signaler dans le rapport).

## 8. Envoi en validation (Claude ne publie jamais)
1. **Réserver** : fait par `lobby.py reserve`.
2. Pousser : `python3 scripts/lobby.py push "post <nom>" posts/<nom> config.json`.
3. `python3 scripts/lobby.py proposer <nom> <fiche.json>` (format de la fiche : `docs/production.md` §7 ; `--urgent` pour un drama brûlant). GitHub Actions envoie la vidéo sur Telegram et publie après validation.
4. Montage impossible : `python3 scripts/lobby.py fail <nom> "<raison>"`.
5. Sorties de commandes : toujours silencieuses (`-q`, `| tail -3`), ne jamais afficher un JSON entier.
