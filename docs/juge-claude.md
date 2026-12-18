# Juge Claude (18 déc. 2026, idée d'Alix)

La veille et la production tournent sans Claude (GitHub Actions + Gemini, `scripts/auto.py`). Avant Telegram, chaque vidéo
produite passe par le **juge Claude** : un filtre de qualité et de DA, pas un prédicteur de buzz (l'audit du 14 déc. a montré
que la note d'un juge ne prédit pas les vues). Les **choix d'Alix** et les **urgences** ne passent pas par lui.

## Ce que fait la tâche (3 fois par jour, 30 min après chaque production)
1. `python3 scripts/lobby.py juger` → posts au statut `a_juger` (titre, légende, note et grille de Gemini, ce que Gemini a compris,
   liens de la planche, de la cover et de la vidéo). Liste vide → « RAS juge », fin.
2. Pour chaque post : télécharger la planche (`curl -sfL -o /tmp/<post>.jpg <planche>`) et la regarder ; lire titre et légende.
3. Vérifier, avec `PIPELINE.md` (ligne éditoriale), `docs/clips.md` §4 (exclusions) et §5 (titre, légende), `juge/stats.md`
   et les 15 premiers refus de `juge/refus.md` :
   - **éliminatoires** : exclusion de `docs/clips.md` §4, titre mensonger ou qui décrit l'action sans chute, filigrane / bandeau /
     sous-titres d'un tiers visibles, image illisible ou cadrage raté, sujet qu'Alix a déjà refusé (même type, même streamer) ;
   - **DA** : titre 5-7 mots, 2-4 lignes, un seul `*mot*` surligné qui porte l'info, nom recherchable ; légende avec 1re phrase
     catchy, question finale, ligne de crédit, 5 hashtags max dont le streamer ou l'événement.
4. Verdict :
   - bon tel quel → `python3 scripts/lobby.py juger <post> ok --raison "<1 ligne>"` ;
   - bon sujet mais titre ou légende à corriger → `juger <post> ok --titre "<titre corrigé>" --legende "<légende corrigée>" --raison "…"`
     (même format : lignes séparées par `|`, un seul `*mot*` ; le titre de Gemini devient un titre alternatif) ;
   - éliminatoire → `juger <post> non --raison "<raison précise>"` (le post est écarté, il ne part pas sur Telegram).
   Dans le doute entre ok et non : **ok** (Alix tranche sur Telegram).
5. Rapport court : une ligne par post (verdict, titre final, raison).

Coût visé : quelques milliers de tokens par vidéo (une image + du texte), jamais de téléchargement ni de montage.
