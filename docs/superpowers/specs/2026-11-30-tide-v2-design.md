# TIDE v2 (`tide_v2`) — design

> **Statut** : **réalisée le 3 déc. 2026 (ablation faite) ; validée le 3 déc. 2026 (§4.3, verdict CONFIRMÉ) ; révisée le 2 déc. 2026 : critère latence ou énergie.** Idées retenues : H2, H3, H5 (§4.2).
> Écrite le 30 nov. 2026 sur `feat/algos-v2`, avec la baseline v1 et un run
> de diagnostic. Elle s'était arrêtée à la porte du plan (Task 0) : le
> critère d'alors (« +1 point de livraison ») était arithmétiquement hors
> d'atteinte (§1.2). L'utilisateur l'a remplacé le 1er déc. par un critère
> de latence **ou** d'énergie (§« Critères »). Cette révision reclasse les
> hypothèses selon ce critère (§2.0), retarde H3 vers la part ≤ 2 min,
> ajoute H5 et fixe l'ablation (§2.6). Plan :
> `docs/superpowers/plans/2026-11-30-tide-v2.md`.
>
> **Sources des chiffres**
> - Baseline v1 de réglage : `archives/2026-11-30_12-08-26_comparaison_small.csv`
>   (code `f3dafcc`, `dirty` False), analysée dans
>   `docs/resultats/2026-11-30-baseline-v1.md`. Moyenne ± IC95 sur les
>   graines 1 à 4.
> - Baseline v1 de validation : `archives/2026-11-30_17-59-16_comparaison_small.csv`
>   (code `89df970`), graines 42 1 2 3.
> - Diagnostic : `diag_tide.py`, graines 1 et 2, sortie
>   `diag_tide_s1s2.json` (script et sortie gardés hors du dépôt, dans le
>   scratchpad de la session qui a écrit ce document). L'instrumentation ne
>   fait que lire : ses deux rapports sont identiques, champ par champ, aux
>   lignes `tide` graines 1 et 2 de la baseline. Chiffres notés « g1 / g2 ».

## Objectif

Une v2 de `tide` qui livre **plus vite** (part livrée en ≤ 2 min) ou
**moins cher** (énergie algo), sans perdre de livraison et sans toucher à
`TideRouting` : `tide_g` et `tide_g2` en héritent, donc aucun défaut de
`TideRouting` ne change. La v2 est une sous-classe `TideV2Routing`
enregistrée sous le nom `tide_v2`, dont le constructeur porte les défauts
v2. Chaque idée est un paramètre de constructeur, et la v2 avec toutes les
idées désactivées rend exactement le rapport de la v1.

## Critères (fixés par l'utilisateur le 1er déc. 2026)

Mesurés sur le scénario de réglage, graines 1 2 3 4, appariés par graine
contre la v1.

- Une idée (ou un ensemble d'idées) est **retenue** si :
  - **(L)** le gain moyen de `delivered_within_120s_ratio` dépasse
    **+2 points** **et** il est positif sur **chaque** graine ;
  - **ou (E)** `avg_algo_energy_consumed_mah` baisse de plus de **10 %** en
    moyenne (rapport des moyennes < 0,90) **et** baisse sur **chaque**
    graine.
- **Garde-fous**, toujours : `delivery_ratio` moyen pas plus de
  **0,2 point** sous la v1 ; `overhead` ≤ ×1,20 et
  `avg_algo_energy_consumed_mah` ≤ ×1,20 de la v1 (rapports des moyennes).
- On rapporte aussi `delivered_within_600s_ratio`, `avg_latency_s`,
  `p95_latency_s` et `delivery_ratio`.
- L'ensemble retenu doit lui-même passer le critère contre la v1. Méthode
  d'ablation de `dasfv_v2` et `spray_wait_v2` : tout activé, tout désactivé
  (= v1), chaque idée seule, chaque idée retirée. Une idée qui ne passe pas
  est **retirée du code**.
- **La graine 42 ne sert jamais au réglage.**
- **Validation** : scénario de validation (adoption 0,5, graines 42 1 2 3),
  `tide_v2` seule, comparée à la baseline v1 déjà archivée
  (`archives/2026-11-30_17-59-16_comparaison_small.csv`). Le critère doit y
  tenir dans le même sens : gain de la métrique retenue, garde-fous
  respectés.

## Scénarios

- **Réglage** (graines 1 2 3 4) : `--size small --duration 3600
  --adoption 0.25 --reply-probability 0.5 --followup-probability 0.3
  --gps-fix-failure 0.1 --random-charge --schedule --churn --set
  'ble.carry_loss_bins=((0.5,0.0),(0.35,5.0),(0.15,10.0))'` : 4 000
  festivaliers dont 1 000 avec l'appli, mobilité `group`, warm-up 2 700 s,
  cooldown 1 800 s, radio de foule du CLI.
- **Validation** (graines 42 1 2 3) : le même avec `--adoption 0.5`
  (2 000 téléphones). `tide` v1 y met 1 h 25 par run.
- La perte de port est activée par `--set` : le code garde son défaut (un
  seul compartiment à 0 dB). Toute comparaison avec un run sans ce `--set`
  est fausse.

## 1. Diagnostic

### 1.1 Baseline v1

| Métrique | `tide` v1 (graines 1-4) |
|---|---|
| Livraison | 99,3 ± 0,0 % (g1 99,27, g2 99,27, g3 99,25, g4 99,30) |
| Livrés en ≤ 2 min | 53,2 ± 2,6 % (le meilleur des 5 algos) |
| Livrés en ≤ 10 min | 95,9 ± 1,2 % |
| Latence moyenne / p95 | 166 ± 16 s / 525 ± 53 s |
| Sauts | 6,58 ± 0,07 |
| Overhead | 99,2 ± 0,9 |
| Énergie algo | 38,80 ± 0,71 mAh par téléphone (la plus basse des 5) |
| Part des connexions dans l'énergie algo | 98,8 ± 0,1 % |
| Évictions | 0 |
| Livraison des réponses | 99,5 ± 0,4 % |

Par graine, les deux métriques du critère (et le reste de ce qui sera
rapporté) :

| Graine | Livraison | ≤ 2 min | ≤ 10 min | Latence | p95 | Overhead | Énergie algo | Connexions / algo |
|---|---|---|---|---|---|---|---|---|
| 1 | 99,27 | 55,32 | 96,82 | 155 | 487 | 99,94 | 38,93 | 98,7 % |
| 2 | 99,27 | 51,76 | 94,97 | 180 | 567 | 98,79 | 38,20 | 98,8 % |
| 3 | 99,25 | 52,22 | 95,90 | 166 | 517 | 99,36 | 38,79 | 98,8 % |
| 4 | 99,30 | 53,69 | 95,81 | 166 | 531 | 98,67 | 39,27 | 98,8 % |

Validation (adoption 0,5), v1, graines 42 / 1 / 2 / 3 : livraison 99,11 /
98,97 / 98,42 / 99,10 % ; ≤ 2 min 46,92 / 45,42 / 43,97 / 44,11 % ;
énergie algo 38,34 / 38,66 / 38,24 / 38,08 mAh ; overhead 150,6 / 153,3 /
154,8 / 152,5.

Pour le critère : la marge sur la part ≤ 2 min est large (47 % des
messages livrés après 2 min), et l'énergie algo est presque toute de
l'énergie de connexion (§1.6).

### 1.2 Plafond de livraison (porte du 30 nov., sans objet pour le nouveau critère)

Le gain de livraison possible par graine vaut `100 − livraison` : 0,73,
0,73, 0,75 et 0,70 point. C'est ce qui a arrêté la v2 le 30 nov. Avec le
nouveau critère, la livraison n'est plus qu'un garde-fou (−0,2 point au
plus). Une idée qui ne viserait que la livraison n'a donc plus rien à
gagner : elles sont écartées (§2.0, §3).

### 1.3 Où se perdent les 0,7 % restants

Messages spontanés non livrés : 14 sur 1 918 (g1) et 13 sur 1 789 (g2).
Le diagnostic les classe ainsi, à partir de relevés toutes les 10 s
simulées :

| Cause | g1 | g2 |
|---|---|---|
| Destinataire jamais actif pendant le TTL | 0 | 0 |
| Message jamais sorti de la source | 0 | 0 |
| Copies sorties, mais aucun porteur à portée du destinataire à un relevé | 13 | 12 |
| Un porteur à portée du destinataire, sans livraison | 1 | 1 |

- **Le routage n'est presque jamais en cause.** Toutes les sources
  diffusent leur message. Un seul message par graine a eu un porteur à
  portée de son destinataire sans être livré. Les autres pertes viennent
  de destinataires que les copies n'ont jamais approchés (départ ou
  téléphone isolé).
- **La perte de port pèse un peu** : 1,5 à 1,8 fois plus de pertes pour un
  destinataire en poche ou en sac, sur 2 à 7 messages par case.

Pour le garde-fou de livraison : les pertes ne viennent pas du nombre de
copies (20,9 porteurs par message livré en moyenne, §1.4). Une idée qui
retire des liens ou des copies a de la marge avant de coûter 0,2 point,
tant qu'elle n'isole pas un destinataire.

### 1.4 Latence

| | g1 | g2 |
|---|---|---|
| Latence p50 / p90 / p99 (s) | 101 / 370 / 821 | 112 / 424 / 1 009 |
| Première copie hors de la source, p50 / p90 (s) | 6,8 / 13,7 | 6,5 / 13,0 |
| D'un porteur à portée à la livraison, p50 / p90 (s) | 14 / 46 | 13 / 42 |
| Porteurs par message livré, moyenne / p50 / p90 | 20,9 / 14 / 47 | 20,7 / 14 / 45 |

- La source diffuse vite (7 s en médiane), et le dernier saut coûte
  surtout l'ouverture de lien (`connection_setup_s` = 12 s, relevés à
  10 s près). Le p90 du dernier saut (42 à 46 s) est le temps d'attente
  d'un créneau libre ou d'un lien prêt.
- Le reste, environ 80 s en médiane, est la **recherche** : le temps qu'une
  des ~14 copies passe à portée du destinataire. C'est là que se joue la
  part ≤ 2 min. Les leviers L sont donc : plus de chercheurs plus tôt (H3),
  moins de copies retardées (H4), des créneaux libres pour le dernier saut
  (H2, H5).

### 1.5 Décisions et créneaux de liaison

| | g1 | g2 |
|---|---|---|
| Voisins par téléphone (moyenne) | 73,9 | 74,6 |
| Part des téléphones qui agissent comme relais | 67 % | 67 % |
| Transferts : îlot / focus / spray | 71 % / 20 % / 9 % | 72 % / 20 % / 9 % |
| Décisions refusées parce que le contact est un membre | 29 % | 29 % |
| Décisions refusées par le budget de synchronisation | 5,7 % | 4,9 % |
| Liens ouverts (choix de `select_links`) | 287 136 | 281 433 |
| … vers un relais | 53 % | 53 % |
| … vers un destinataire | 2,5 % | 2,3 % |
| … par un porteur dont toutes les copies sont passives | 23,9 % | 22,1 % |
| … … dont vers un destinataire | 4,3 % | 4,5 % |

- 67 % des téléphones agissent comme relais : un relais garde son rôle tant
  qu'il porte des messages d'autres nœuds, et un membre qui ne voit aucun
  relais pendant 30 s relaie lui-même.
- En foule, TIDE livre surtout **par îlots** (71 % des transferts). Les
  jetons initiaux sont faibles (`16 √(10/74)` ≈ 6).
- **Les copies passives occupent des créneaux** : 22 à 24 % des
  ouvertures de lien viennent d'un porteur qui ne peut plus rien envoyer
  qu'à son destinataire ou en îlot, et moins de 5 % de ces liens vont au
  destinataire.

### 1.6 Énergie

98,8 % de l'énergie algo part dans les connexions (38,43 sur 38,93 mAh,
37,74 sur 38,20 mAh). On peut la séparer avec les comptes du §1.5, en
supposant que chaque choix de `select_links` ouvre une connexion (c'est le
cas : le moteur ouvre tout ce que `select_links` rend, dans la limite des
créneaux libres) :

- **Ouvertures** : `connection_setup_mah` = 12 s × 14,5 mA = 0,0483 mAh,
  facturé aux deux bouts. 2 × 287 136 × 0,0483 / 1 000 téléphones =
  **27,8 mAh** par téléphone (g1), 27,2 mAh (g2) : **72 %** de l'énergie
  de connexion.
- **Tenue des liens** : le reste, ~10,6 mAh (28 %), à 3 mA par lien tenu
  au-delà du premier. Sur les 5 400 s où le moteur tourne (3 600 s
  mesurées + 1 800 s de cooldown), cela fait en moyenne ~2,4 liens de plus
  que le premier, soit **~3,4 liens tenus** par téléphone (davantage
  pendant sa présence, puisque le churn le retire une partie du temps).
- Les octets émis ne pèsent presque rien (1,2 %).

Le levier énergie, c'est donc d'abord **le nombre d'ouvertures**, ensuite
le nombre de liens tenus. Pas l'air.

### 1.7 Historique (réglage du 2 oct.)

Ancien moteur (`random_waypoint`, 1 000 nœuds, 900 s, ~41 % de livraison).

- `l_max` 12 → 16 : +4,1 points, retenu.
- Réinjection rapide `(60, 180, 600)` seule : +2,9 points de livraison
  (positive sur les 4 graines, overhead ×1,10). Écartée à l'époque parce que
  `fast+l16` dépassait le garde-fou d'overhead (×1,23).
- B1 (pas de spray vers un contact dense) : −3 à −23 points, rejeté.
- B2 (une seule copie d'îlot par message et par tick) : +0,6 point, rejeté.
- Transitivité PRoPHET : coûteuse en CPU à grande échelle, laissée off.

### 1.8 Ce que disent les v2 déjà faites

- `spray_wait_v2` (`useful_links_only`) : un porteur dont toutes les copies
  attendent n'ouvre plus de lien que vers ses destinations. Énergie algo
  ×0,26, part ≤ 2 min 22 → 37 %, overhead ×0,92 : 92 % des liens de la v1
  ne transportaient rien et prenaient des créneaux, destinations comprises.
  H2 est la même règle pour TIDE, mais la part de liens visée est bien plus
  faible ici (22 à 24 %, §1.5).
- `dasfv_v2` : garder la copie chez un porteur qui entend la destination
  (moins de sauts, overhead ×0,69). TIDE le fait déjà presque : un porteur
  qui entend la destination garde sa copie quand il en donne une (îlot,
  spray), et le focus ne la lui prend que vers un contact d'utilité plus
  haute, ce qui est rare quand sa fraîcheur vaut 1.
- Ces gains reposent sur la découverte parfaite des voisins du simulateur
  (§5).

## 2. Hypothèses

### 2.0 Reclassement selon le nouveau critère

| Idée | Vise | Effet attendu (réglage, contre v1) | Dans l'ablation |
|---|---|---|---|
| H1 annonces de relais (`relay_announce_s`) | aucun | ne réduit pas les ouvertures (elle les reclasse), ajoute des annonces ; au mieux quelques secondes sur 9 % des transferts | **non** (tombée à la porte, et sans levier L ni E) |
| H2 copies passives : liens vers le seul destinataire (`passive_dst_links_only`) | **E** (L en second) | E ×0,82 à ×0,90 ; ≤ 2 min 0 à +2 points | oui |
| H3 réinjection plus tôt (`reinjection_schedule_s`) | **L** (nouvelle valeur) | ≤ 2 min +1 à +3 points ; overhead ×1,05 à ×1,15 ; E ×1,00 à ×1,05 | oui, à `(60, 120, 600)` |
| H4 pas de budget de synchronisation (`max_syncs_per_minute`) | **L** | ≤ 2 min +1 à +4 points ; overhead ×1,10 à ×1,30 ; E ×1,00 à ×1,05 | oui, à `None` (et `10`) |
| H5 plafond de liens composés (`dial_link_cap`), **nouvelle** | **E** | E ×0,70 à ×0,95 (non mesuré) ; ≤ 2 min −4 à +1 point | oui, à `3` |

Écartées parce qu'elles ne visent que la livraison, ou rien du critère :
H1 (ci-dessus), B1 et B2 du 2 oct., la transitivité PRoPHET et H3 à sa
valeur du 30 nov. `(90, 180, 600)`, qui visait surtout la part ≤ 10 min et
la livraison (un seul palier avant 2 min). Détails au §3.

Quatre idées dans l'ablation (au plus cinq permises), H4 à deux niveaux.

Les effets attendus sont des estimations tirées du §1 ; seule l'ablation
décide.

### H1 — Liens d'abord vers les relais entendus (`relay_announce_s`) — écartée

- **Paramètre** : `relay_announce_s: Optional[float]`, v1 = `None`, valeur
  prévue `60.0` ; annonces de 16 o par `control_broadcasts`.
- **Mécanisme** : chaque relais diffuse une annonce de rôle ;
  `select_links` classe destinataires, puis relais entendus, puis les plus
  proches.
- **Pourquoi elle est écartée** : tombée à la porte du diagnostic (67 % de
  relais, 53 % des liens vont déjà vers un relais). Pour le nouveau
  critère, elle ne vise rien : elle **reclasse** les liens sans en ouvrir
  moins (E inchangée, plus le coût des annonces : ~16 à 40 o/s sur le site,
  une table de moins de 10 Mo par processus), et ne touche que le spray
  (9 % des transferts), donc presque pas la recherche (L). Une version
  « filtre » (ne composer que les relais entendus) ouvrirait moins de liens,
  mais couperait des îlots vers les membres (71 % des transferts passent
  par des îlots, vers des relais ou non) pour un coût d'annonces en plus :
  H5 vise la même économie sans annonce.
- **Référence** : W. Heinzelman, A. Chandrakasan, H. Balakrishnan,
  *Energy-Efficient Communication Protocol for Wireless Microsensor
  Networks*, HICSS 2000 (LEACH).

### H2 — Copies passives : liens vers le seul destinataire (`passive_dst_links_only`)

- **Paramètre** : `passive_dst_links_only: bool`, v1 = `False`, v2 =
  `True`.
- **Mécanisme** : une copie est *passive* si elle a 0 jeton (copie d'îlot,
  ou fantôme de la source), sauf si c'est la copie de la source et que sa
  prochaine réinjection est due (âge ≥ prochain palier de
  `reinjection_schedule_s`). Une copie sans jetons encore attribués ou à
  1 jeton (focus) est active. Si **toutes** les copies du porteur sont
  passives, `select_links` ne garde que les candidats destinataires de ses
  messages. Les liens que d'autres ouvrent vers lui restent utilisables
  (îlots compris).
- **Vise** : **E** d'abord, L en second.
- **Effet attendu** :
  - E : les porteurs passifs font 23,9 % / 22,1 % des ouvertures, dont
    4,3 % / 4,5 % vers un destinataire. H2 supprime donc ~22,9 % / 21,1 %
    des ouvertures, soit ~6,4 / 5,7 mAh de mise en connexion (§1.6) : borne
    haute **−16 % / −15 %** d'énergie algo, plus un peu de tenue de liens.
    Le gain réel sera plus faible : les créneaux libérés chez les pairs
    seront repris par d'autres porteurs. Attendu **×0,82 à ×0,90** : au
    bord du seuil de −10 %, d'où la nécessité de H5 si H2 ne suffit pas.
  - L : les créneaux libérés (des deux côtés) servent le dernier saut des
    autres porteurs : 0 à +2 points sur la part ≤ 2 min. En sens inverse,
    un porteur passif ne fait plus d'îlot que sur les liens ouverts par
    d'autres (part non mesurée).
  - Livraison : effet faible attendu, **non mesuré**. Les copies passives
    servent surtout aux îlots (71 % des transferts) : avec H2, un porteur
    passif ne compose plus les voisins qui voient son destinataire, et son
    îlot ne passe plus que par les liens que d'autres lui ouvrent. Il garde
    son destinataire en premier. La redondance (20,9 porteurs par message
    livré) laisse de la marge sous le garde-fou de −0,2 point, sans la
    garantir.
- **Limite (mesurée, §4.2)** : les liens écartés ne sont pas tous
  inutiles. `TideRouting.decide` applique la règle d'îlot avant le compte
  de jetons : une copie à 0 jeton peut encore passer à un contact qui voit
  la destination. Mais savoir avant la connexion qu'un voisin la voit est la
  vue à 2 sauts (oracle hérité de la v1) ; filtrer dessus l'étendrait. La
  règle abandonne donc aussi des liens composés à l'aveugle qui auraient
  servi à l'îlot (il ne se fait plus que sur les liens que d'autres
  ouvrent), et gagne quand même (§4.2).
- **Coût facturé** : rien de nouveau sur l'air ; moins de
  `connection_setup_mah`. **RAM** : aucune.
- **Oracle** : aucun. Le porteur ne lit que son propre tampon et l'identité
  annoncée de ses voisins, que `select_links` lit déjà par défaut pour
  servir les destinataires en premier.
- **Référence** : T. Spyropoulos, K. Psounis, C. S. Raghavendra, *Spray and
  Wait*, ACM WDTN 2005 (phase *wait*) ; règle `useful_links_only` de
  `spray_wait_v2`.

### H3 — Réinjection plus tôt (`reinjection_schedule_s`)

- **Paramètre** : existant, v1 = `(180.0, 360.0, 1200.0)`, v2 =
  **`(60.0, 120.0, 600.0)`** (au lieu de `(90.0, 180.0, 600.0)` le 30 nov.).
- **Mécanisme** : la source d'un message sans ACK rajoute à sa copie
  fantôme L0/2, puis L0, puis L0/2 jetons (plafonnés à `l_max`) aux trois
  paliers, et repart en spray. Avec `(60, 120, 600)`, **deux** paliers
  tombent avant 2 min, contre aucun en v1.
- **Vise** : **L**.
- **Effet attendu** :
  - L : à 60 s, ~55 à 60 % des messages ne sont pas encore livrés (p50 de
    la latence 101 / 112 s). Pour eux, la source relance ~3 puis ~6
    chercheurs de plus, alors que la recherche (§1.4) dépend du nombre de
    copies en circulation (14 en médiane). **+1 à +3 points** sur la part
    ≤ 2 min, et une queue plus courte (p95, part ≤ 10 min). Dans l'ancien
    moteur, `(60, 180, 600)` donnait +2,9 points de livraison sur chaque
    graine.
  - Overhead : ×1,05 à ×1,15 (×1,10 dans l'ancien moteur ; chaque copie de
    spray en plus engendre aussi des îlots).
  - E : ×1,00 à ×1,05 (plus de porteurs, donc plus d'ouvertures ; H2 en
    rattrape une partie, puisque les copies nées de la réinjection
    finissent passives).
- **Coût facturé** : les copies en plus, comme en v1 (air, énergie tx/rx,
  connexions). **RAM** : aucune (tampons bornés à 100 messages).
- **Oracle** : aucun (l'ACK passe par le moteur, comme en v1).
- **Référence** : réinjection de la spec TIDE
  (`docs/algorithmes/specs/TIDE.md` §2.5).

### H4 — Pas de budget de synchronisation (`max_syncs_per_minute`)

- **Paramètre** : existant, v1 = `5`, v2 = `None` ; `10` en variante
  intermédiaire (le verdict prend `10` si `None` seule casse un garde-fou
  et `10` seule non).
- **Mécanisme** : un porteur sert autant de pairs par minute que ses liens
  et son budget d'antenne le permettent, îlots compris (`_sync_allowed` est
  testé avant la branche îlot).
- **Vise** : **L**.
- **Effet attendu** :
  - L : 4,9 à 5,7 % des décisions sont refusées par ce budget (3,1 à
    3,8 millions par run, îlots compris). Les lever accélère les îlots et la
    recherche : **+1 à +4 points** sur la part ≤ 2 min, l'idée la plus
    directe pour L.
  - Overhead : ×1,10 à ×1,30 (plus de copies, déjà 99 par livraison) ; c'est
    le garde-fou à risque, d'où la variante `10`.
  - E : ×1,00 à ×1,05 (les liens transportent plus, donc restent ouverts
    plus longtemps, mais n'en ouvrent pas plus).
- **Coût facturé** : les copies en plus, comme en v1. **RAM** : moins de
  fenêtres `_syncs` avec `None` ; tampons bornés à 100.
- **Oracle** : aucun.
- **Référence** : propre au projet (budget K de la spec TIDE).

### H5 — Plafond de liens composés (`dial_link_cap`), nouvelle

- **Paramètre** : `dial_link_cap: Optional[int]`, v1 = `None` (seul le
  plafond du moteur, `max_concurrent_links` = 6, s'applique), v2 = `3`.
- **Mécanisme** : dans `select_links`, un porteur ne compose de nouveaux
  liens vers des **non-destinataires** que tant qu'il tient moins de
  `dial_link_cap` liens. Le nombre de liens tenus se déduit de ce que le
  moteur lui passe : `max_concurrent_links` (reçu par `on_ble_config`)
  moins les créneaux libres (`max_links`). Les destinataires de ses
  messages restent composés en premier, sans plafond autre que celui du
  moteur. Les liens que d'autres ouvrent vers lui restent acceptés jusqu'à
  6 : H5 ne **réserve** donc pas de créneau (les liens entrants de
  non-destinataires peuvent remplir les créneaux 4 à 6) ; elle coupe la
  part des liens que le porteur ouvre lui-même au-delà de 3.
- **Vise** : **E**.
- **Effet attendu** :
  - E : un téléphone tient ~3,4 liens en moyenne (§1.6), plus pendant sa
    présence. Cette moyenne est déjà bornée par le délai d'inactivité
    (30 s) et par `reconnect_backoff_s` (300 s) : la part des ouvertures
    faites alors que le porteur tient déjà 3 liens ou plus n'est **pas
    mesurée**, et une partie des liens tenus sont entrants. Fourchette
    large, **×0,70 à ×0,95**, non mesurée : si le plafond mord rarement,
    H5 reste sous le seuil de −10 %.
  - L : **−4 à +1 point** sur la part ≤ 2 min. Moins de liens, c'est moins
    d'occasions d'îlot (71 % des transferts) ; en sens inverse, un porteur
    à 3 liens a encore des créneaux pour ses destinataires, ce qui peut
    raccourcir le dernier saut (p90 42 à 46 s, §1.4), tant que des liens
    entrants ne les ont pas pris.
  - Livraison : faible risque (20,9 porteurs par message livré), mais c'est
    l'idée la plus exposée au garde-fou de −0,2 point.
  - Le critère n'a pas de garde-fou de latence : si l'ensemble retenu
    ne passe que sur (E) et que sa part ≤ 2 min moyenne baisse de plus de 2 points contre la v1, ou que sa latence p95 augmente de plus de 20 %, le script de verdict affiche `ALERTE LATENCE` et
    on s'arrête avant le passage en défauts (Task 6) : l'orchestrateur rapporte à l'utilisateur, qui décide (règle de l'orchestrateur, la même pour les trois algos).
- **Coût facturé** : rien de nouveau ; moins d'ouvertures et de liens
  tenus. **RAM** : un entier.
- **Oracle** : aucun. Le porteur lit son propre nombre de liens (connu de
  sa pile BLE) et le plafond de liens de sa pile ; les destinataires sont
  reconnus dans les annonces, comme dans `select_links` par défaut.
- **Référence** : propre au projet ; même famille que le plafond de liens
  simultanés des piles BLE (`docs/radio/mesures.md`) et que la règle de
  `spray_wait_v2` (ne pas ouvrir de liens inutiles).

### 2.6 Ablation

Les quatre idées, chacune à sa valeur v2 (`defaults`) ou v1 :

| Idée | Paramètre | v1 | v2 |
|---|---|---|---|
| H2 | `passive_dst_links_only` | `False` | `True` |
| H3 | `reinjection_schedule_s` | `(180.0, 360.0, 1200.0)` | `(60.0, 120.0, 600.0)` |
| H4 | `max_syncs_per_minute` | `5` | `None` (variante `10`) |
| H5 | `dial_link_cap` | `None` | `3` |

12 variantes × 4 graines = 48 runs : tout activé, v1, chaque idée seule
(4), chaque idée retirée (4), H4 à `10` seule, tout activé avec H4 à `10`.

Règle (script de verdict du plan, Task 5) :

1. Contrôle : la ligne v1 redonne la baseline de réglage, graine par
   graine. Sinon, rien n'est décidé.
2. Niveau de H4 : `None`, sauf si `None` seule casse un garde-fou et que
   `10` seule n'en casse aucun.
3. On part de l'ensemble complet. Chaque idée y est jugée **par retrait** :
   l'ensemble contre l'ensemble sans elle doit passer (L) ou (E). Une idée
   qui échoue est retirée (la plus faible d'abord, en fraction du seuil
   atteint), et on recommence.
4. L'ensemble restant doit passer (L) ou (E) contre la v1 **et** les
   garde-fous. Garde-fou cassé : on retire l'idée dont le retrait le
   corrige le plus. Si deux garde-fous cassent à la fois, seul le premier
   dans l'ordre livraison, overhead, énergie guide ce retrait ; les autres
   sont revérifiés au tour suivant. Critère manqué : on retire la plus
   faible.
5. Si une ligne nécessaire manque (sous-ensemble absent du sweep), le
   script donne les variantes d'une confirmation (4 graines), et on rejuge
   avec les deux CSV.
6. Si l'ensemble retenu ne passe que sur (E) et que sa part ≤ 2 min moyenne baisse de plus de 2 points contre la v1, ou que sa latence p95 augmente de plus de 20 %, le script affiche `ALERTE LATENCE`
   (en ablation comme en validation). Ce n'est pas une règle de rejet :
   on s'arrête avant le passage en défauts (Task 6) : l'orchestrateur rapporte à l'utilisateur, qui décide.

Les lignes « seule » sont rapportées pour le diagnostic, sans décider.

## 3. Ce qui n'est pas proposé

- **B1, B2 du 2 oct.** : rejetés par ablation (§1.7) ; ils visaient la
  livraison ou des copies d'îlot en trop, sans levier mesuré sur la part
  ≤ 2 min ni sur les ouvertures de lien.
- **Transitivité PRoPHET** : coût en O(N²), tables plus grosses (RAM), et
  elle ne vise que le choix du focus (20 % des transferts).
- **Retoucher `l_max`, `ρ_ref`, `ρ_cible`** : plus de jetons dès la création
  vise aussi la recherche, mais pour **tous** les messages, y compris les
  53 % livrés en moins de 2 min ; H3 ne relance que les messages encore
  sans ACK, pour moins d'overhead.
- **Réserver un créneau aux destinataires** sans plafonner le reste : le
  dernier saut est déjà proche de son minimum en médiane (13 à 14 s pour
  12 s d'ouverture), et une vraie réserve demanderait de refuser des
  liens entrants, ce que `select_links` ne peut pas faire (moteur, hors
  périmètre).
- **Délai d'inactivité ou mise en connexion plus courts** : réglages du
  moteur (`BleConfig`), hors périmètre.
- **Corriger les oracles hérités de la v1** (vue à 2 sauts des îlots,
  lecture gratuite de la batterie du contact, revue du 12 nov. §4.7) : ce
  serait une autre v1. La v2 n'en ajoute aucun et ne s'appuie pas davantage
  dessus.

## 4. Résultat

### 4.1 Porte du 30 nov. (critère de livraison)

Aucune idée ne pouvait passer « +1 point de livraison » (§1.2) : le plan
s'était arrêté à sa Task 0, sans code.

### 4.2 Ablation (critère latence ou énergie)

Sweep d'ablation `archives/2026-12-02_18-24-59_sweep_tide_v2.csv` (12
variantes x graines 1 2 3 4, 48 runs, code `5d14c7c`, `dirty` False, pic 2,9
Go, aucun OOM), puis confirmation `archives/2026-12-02_22-24-02_sweep_tide_v2.csv`
(3 variantes manquantes x 4 graines, 12 runs, pic 2,6 Go). La ligne v1 du
sweep redonne la baseline de réglage graine par graine. Sortie complète de
`scripts/verdict_tide_v2.py ablation <les deux CSV> --baseline
archives/2026-11-30_12-08-26_comparaison_small.csv` (la colonne « ovh/v1 »
et « E algo/v1 » sont des rapports de moyennes contre la ligne v1,
`passive_dst_links_only=False;...;dial_link_cap=None`) :

```
Controle de determinisme (ligne v1 du sweep contre la baseline tide) :
  identique sur les graines [1, 2, 3, 4]

variante | livraison | <=2 min | <=10 min | latence s | p95 s | ovh/v1 | E algo/v1 | connexions/E | min/run
reinjection_schedule_s=(180.0, 360.0, 1200.0);max_syncs_per_minute=5;dial_link_cap=None | 99.32 +- 0.24 | 50.7 | 95.4 | 176 | 548 | 0.93 | 0.942 | 98.8 % | 31
defaults | 99.42 +- 0.26 | 55.8 | 97.1 | 148 | 448 | 0.81 | 0.484 | 98.1 % | 31
passive_dst_links_only=False;reinjection_schedule_s=(180.0, 360.0, 1200.0);max_syncs_per_minute=5;dial_link_cap=None | 99.27 +- 0.03 | 53.2 | 95.9 | 166 | 525 | 1.00 | 1.000 | 98.8 % | 30
passive_dst_links_only=False;reinjection_schedule_s=(180.0, 360.0, 1200.0);max_syncs_per_minute=5 | 99.13 +- 0.27 | 53.2 | 96.0 | 165 | 515 | 0.73 | 0.528 | 98.5 % | 29
passive_dst_links_only=False;reinjection_schedule_s=(180.0, 360.0, 1200.0);dial_link_cap=None | 99.33 +- 0.26 | 54.6 | 96.1 | 162 | 518 | 1.03 | 1.000 | 98.8 % | 29
passive_dst_links_only=False;max_syncs_per_minute=5;dial_link_cap=None | 99.27 +- 0.18 | 54.2 | 96.4 | 155 | 473 | 1.10 | 1.003 | 98.7 % | 31
passive_dst_links_only=False;reinjection_schedule_s=(180.0, 360.0, 1200.0);max_syncs_per_minute=10;dial_link_cap=None | 99.27 +- 0.14 | 55.0 | 95.7 | 162 | 530 | 1.03 | 1.001 | 98.8 % | 29
passive_dst_links_only=False | 99.46 +- 0.23 | 55.9 | 97.0 | 148 | 439 | 0.86 | 0.540 | 98.3 % | 29
reinjection_schedule_s=(180.0, 360.0, 1200.0) | 99.25 +- 0.20 | 52.9 | 95.7 | 169 | 525 | 0.71 | 0.465 | 98.3 % | 29
max_syncs_per_minute=5 | 99.41 +- 0.40 | 54.7 | 97.0 | 150 | 445 | 0.78 | 0.485 | 98.2 % | 29
dial_link_cap=None | 99.48 +- 0.19 | 55.5 | 96.8 | 149 | 461 | 1.08 | 0.963 | 98.7 % | 29
max_syncs_per_minute=10 | 99.49 +- 0.32 | 56.9 | 97.3 | 142 | 434 | 0.81 | 0.486 | 98.2 % | 29
reinjection_schedule_s=(180.0, 360.0, 1200.0);max_syncs_per_minute=5 | 99.37 +- 0.15 | 52.4 | 96.1 | 167 | 505 | 0.68 | 0.463 | 98.4 % | 30
passive_dst_links_only=False;max_syncs_per_minute=5 | 99.40 +- 0.28 | 54.7 | 97.1 | 150 | 433 | 0.83 | 0.541 | 98.3 % | 31
max_syncs_per_minute=5;dial_link_cap=None | 99.38 +- 0.30 | 52.6 | 96.4 | 158 | 482 | 1.05 | 0.963 | 98.7 % | 32

Chaque idee seule contre v1 (diagnostic, pas de decision) :
H2 seule                     <=2min  -2.54 pts [-2.50 -2.52 -2.60 -2.56]  E x0.942 (baisse 4/4)  -> aucun critere  | garde-fous : livraison +0.05 pt, ovh x0.93, E x0.94 ok
H3 seule                     <=2min  +0.97 pts [-0.57 +1.84 +2.02 +0.58]  E x1.003 (baisse 0/4)  -> aucun critere  | garde-fous : livraison +0.00 pt, ovh x1.10, E x1.00 ok
H4 seule                     <=2min  +1.31 pts [+1.20 +0.84 +2.20 +0.99]  E x1.000 (baisse 2/4)  -> aucun critere  | garde-fous : livraison +0.06 pt, ovh x1.03, E x1.00 ok
H5 seule                     <=2min  -0.00 pts [-0.57 -1.57 +2.08 +0.06]  E x0.528 (baisse 4/4)  -> E  | garde-fous : livraison -0.14 pt, ovh x0.73, E x0.53 ok
H4@10 seule                  <=2min  +1.70 pts [+0.36 +2.40 +3.12 +0.93]  E x1.001 (baisse 2/4)  -> aucun critere  | garde-fous : livraison -0.00 pt, ovh x1.03, E x1.00 ok

Niveau de H4 : max_syncs_per_minute=None

Ensemble H2+H3+H4+H5 : chaque idee par retrait
  H2 dans H2+H3+H4+H5          <=2min  -0.07 pts [+2.09 -0.78 -0.06 -1.51]  E x0.895 (baisse 4/4)  -> E
  H3 dans H2+H3+H4+H5          <=2min  +2.93 pts [+5.21 +3.75 +2.83 -0.06]  E x1.040 (baisse 0/4)  -> aucun critere
  H4 dans H2+H3+H4+H5          <=2min  +1.11 pts [+2.82 +1.45 +0.87 -0.70]  E x0.997 (baisse 3/4)  -> aucun critere
  H5 dans H2+H3+H4+H5          <=2min  +0.30 pts [+2.82 +0.56 +0.29 -2.44]  E x0.503 (baisse 4/4)  -> E
  -> H4 rejetee (critere par retrait), on recommence sans elle

Ensemble H2+H3+H5 : chaque idee par retrait
  H2 dans H2+H3+H5             <=2min  +0.02 pts [+0.63 -1.23 -0.35 +1.05]  E x0.898 (baisse 4/4)  -> E
  H3 dans H2+H3+H5             <=2min  +2.32 pts [+1.62 +2.35 +2.83 +2.50]  E x1.048 (baisse 0/4)  -> L
  H5 dans H2+H3+H5             <=2min  +2.14 pts [+2.50 +1.06 +2.83 +2.15]  E x0.504 (baisse 4/4)  -> LE
  H2+H3+H5 contre v1           <=2min  +1.47 pts [+1.36 +0.00 +2.60 +1.92]  E x0.485 (baisse 4/4)  -> E  | garde-fous : livraison +0.14 pt, ovh x0.78, E x0.49 ok

IDEES RETENUES : H2+H3+H5 (critere E)
Rejetees : ['H4']
Variante de l'ensemble retenu : "max_syncs_per_minute=5"
```

**Décision (règle fixe du plan) : H2, H3 et H5 retenues, H4 rejetée ;
critère E ; pas d'`ALERTE LATENCE`.**

- H4 (`max_syncs_per_minute=None`) : par retrait dans H2+H3+H4+H5, +1,11
  point sur la part ≤ 2 min, énergie x0,997 : ni L ni E, rejetée. Seule,
  elle donne +1,31 point (et +1,70 à `10`) sans passer +2 points ni la
  condition « chaque graine ». Elle est retirée de `tide_v2` : le paramètre
  de `TideRouting` garde sa valeur v1 (5) et `tide_v2` ne le change plus.
- H2 : retenue par retrait (énergie x0,898, baisse 4/4). Seule, x0,942 et
  −2,54 points sur la part ≤ 2 min : elle n'a pas de bénéfice L, elle
  achète de l'énergie.
- H5 : retenue par retrait (énergie x0,504, baisse 4/4) ; seule, x0,528
  (baisse 4/4), livraison −0,14 point (garde-fou ≥ −0,2 respecté). C'est
  la source principale du gain d'énergie.
- H3 : retenue par retrait sur L (+2,32 points, positif sur chaque graine)
  au prix de l'énergie (x1,048). Seule, +0,97 point : elle ne passe qu'avec
  les deux autres.

Ensemble H2+H3+H5 contre la v1, moyennes sur les graines 1 à 4
(variante `max_syncs_per_minute=5` du sweep, ligne v1 : troisième ligne) :

| Métrique | v1 | H2+H3+H5 | Écart |
|---|---|---|---|
| `delivery_ratio` | 99,27 % | 99,41 % | +0,14 point |
| ≤ 2 min | 53,25 % | 54,72 % | +1,47 point (graines +1,36 / 0,00 / +2,60 / +1,92) |
| ≤ 10 min | 95,87 % | 97,00 % | +1,12 point |
| latence moyenne | 166,4 s | 149,6 s | −16,8 s |
| latence p95 | 525,4 s | 444,5 s | x0,85 |
| `overhead` | 99,19 | 77,75 | x0,78 |
| `avg_algo_energy_consumed_mah` | 38,80 | 18,83 | x0,485 (baisse sur 4 graines sur 4) |

Critère E passé (rapport < 0,90, baisse sur chaque graine) ; garde-fous
respectés ; la part ≤ 2 min monte au lieu de baisser, donc pas d'alerte de
latence. Variante de l'ensemble retenu : `max_syncs_per_minute=5` (= les
défauts de `tide_v2` après retrait de H4). Tous ces chiffres sont lus dans
les deux CSV ci-dessus par le script.

### 4.3 Validation

Statut : **validée**, verdict **CONFIRMÉ** (critère complet, graine par
graine ; `scripts/verdict_tide_v2.py validation ... --retained E`). Adoption
0,5, graines 42 1 2 3, contre la baseline v1 `tide` de
`archives/2026-11-30_17-59-16_comparaison_small.csv`. Run :
`archives/2026-12-03_09-04-24_comparaison_small.csv` (+ `.json`,
`_resume.csv` ; commit 37bc327, `dirty: False`). Moyennes sur les quatre
graines, ± demi-largeur de l'IC 95 % de Student :

| Métrique | v1 `tide` | v2 `tide_v2` | écart |
|---|---|---|---|
| livraison | 98,90 ± 0,52 % | 99,20 ± 0,32 % | +0,30 ± 0,21 point |
| ≤ 2 min | 45,11 ± 2,19 % | 48,92 ± 2,31 % | +3,82 ± 0,91 point |
| ≤ 10 min | 93,07 ± 1,29 % | 95,57 ± 1,33 % | +2,50 ± 0,47 point |
| latence moyenne | 206,98 ± 13,66 s | 175,30 ± 15,84 s | −31,68 ± 4,03 s |
| latence p95 | 642,89 s | 523,72 s | ×0,81 |
| overhead | 152,81 ± 2,76 | 97,32 ± 5,07 | ×0,64 |
| énergie algo (mAh/tel.) | 38,33 ± 0,38 | 17,60 ± 0,46 | ×0,459, baisse 4/4 |

Critère E tenu : énergie algo entre ×0,452 et ×0,466 selon la graine
(< 0,90 sur chacune). Garde-fous respectés : livraison en hausse, pas
d'alerte de latence. L'ensemble passe L+E en validation (au réglage, il ne
passait que E).

## 5. Limites (à reporter dans les faiblesses de la fiche)

- **Découverte parfaite** (limite n° 2 de `docs/revue/2026-11-12-realisme.md`) :
  H2 et H5 reconnaissent un destinataire parmi les voisins sans délai ni
  coût, et H5 les compose dès qu'ils apparaissent. Comme pour `spray_wait_v2` et `dasfv_v2`, les gains mesurés sont
  des bornes hautes.
- **Énergie de connexion estimée** (`docs/energie/consommation.md`) : H2 et
  H5 n'agissent que sur elle (mise en connexion à 14,5 mA pendant 12 s,
  3 mA par lien en plus du premier). Leur gain hérite de ces estimations.
- **Pas de garde-fou de latence** dans le critère : une idée retenue sur E
  peut ralentir les livraisons. Ensemble retenu sur E seulement avec plus
  de −2 points sur la part ≤ 2 min ou plus de +20 % sur la latence p95 : le
  verdict affiche `ALERTE LATENCE`, on s'arrête avant le passage en défauts
  et l'utilisateur décide.

## 6. Hors périmètre

`network.py`, `SimulationConfig` et ses défauts, `TideRouting` et
`TideGRouting` (aucune ligne, aucun défaut), les autres algorithmes.

## 7. Run de diagnostic (fait, pas de nouveau run demandé)

`diag_tide.py` rejoue `tide` v1 inchangé sur le scénario de réglage.
Toutes les 10 s simulées, il relève les porteurs de chaque message ouvert,
la présence du destinataire dans le voisinage d'un porteur, l'activité du
destinataire, la part de relais et le nombre de voisins. Il compte aussi les
décisions et les choix de `select_links`. Lancé sur la VM, graines 1 et 2 ;
rapports identiques à la baseline ; résultats aux §1.3 à §1.6.

Pas de second run de diagnostic : la répartition ouverture / tenue de
l'énergie et le nombre moyen de liens tenus se déduisent du premier (§1.6),
et l'ablation mesure directement ce qu'un diagnostic aurait estimé (part
des îlots faits par les porteurs passifs, ouvertures au-delà de 3 liens).
