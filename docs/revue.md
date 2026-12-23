# Revue des stats, mercredi et dimanche (décision d'Alix du 23 déc. 2026 ; remplace la revue hebdo du 14 déc.)

Tous les comptes : Lobby Actu et Lobby SPORT pour l'instant. But : un rapport court pour Alix et, seulement si les chiffres le justifient, une proposition de changement. La revue ne publie rien, ne lance ni Gemini ni Apify, et **ne change aucune consigne avant l'accord d'Alix**.

## 1. Lire les chiffres
1. `python3 scripts/revue.py` : tous les comptes, déjà calculés. Les stats viennent de `state/stats.json` de chaque dépôt, exporté de Zernio toutes les 6 h au plus (Actu : `veille.yml` ; SPORT : `bot.yml`, sur un autre compte Zernio).
2. Stats absentes ou vieilles de plus de 24 h : le dire en 1re ligne du rapport. Pour l'Actu seulement, secours par le connecteur Zernio (`analytics_get_analytics`, `accounts_get_follower_stats`). Ne jamais inventer un chiffre.
3. Contexte : `juge/stats.md`, refus et ratés récents (`juge/refus.md`, `juge/rates.md`), et pour le SPORT `memoire/consignes.md` et `state/retours.json`. Regarder aussi ce qui a manqué : créneaux sans post, posts expirés, échecs. Publier peu est souvent la première cause de vues faibles.
4. Pistes et changements en cours : mémoire du projet, `revue-stats.md`.

## 2. Conclure sans sur-réagir (règle d'Alix : une grande partie des stats ne s'explique pas)
- Un post qui perce ou qui rate n'est **jamais** une raison de changer. On le cite, sans inventer de cause.
- On raisonne en médianes, sur des posts d'au moins 48 h, par plateforme (jamais Instagram contre TikTok).
- Trois niveaux :
  - **Bruit** : tout le reste. Ne pas en parler, ou une ligne.
  - **Piste** : écart visible mais non prouvé. On la note dans `revue-stats.md`, on ne propose rien.
  - **Reco** : `revue.py` affiche `SIGNAL`, **et** la piste était déjà là à la revue précédente, **et** elle a une explication plausible. Exception : un problème factuel vérifiable (posts non publiés, format cassé, compte limité, règle officielle d'une plateforme) peut être proposé tout de suite.
- **Une reco au plus par compte et par revue.** « Rien à changer » est une conclusion normale.
- Un changement validé est laissé tranquille **2 semaines ou 10 posts** (le plus long des deux). Pendant ce temps, pas d'autre reco sur le même sujet. Ensuite : comparer avant / après, puis garder ou revenir en arrière (à valider aussi).
- Moins de 8 posts mûrs sur un compte : pas de reco tirée des vues.

## 3. Le rapport (en français, 150 mots maximum, lisible sur téléphone)
- Une ligne de conclusion.
- Un petit tableau par compte, une ligne par plateforme : posts, vues médianes (et les 28 jours d'avant), reste à 3 s, abonnés (et gain).
- Une ligne par compte : ce qu'on en retient, avec le meilleur post en lien.
- La reco éventuelle : quoi, pourquoi (chiffres), quel fichier change, comment on saura si ça marche. Sinon « Rien à changer ».
- Actu, une ligne : où en sont les seuils du sursis (médiane TikTok ≥ 800, 2 posts > 10 000 vues, 150 abonnés TikTok).

Une reco se pose à Alix avec une carte de décision : appliquer / ne pas appliquer.

## 4. Après l'accord d'Alix seulement
Modifier la partie concernée, dater « (règle d'Alix, <date>, revue des stats) », puis noter le changement et sa date de bilan dans `revue-stats.md`.

| Sujet | Lobby Actu (medias) | Lobby SPORT (sport) |
|---|---|---|
| Choix des sujets, exclusions | `docs/clips.md` §4 | `memoire/consignes.md` (6 000 caractères max), `config.json` |
| Titre, légende | `docs/clips.md` §5 | `memoire/consignes.md` |
| Montage, durée | `docs/montage.md` | `memoire/reglages.json`, `memoire/consignes.md` |
| Notation du juge | `docs/juge.md`, `juge/stats.md` | `docs/juge-claude.md` |
| Créneaux, nombre de posts | `config.json` (`slots`) **et** `worker/index.js` | `config.json` (`creneaux_paris`) |
| Sources suivies | `config.json` | `config.json` |

`juge/stats.md` est donné à Gemini à chaque notation : le modifier change la sélection, donc lui aussi attend l'accord d'Alix.

## Ajouter un compte
Exporter ses stats dans `state/stats.json` (copier `scripts/stats.py`), puis une ligne dans `COMPTES` de `scripts/revue.py`.
