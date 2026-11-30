# Clips : choisir un clip, titre, description, hashtags (lu par la veille §4 et par le créneau)

## 4. Choisir un clip — LE SUJET D'ABORD, LE FORMAT ENSUITE (décision d'Alix du 30 nov. 2026)
**Exception qui prime : les choix d'Alix** (envoyés par « Lobby inspi », champ `choix_alix` ; `docs/inspi.md`) passent en production sans appliquer les critères de ce §4 (type, streamer, fraîcheur, score, exclusions éditoriales). Les règles de titre et de légende (§5) s'appliquent. La veille, elle, continue d'appliquer ce §4.
Le Lobby publie des **clips vidéo de stream** : jeu vidéo, Just Chatting, événement. Jamais d'image ni de carrousel. Mais **un sujet intéressant n'est jamais jeté pour une raison de format** : on cherche alors le bon clip (étape 2). Mieux vaut un travail de recherche qu'une info ratée.
**Où chercher** : tweets des comptes veillés (`lobby.py queries`), clips Twitch et Reddit (`lobby.py sources`, voir `docs/sources.md`). Les comptes d'éditeurs, de médias et d'insiders de la veille ne donnent pas de clips à publier : ils servent au contexte (expliquer un clip) et à repérer les événements (sortie, annonce, grosse MAJ) dont on cherche ensuite les clips de streamers. Recherche X de secours (créneau seulement) : Apify `xquik/x-tweet-scraper`, `queryType` Top, ex. `(GTA6 OR "GTA 6" OR GTAVI OR "GTA VI") lang:fr filter:native_video min_faves:300 since:AAAA-MM-JJ_HH:MM:SS_UTC`, ou `(Twitch OR streamer OR "Just Chatting") lang:fr filter:native_video min_faves:1500`. Lien vidéo d'un tweet : `get-dataset-items` avec `fields=media` sur le seul tweet retenu (`offset`, `limit=1`).

### Étape 1 — Le sujet est-il pertinent ? (sinon on jette)
- **Actu** (sortie, annonce, record, grosse MAJ) : est-ce que ça intéresse beaucoup de monde dans notre public (14-30 ans, JV mainstream, créateurs FR) ? Il faudra un clip de stream qui en parle ou le montre (réaction d'un streamer, moment en live) : l'étape 2 le cherche.
- **Drama** : la personne concernée est-elle connue en France, et le post fait-il réagir (commentaires, citations, reprises par plusieurs comptes) ?
- **Just Chatting** : est-ce que ça fait réagir, mesurable aux commentaires, citations et partages ? Sujets qui font cliquer : argent, clash, embrouille, storytelling, débat, vie perso ou privée du créateur (**pas d'exclusion** : si le sujet fait des stats et que le créateur est connu, on l'envoie, Alix trie).
- **Gaming** : le drôle se juge mal, donc on **suit les signaux** : sur Twitch, en priorité `clippeurs_meme_moment` (≥ 2 = moment marquant, plusieurs spectateurs l'ont clippé) et `vs_norme_chaine` (≥ 3 = bien au-dessus des clips habituels de la chaîne), puis repris sur X ou Reddit ; ensuite vues du clip Twitch et vues par heure, likes, commentaires et partages par rapport aux abonnés du compte, votes Reddit. Un clip gaming sans traction nette ne passe pas.
- **Créateur connu en France**, en priorité la liste blanche (doc projet `claude/liste-blanche-streamers.md`) ; streamer étranger seulement s'il est connu en France (IShowSpeed, Kai Cenat, xQc, MrBeast…) ou si le moment se comprend sans parole.
- **Fraîcheur** : drama, actu ou événement = **12 h maximum** après le moment ; gameplay = **7 jours** (décision du 30 nov.). Champ `nature` : `drama`, `evenement` ou `gameplay` (`config.json` → `ttl_hours`).
- Jamais publié (vérifier `state/published.json` : clip, origine, sujet). Exclusions et accusations : ci-dessous.

### Étape 2 — Le format (on cherche, on ne jette pas)
- **Format bon** = vidéo de stream récupérable et propre (MP4 natif X `media[].videoVariants` ≤ 1920 px, clip Twitch, v.redd.it), 15 à 90 s utiles : en file pour la prochaine production.
- **Format mauvais ou vidéo absente** (montage d'un autre compte, capture d'écran, recadrage raté, extrait trop court, simple tweet texte sur un moment de live, vidéo non téléchargeable) : le sujet **entre quand même en file** avec `a_sourcer: true` et `pistes` (streamer, jeu, moment, mots-clés, lien du clip s'il est cité). La veille cherche déjà si c'est simple : lien Twitch cité, `media[].expandedUrl`, tweet cité, `sourceUser`, puis clips Twitch du streamer (`lobby.py sources`, `scripts/twitch_source.py`). Sinon la production cherche (docs/production.md).
- Abandon seulement après recherche ciblée sans résultat : `drop <id> "source introuvable : <ce qui a été tenté>"`.
- **Créditer le créateur d'origine**, pas le relais : remonter via `media[].expandedUrl` / `sourceUser` / tweet cité jusqu'au compte ou à la chaîne d'origine. Crédit (dans la légende uniquement) = `twitch.tv/<chaîne>` quand `lobby.py take` a retrouvé le clip sur Twitch (`twitch.found`), sinon `x.com/<compte d'origine>`. Streamer suivi absent de `config.json` → `twitch_channels` : l'y ajouter. Les relais (LaTwitchance, TopDeTwitch, Riyadinhoo, Kulturlesite, Dexerto, DramaAlert…) et Reddit servent à repérer, jamais de crédit.

### Étape 3 — Garde-fou
DA du Lobby (`docs/montage.md`), sous-titres relus, et **toujours un clip vidéo** : jamais de photo ni de carrousel.

**Exclusions (éliminatoires)** : politique, religion, faits divers, décès/tragédies, santé et deuil, mineurs, nudité, violence réelle/gore, giveaways/arnaques/promos/placements de produit/clip qui est une pub, propos haineux, médias de presse et chaînes TV, extraits de films/séries/sport pro/musique à droits évidents, piratage, compte qui interdit le téléchargement, rumeur non confirmée.
**Accusations graves contre un créateur** (décision d'Alix du 25 nov. ; règle détaillée encore à valider) : publiables seulement si **vérifiées** = reprises par au moins 2 comptes distincts de la veille (un relais compte comme un des 2, jamais seul) ou confirmées par la personne concernée, une source officielle ou un média ; titre qui attribue (« selon X », « accusé de… ») et ne tranche jamais. **Mineurs, violences sexuelles, procédure judiciaire en cours : jamais en automatique** (validation d'Alix).
**Sponsor dans l'overlay du streamer** (logo ou nom de marque, QR, ex. HOLY, AZZARO WANTED) : **toléré sur Instagram et TikTok** (verdict SPONSOR du garde-fou ; décision d'Alix du 26 nov.). Mention « Publicité » ou placement présenté par le streamer = exclusion partout.
**Score /10** (sur le fond) : intérêt du sujet pour notre public et nom connu 0-4 · réactions mesurées (commentaires, citations, partages, vues par heure, votes) 0-3 · accroche / se comprend en 2 s 0-2 · fraîcheur 0-1. **Le format ne compte pas dans le score.** Un clip qui décrit une action banale sans traction = 4 ou moins. Seuil d'entrée dans la file : 5 (`config.json`).

## 5. Titre, description, hashtags
**Avant d'écrire** : regarder le clip (6 images ffmpeg en UNE planche) et, pour un tweet, comprendre pourquoi il buzze (Apify, seulement sur le clip retenu : `searchTerms: ["conversation_id:<id du tweet> filter:replies"]`, `queryType` Top, `maxItems` 25 → moment cité, émotion).
**Titre** (français, lignes séparées par `|`, un seul mot ou groupe entre `*étoiles*` = surligneur jaune, 2 à 4 lignes, ~14 caractères par ligne) :
- **il raconte l'histoire / la chute du clip, pas l'action mécanique** : nom du streamer + ce qui lui arrive (victime + twist). « Gotaga appuie sur triangle pour mettre son clignotant » = plat, refusé ; « Gotaga se prend le *prank* du triangle sur GTA » = bon ;
- il nomme **l'élément le plus visuel ou surprenant** (« Domingo sème les flics en *jet-ski* ») ; le surligneur va sur le mot qui porte l'info, jamais sur un mot secondaire ;
- accrocheur voire putaclic, **jamais mensonger** ; **aucun mot inutile**, un titre court est possible ;
- formules : le détail absurde · la curiosité (« Il a trouvé LA technique pour… ») · le contraste · la réaction · la victime + le twist ; action forte/interdite + top streamer + sujet le plus hype = combo qui marche ;
- si le texte du tweet d'origine est déjà très bon, le reprendre ;
- drama / accusation : factuel, attribue (« selon X »), ne tranche jamais ;
- jamais le nombre de vues ; garder les mots de la commu (« leak », skin, stream).
**Description (légende)**, dans cet ordre :
1. **Texte court et pertinent**, sans répéter ce qu'on voit : 1re phrase très catchy (la seule visible avant « plus ») ; une phrase de contexte seulement si elle apporte une info absente du clip (rappeler le contexte d'un drama) ; **la dernière phrase est toujours une question courte** qui fait commenter (inspirée des réponses au tweet si possible). Ex. : « Domingo a trouvé LA méthode pour semer la police dans GTA 6. Tu aurais pensé au jet-ski ? »
2. Ligne de crédit : `Clip : twitch.tv/<chaîne>` (ou `x.com/<compte>`).
3. **Hashtags : 5 maximum**, les plus recherchés en lien avec le clip : sujet (#gta6 en premier sur tout clip GTA, + #gtavi) · créateur cité (#squeezie, #michou, #domingo…) · contexte (#gameplay, #twitchfr) · tag FR (#jeuxvideo). Jamais #reels, #explore, #fyp.
Tutoiement, 2 emojis maximum, pas de majuscules criardes, pas de « : ≈ », aucune info non vérifiée.
