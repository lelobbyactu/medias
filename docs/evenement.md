# Soirée Fokus (escalade) de Kaatsup, 5 déc. 2026, 18 h (Paris) : demande d'Alix

Temporaire. Une tâche dédiée passe chaque heure à partir de 19 h 05 (Paris) : veille ciblée + production, **2 vidéos par passage** envoyées sur Telegram. Mêmes règles que d'habitude (`docs/clips.md`, `docs/juge.md`, `docs/montage.md`, `docs/production.md` à partir du `take`).

- Sources : clips de la chaîne Twitch `kaatsup` (`python3 scripts/twitch_source.py top --channel kaatsup --hours 24 -n 20`) et X (Apify `xquik/x-tweet-scraper`, toujours avec `callOptions.timeout` 480 s, `abort-actor-run` si on abandonne un run en cours).
- File : `nature: "evenement"`, `topic_key` commençant par `fokus-`, `origin: "kaatsup"`, `found_by: "evenement"`.
- `lobby.py lot` ne sert pas ici : prendre les ids ajoutés par `lobby.py add`. Stock et `lot_max` ne s'appliquent pas à cette soirée (`lobby.py` : `est_evt`, plafond propre de 2 vidéos par 45 min).
- Jamais deux fois le même moment (vérifier `state/published.json` et `state/queue.json`).
- Publication inchangée : validation d'Alix, créneaux habituels, plafonds habituels. Jamais `--urgent`.
