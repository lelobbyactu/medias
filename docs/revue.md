# Revue hebdomadaire (décision d'Alix du 14 déc. 2026, après l'audit des stats)

Une fois par semaine, sur les posts des 7 derniers jours (stats Zernio relevées au moins 48 h après chaque post). But : une ligne de décision par semaine et un `juge/stats.md` à jour. Ne rien publier, ne rien modifier chez Zernio.

## Où lire les chiffres (Zernio, lecture seule)
- Posts et vues : `analytics_get_analytics` (`platform` = instagram puis tiktok, `from_date`, `view` = summary, `limit` 40, une page par appel). Pour le % de France et la rétention d'un post : même outil avec `post_id` (vue complète : `audienceCountries`, `retentionCurve`, `impressionSources`).
- Abonnés : `accounts_get_follower_stats` (journalier).
- Lien post ↔ juge : `state/published.json` (`instagram`, `tiktok`, `judge_score`, `format`, `nature`, `origin`).

## Indicateurs (par plateforme)
1. **Vues médianes par post** (et nombre de posts > 1 000 et > 10 000 vues).
2. **Abonnés gagnés pour 1 000 vues** (gain d'abonnés de la semaine ÷ vues de la semaine × 1 000).
3. **% de public français** (TikTok, moyenne des posts lus en vue complète).
4. **Rétention à 3 s** (TikTok : `retentionCurve["3"]`) et temps de visionnage moyen.
5. **Note du juge face aux vues** : médiane des vues des notes ≥ 8 contre ≤ 6,5 ; corrélation de rang si plus de 10 posts.
6. Refus d'Alix, « RATÉ » et leurs causes (`juge/refus.md`, `juge/rates.md`).
7. Créneau (12 h 30 / 18 h / 21 h / direct d'événement) et nature (gameplay / drama / événement) : vues médianes de chaque groupe.

## Sorties
- Mettre à jour `juge/stats.md` (repères, ce qui a marché, ce qui n'a pas marché, créneaux).
- Rapport court à Alix : les 7 indicateurs, le top 3 et le flop 3 avec la raison, puis **une** proposition de changement (à valider par Alix, jamais appliquée seule).
- Sursis (décision d'Alix du 14 déc. 2026) : on continue jusqu'à ce qu'Alix dise stop. La revue rappelle chaque semaine les seuils de l'audit (médiane TikTok ≥ 800 vues, au moins 2 posts > 10 000 vues, 150 abonnés TikTok) pour qu'il décide avec des chiffres.
