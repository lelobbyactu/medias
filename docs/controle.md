# Contrôle quotidien des deux comptes (23 déc. 2026, demande d'Alix ; publication ajoutée le 26 déc.)

Une tâche Claude planifiée passe une fois par jour à 20 h 55 (Taipei), soit 13 h 55 à Paris : après les productions (Actu 15 h et
20 h, SPORT 11 h et 15 h) et les juges (Actu 20 h 41, SPORT 15 h 50), et avant les publications du soir. Elle vérifie que les posts
de la veille sont en ligne (Actu 18 h et 21 h, SPORT 20 h, heure de Paris) et que ceux du soir sont prêts, puis répare, sans attendre Alix.

**Mode auto** (règle d'Alix, 26 déc. 2026, jusqu'au 6 janvier 2027) : rien n'arrive plus sur Telegram à valider. Le juge valide, la
publication part seule. Telegram ne sert qu'aux posts en ligne et aux **problèmes qui empêchent un post** (demande d'Alix).

## Prévenir Alix sur Telegram
Quand un problème empêche un post de partir et n'est pas réparé (cookies YouTube refusés, jeton, crédit, panne), en une ou deux phrases,
avec ce qu'Alix doit faire s'il y a quelque chose à faire. Vaut pour les deux comptes, une seule fois par panne :
`gh api -X POST repos/lelobbyactu/medias/actions/workflows/telegram.yml/dispatches -f ref=main -f 'inputs[message]=⚠️ …'`
Un créneau sauté parce que rien n'était assez bon n'est pas un problème : pas de message.

## Déroulé
1. `python3 scripts/controle.py` (lecture seule, sans IA, quelques secondes).
2. `ok: true` → une ligne à Alix (ce qui est en ligne depuis la veille, ce qui part ce soir), fin. Ne rien lire d'autre : un passage sans
   problème doit coûter le moins possible.
3. `en_cours` non vide → la production déborde : se rappeler 15 min plus tard, au plus 3 fois, puis reprendre au point 1.
4. `problemes` → réparer selon le tableau, relancer le script pour vérifier, puis le dire à Alix.

**Pas un problème** : créneau sauté faute de vidéo assez bonne, SPORT qui ne produit rien car deux vidéos sont d'avance, rien d'assez bon dans la file (les `infos` le disent), vidéo écartée par le juge, V2 prévue à la prochaine
production, SPORT qui attend la décision d'Alix (la série ne monte pas le moment suivant tant qu'il n'a pas cliqué).

## Réparer

| code | quoi faire |
|---|---|
| `production_absente` | Lancer `production.yml` (Actu avec `planifie=oui`). Si ça se répète : horloge du Worker (`worker/index.js`, PLANNING) ou jeton `GH_DISPATCH_TOKEN`. |
| `production_echec`, `production_sans_trace`, `montage_rate`, `montage_coince`, `post_en_echec` | Lire le journal du run, trouver la cause, corriger le code s'il est en cause, puis relancer la production une seule fois. |
| `juge_manque` | Actu : faire le travail du juge soi-même, `docs/juge-claude.md` à la lettre. SPORT : `docs/juge-claude.md` du dépôt sport. |
| `publication_manquee` | Lire les runs de `publish.yml` (Actu) ou `bot.yml` (SPORT) autour du créneau. Actu : créneau sauté exprès si seules des vidéos du streamer des 2 derniers posts étaient validées (`max_same_streamer_row`). Sinon corriger la cause ; ne pas publier hors créneau, la vidéo part au suivant. |
| `publication_echec` | Lire la raison de Zernio (`note`), corriger. La vidéo suivante a déjà pris la place une heure après le créneau. |
| `telegram_manque` | Actu : lancer `telegram.yml`. SPORT : lancer `bot.yml` avec `cmd=envoyer`. Lire le journal si l'envoi échoue encore. |
| `titre_rate` | Lire « titre non incrusté » dans le journal de `telegram.yml`, corriger, puis lancer `decision.yml` (`numero`, `action=titre`, `valeur=<titre du juge>`) : elle repart avec le bon titre (en mode auto, elle est alors validée). |
| `v2_manquee` | Lire pourquoi dans le journal de production, corriger ; SPORT : `juge.yml` puis production ; Actu : production. |
| `veille_arretee`, `bot_arrete`, `juge_arrete` | Lire le dernier run du workflow, corriger, le relancer. |

Lancer un workflow : `gh api -X POST repos/lelobbyactu/<medias|sport>/actions/workflows/<fichier>/dispatches -f ref=main -f 'inputs[planifie]=oui'`.

## Limites
- **Une relance de production par compte et par session au plus** : chacune consomme le quota gratuit de Gemini. Quota du jour
  épuisé (429 « PerDay ») → ne pas relancer, il revient à minuit heure du Pacifique ; le dire à Alix.
- Zéro dépense : aucun outil payant, pas de run Apify lancé à la main.
- Corriger du code = branche, PR, test, fusion (règle d'Alix du 20 déc.), jamais de seuil baissé ni de juge contourné pour
  « faire passer » une vidéo.
- Mode auto : seul le juge valide (`docs/juge-claude.md`) ; ne jamais publier soi-même. Hors mode auto, ne rien décider à la place d'Alix.
- Il faut Alix (cookies YouTube expirés, jeton GitHub, clé d'API, crédit) → le lui dire en une phrase sur Telegram (voir plus haut), avec le lien.
- Une panne déjà vue la veille se corrige à la cause, pas par une nouvelle relance.
