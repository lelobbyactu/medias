# Journal des tâches et bilan quotidien (1er déc. 2026)

Chaque tâche planifiée (veille, production, inspirations, urgence) laisse une trace à la fin de CHAQUE passage, même « RAS » ou en échec :
écrire `/tmp/journal.json` puis `python3 scripts/lobby.py journal /tmp/journal.json` (écrit `state/journal/<date de Taipei>.json`, gardé 10 jours, push automatique).

```json
{"tache": "veille | production | inspirations | urgence",
 "rapport": "le rapport final, tel qu'écrit",
 "anomalie": "texte de la 1re ligne d'anomalie, sinon vide",
 "questions": ["question précise pour Alix, avec le lien et ce qu'on ferait par défaut"],
 "stats": {}}
```

**Questions** : tout ce sur quoi la tâche a hésité et où la réponse d'Alix améliorerait la sélection (sujet jugé limite, streamer inconnu à ajouter ou non à la liste blanche, source introuvable, règle qui se contredit, clip écarté de peu). Une question = une phrase + le lien + le choix fait par défaut. Pas de question de remplissage : liste vide si rien.

**stats de la veille** (les autres tâches : `{}` ou leurs chiffres utiles, ex. `{"envoyes": 3, "ecartes": 1}`) :
- `tweets_lus`, `comptes` (distincts), `tweets_tendance` (ramenés par la recherche par tendance), `sources_hors_x` (Twitch + Reddit lus), `collecte_partielle` (true/false) ;
- `clips_vus` : un objet par CLIP VIDÉO de stream vu (retenu ou écarté), `{"url", "streamer" (login ou nom du streamer filmé, pas le compte qui reposte), "retenu": true/false}` ;
- `tendances` : les sujets trouvés par la recherche par tendance (`x_trends`, comptes non suivis) que tu as RÉELLEMENT analysés, un objet par sujet regroupé : `{"sujet", "tweets" (nombre), "reactions" (likes + reposts + réponses du meilleur tweet), "meilleur_tweet" (URL), "resultat" ("en file", "en file a_sourcer" ou "écarté : <raison>")}`.

**Stats au moment du sourcing** : dans `/tmp/add.json`, chaque candidat porte `stats` = `{"vues", "likes", "commentaires", "reprises", "abonnes", "releve_utc"}` du tweet ou de l'élément source au moment de la veille (valeurs lues, jamais inventées ; inconnu → absent).

Le bilan de 11 h 35 (Taipei) lit `python3 scripts/lobby.py bilan` (24 h glissantes).
