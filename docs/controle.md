# Contrôle des livraisons Telegram (23 déc. 2026, demande d'Alix)

Une tâche Claude planifiée passe à 11 h 55, 15 h 55 et 20 h 55 (Taipei), environ 10 min après l'heure où les vidéos doivent être
sur Telegram : la production part à :00, le juge Actu passe à :41 et l'envoi suit dans la minute ; le SPORT (série Top 50) part
sur Telegram dès la fin de sa production. Elle vérifie les deux comptes et répare ce qui a cassé, sans attendre Alix.

## Déroulé
1. `python3 scripts/controle.py` (lecture seule, sans IA, quelques secondes).
2. `ok: true` → une ligne à Alix (ce qu'il a reçu, ou pourquoi il n'y a rien), fin. Ne rien lire d'autre : un passage sans
   problème doit coûter le moins possible.
3. `en_cours` non vide → la production déborde : se rappeler 15 min plus tard, au plus 3 fois, puis reprendre au point 1.
4. `problemes` → réparer selon le tableau, relancer le script pour vérifier, puis le dire à Alix.

**Pas un problème** : rien d'assez bon dans la file (les `infos` le disent), vidéo écartée par le juge, V2 prévue à la prochaine
production, SPORT qui attend la décision d'Alix (la série ne monte pas le moment suivant tant qu'il n'a pas cliqué).

## Réparer

| code | quoi faire |
|---|---|
| `production_absente` | Lancer `production.yml` (Actu avec `planifie=oui`). Si ça se répète : horloge du Worker (`worker/index.js`, PLANNING) ou jeton `GH_DISPATCH_TOKEN`. |
| `production_echec`, `production_sans_trace`, `montage_rate`, `montage_coince`, `post_en_echec` | Lire le journal du run, trouver la cause, corriger le code s'il est en cause, puis relancer la production une seule fois. |
| `juge_manque` | Actu : faire le travail du juge soi-même, `docs/juge-claude.md` à la lettre. SPORT : `docs/juge-claude.md` du dépôt sport. |
| `telegram_manque` | Actu : lancer `telegram.yml`. SPORT : lancer `bot.yml` avec `cmd=envoyer`. Lire le journal si l'envoi échoue encore. |
| `titre_rate` | Lire « titre non incrusté » dans le journal de `telegram.yml`, corriger, puis lancer `decision.yml` (`numero`, `action=titre`, `valeur=<titre du juge>`) : la vidéo repart à Alix avec le bon titre. |
| `v2_manquee` | Lire pourquoi dans le journal de production, corriger ; SPORT : `juge.yml` puis production ; Actu : production. |
| `veille_arretee`, `bot_arrete`, `juge_arrete` | Lire le dernier run du workflow, corriger, le relancer. |

Lancer un workflow : `gh api -X POST repos/lelobbyactu/<medias|sport>/actions/workflows/<fichier>/dispatches -f ref=main -f 'inputs[planifie]=oui'`.

## Limites
- **Une relance de production par compte et par session au plus** : chacune consomme le quota gratuit de Gemini. Quota du jour
  épuisé (429 « PerDay ») → ne pas relancer, il revient à minuit heure du Pacifique ; le dire à Alix.
- Zéro dépense : aucun outil payant, pas de run Apify lancé à la main.
- Corriger du code = branche, PR, test, fusion (règle d'Alix du 20 déc.), jamais de seuil baissé ni de juge contourné pour
  « faire passer » une vidéo.
- Ne jamais publier, valider ou refuser à la place d'Alix.
- Il faut Alix (cookies YouTube expirés, jeton GitHub, clé d'API, crédit) → lui dire en une phrase quoi faire, avec le lien.
- Une panne déjà vue la veille se corrige à la cause, pas par une nouvelle relance.
