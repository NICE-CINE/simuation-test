# HORIZON v2 — design

> **Statut** : spec de la phase 2 de la mission « v2 de 5 algorithmes »
> (30 nov. 2026), branche `feat/algos-v2`. Le plan d'implémentation est
> `docs/superpowers/plans/2026-11-30-horizon-v2.md`.
>
> **Résultat (phase 2b, même jour) : le critère est hors d'atteinte, aucun
> code n'est écrit.** `horizon` v1 livre déjà 99,2 % sur les graines de
> réglage : un gain de plus d'un point est arithmétiquement impossible
> (§2.2). Le diagnostic (§2.3) et les hypothèses (§3) restent comme
> référence, avec ce qu'elles pourraient apporter sur d'autres métriques
> (part livrée en ≤ 2 min, énergie algo, temps de calcul) si l'utilisateur
> change de critère.

## Objectif

Une v2 de `horizon`, `horizon_v2`, qui livre plus que la v1 sur le scénario
de réglage, sans dépasser ses garde-fous d'overhead et d'énergie, et sans
être plus lente à simuler : `horizon` est le plus lent des cinq algorithmes
de la mission (1 h 34 par run de réglage, 5 h 11 en validation, §2.2).

`horizon_v2` serait une sous-classe de `HorizonRouting`
(`src/festival_ble_sim/routing/horizon_v2.py`), enregistrée sous son propre
nom dans `routing/registry.py`. `horizon.py` et `fresh_spray.py` ne
changeraient pas. Chaque idée serait un paramètre du constructeur ;
désactivées, elles redonneraient la v1 au message près (test
d'équivalence).

## 1. Critères de décision

Identiques pour les cinq algorithmes de la mission :

- Métrique principale : `delivery_ratio`. Garde-fous : `overhead` et
  `avg_algo_energy_consumed_mah` au plus +20 % par rapport à la v1 sur le
  même scénario.
- Une règle est retenue si son gain moyen dépasse **1 point** de livraison
  **et** que le gain est positif sur **chaque** graine de réglage.
- Graines de réglage 1 à 4. **La graine 42 n'est jamais utilisée pour
  régler**, seulement pour la validation finale.
- On rapporte aussi la latence face aux objectifs NICE :
  `delivered_within_120s_ratio` (≤ 2 min, parfait) et
  `delivered_within_600s_ratio` (≤ 10 min, acceptable).
- Propre à `horizon` : la v2 ne doit pas être plus lente que la v1. Une
  idée qui passe les critères mais allonge le temps moyen d'un run
  (`wall_s` du CSV, même lancement) de plus de 10 % est signalée à
  l'orchestrateur au lieu d'être retenue d'office.

## 2. Diagnostic

### 2.1 Scénarios

- **Réglage** (graines 1 2 3 4) : `--size small --duration 3600
  --adoption 0.25 --reply-probability 0.5 --followup-probability 0.3
  --gps-fix-failure 0.1 --random-charge --schedule --churn --set
  'ble.carry_loss_bins=((0.5,0.0),(0.35,5.0),(0.15,10.0))'`. 4 000
  festivaliers sur 130 × 93 m, dont 1 000 avec l'appli, mobilité `group`,
  warm-up 2 700 s, cooldown 1 800 s, radio de foule des commandes (portée
  de 50 m en plein air, ~30 m à 3 m² par personne, ~15 m en zone dense).
- **Validation** (graines 42 1 2 3) : le même avec `--adoption 0.5`
  (2 000 téléphones).
- La perte de port (PR #52) est activée par `--set` dans les deux
  scénarios ; **le défaut du code ne change pas** (un seul compartiment à
  0 dB). La moitié des téléphones perdent 5 ou 10 dB, et leur portée
  baisse d'autant.

### 2.2 Baseline v1 et plafond

Source : `archives/2026-11-30_12-08-26_comparaison_small.csv` (code
`f3dafcc`, `dirty` = False), analysée dans
`docs/resultats/2026-11-30-baseline-v1.md` (moyenne ± demi-largeur de
l'IC à 95 %, graines 1 à 4).

| `horizon` v1 | g1 | g2 | g3 | g4 | Moyenne |
|---|---|---|---|---|---|
| Livraison (%) | 99,17 | 99,16 | 99,08 | 99,36 | 99,2 ± 0,2 |
| Plafond `100 − livraison` (points) | 0,83 | 0,84 | 0,92 | 0,64 | 0,81 |

Autres colonnes (moyennes) : ≤ 2 min 30,5 ± 1,8 %, ≤ 10 min
97,4 ± 0,4 %, latence moyenne 198 ± 10 s, p95 442 ± 36 s, 4,10 sauts,
overhead 184,7 ± 8,7, énergie algo 43,01 ± 0,94 mAh par téléphone (dont
90,8 % pour les connexions), 211 ± 255 évictions, réponses livrées à
98,8 %.

**Le plafond est sous 1 point sur chaque graine** (0,64 à 0,92) : aucune
idée ne peut passer le critère. Il est même plus bas en pratique : sur la
graine 1, 11 des 16 messages non livrés ont un destinataire parti du site
(§2.3, point f), donc au plus 5 messages (0,26 point) sont récupérables.

Validation (adoption 0,5) : baseline v1 finie,
`archives/2026-11-30_17-59-16_comparaison_small.csv`, `horizon`
98,48 ± 0,55 % sur les graines 42 1 2 3 ; 5 h 11 par run sur la graine 1
(en partie avec le CPU de la VM surchargé), pic RSS < 1 Go. Si le plan est
repris, ces lignes remplacent les runs v1 de la validation.

### 2.3 Ce que le diagnostic apprend

Source : run instrumenté de la graine 1 (script
`/private/tmp/claude-501/-Users-nils-Desktop-IMT-simu/d688bae3-7d71-4a8b-8460-ef8911afc765/scratchpad/diag_horizon.py`,
sortie `…/scratchpad/diag_out/diag_horizon_s1.json`, lancé sur la VM par
l'orchestrateur, hors dépôt et non archivé). Les sondes sont en lecture
seule : son rapport est identique, colonne par colonne, à la ligne
`horizon` graine 1 de la baseline (vérifié : livraison 0,99166, latence
189,7 s, overhead 191,67, 169 évictions, 22 941 143 pertes, énergie algo
42,892 mAh). Run de 5 645 s (1 h 34), sondes comprises.

**(a) Les annonces prennent un tiers du budget radio.** La réception des
vecteurs occupe **30,6 %** du temps d'antenne de tous les téléphones,
tous ticks confondus. 723 865 annonces émises (1,19 Go) ont donné
38,2 Go de réception. Sur 52,9 millions de réceptions attendues (voisins
actifs des annonces émises), 23,2 millions (44 %) arrivent, 22,9 millions
sont perdues sur le canal (`packet_loss_count`, presque entièrement des
annonces), et ~6,8 millions (13 %) sont sautées faute de budget chez le
récepteur. Les octets d'annonce émis (`control_bytes` = 764 Mo dans la
fenêtre mesurée) font la moitié des octets de données (1 573 Mo).

**(b) Les vecteurs sont presque tous tronqués, et le champ manque la
majorité des routes.** 99,0 % des annonces construites (797 553 sur
805 537) dépassent le plafond de 183 entrées ; 43 % des vecteurs avant
troncature dépassent 400 entrées, et leur profondeur est de 3 sauts (72 %)
ou 4 (28 %). Après troncature (plus proches d'abord, puis identifiant), le
champ ne sait rien de la destination pour **64 %** des porteurs situés à
2 à 5 sauts réels d'elle (28 749 cas sur 45 045, sonde BFS toutes les
300 s), contre 0,1 % à 1 saut. Voisins entendus par annonceur : 25 à 99
pour l'essentiel (0-24 : 16 % ; 25-49 : 27 % ; 50-74 : 29 % ; 75-99 :
27 % ; 100 et plus : 0,4 %).

**(c) La latence ≤ 2 min reste faible.** 31,8 % des messages créés
livrés en ≤ 2 min sur la graine 1 (30,5 ± 1,8 % en moyenne), contre
53,2 % pour `tide` et 49,2 % pour `gossip_a` (baseline). À 10 min, 97,5 %
sont livrés. C'est la seule métrique NICE où `horizon` a de la marge.

**(d) Le tirage attend.** Pour les copies qui ont un prochain saut,
`decide` renvoie `IGNORE` en attendant ce saut 73,4 millions de fois,
contre 201 078 tirages décidés (139 075 réussis). Dans 3,9 % de ces
attentes seulement (2,85 millions), le contact connecté était lui aussi
plus près du destinataire.

**(e) La réserve de sauts bloque beaucoup de réplications.** 161,8
millions d'`IGNORE` viennent de la réserve (`hops ≥ ttl_hops − 5`) ; dans
39 % d'entre eux (63,7 millions), `fresh_spray` aurait transmis. Ce
blocage ne coûte pas de livraison (point f) ; il limite l'overhead.

**(f) Aucune perte par éviction.** 169 évictions sur le run
(`buffer_eviction_count` de la baseline, graine 1) ; 168 passent par
`choose_eviction` (sonde du diagnostic : 3 de messages propres, 0 de copie
à plusieurs jetons), la dernière est un message créé dans un tampon plein
(`traffic.py` stocke sans ce hook). Des 16 messages spontanés non
livrés, aucun n'a perdu ses copies avant le TTL : 11 ont un destinataire
parti du site, 5 un destinataire présent jamais atteint.

**(g) Coût de calcul.** Les hooks de l'algorithme prennent 3 215 s sur
5 645 (57 %) : `control_broadcasts` (reconstruction et tri des vecteurs)
1 737 s (31 %), `decide` 1 316 s (23 %), `select_links` 83 s,
`on_tick` 46 s, `on_control_received` 34 s. Les 52,9 millions de tirages
de perte du moteur pour les annonces ne sont pas comptés dans ces
chiffres.

**(h) Énergie.** Énergie algo 42,9 mAh par téléphone, dont 38,9 pour les
connexions. Il reste 4,0 mAh (9 %) pour l'émission et la réception, dont
la réception des annonces est la plus grosse part en octets (38,2 Go
contre 1,6 Go de données).

### 2.4 Lecture du code (avant le diagnostic)

Mécanismes que le diagnostic chiffre ci-dessus :

- Chaque récepteur à portée paie la taille de l'annonce sur son budget de
  31 000 o par tick **avant** le tirage de perte
  (`network._send_control_broadcast`) : une annonce perdue coûte quand
  même son temps d'antenne, et la réception est sautée (sans compter de
  perte) quand le budget ne suffit plus.
- La troncature trie sur `(sauts, identifiant)` : à saut égal, les petits
  identifiants passent et les grands ne sont jamais annoncés au-delà du
  premier saut.
- `decide` ne tire une copie que vers le **meilleur** prochain saut, qui
  peut ne pas avoir de liaison prête (6 places, 12 s d'établissement).
- Hors tirage, une copie à `hops ≥ ttl_hops − horizon_hops` = 3 ne se
  réplique plus.
- `_next_hop` départage les voisins à distance égale par la distance réelle
  (`node.position`). **C'est un oracle hérité de la v1**, présenté comme
  l'équivalent d'un RSSI mesuré sur l'annonce reçue, mais sans le bruit ni
  le fading d'un vrai RSSI. Une v2 reprise l'hérite sans le changer et
  doit le dire dans le « Non modélisé » de sa spec
  (`docs/algorithmes/specs/HORIZON-V2.md`) ; H1 en réduit le poids (un
  contact qui progresse est accepté sans ce départage).

## 3. Hypothèses (pour référence)

Aucune ne peut passer le critère de livraison (§2.2). Le tableau dit ce que
chacune pourrait apporter si l'utilisateur fixe un autre critère.

| Idée | Paramètre (valeur v1) | Ce que dit le diagnostic | Gain possible hors livraison |
|---|---|---|---|
| H1 | `pull_any_progress` (`False`) | 3,9 % des attentes de tirage avaient un contact connecté qui progressait (d) | faible : un peu de part ≤ 2 min |
| H2 | `announce_load_share` (`None`) | annonces = 30,6 % du temps radio, 44 % de réceptions utiles, 31 % du temps de calcul (a, g) | **temps de calcul** (le plus fort), part ≤ 2 min (budget rendu aux données), énergie algo (au plus les 4,0 mAh hors connexions) |
| H3 | `fair_truncation` (`False`) | 99 % des annonces tronquées, champ absent pour 64 % des porteurs à 2-5 sauts (b) | part ≤ 2 min (plus de tirages) |
| H4 | `keep_precious_on_eviction` (`False`) | 169 évictions, aucun message perdu par éviction (f) | aucun : **sans objet** dans ce scénario |
| H5 | `reserve_hops` (`None` = 5) | 39 % des blocages de la réserve auraient transmis (e) | part ≤ 2 min peut-être, au prix de l'overhead (garde-fou de +20 %) |

### H1 — Tirage vers tout lien prêt qui progresse (`pull_any_progress`, v1 : `False`)

- **Mécanisme.** Quand le porteur a un prochain saut de tirage mais que le
  contact n'est pas ce meilleur saut, la copie lui est quand même tirée si
  le dernier vecteur reçu de ce contact (dans `entry_ttl_s`) le place
  strictement plus près du destinataire que le porteur, et si le TTL de
  sauts permet encore d'arriver (`hops + dist_contact ≤ ttl_hops`). Même
  `on_forward` que le tirage v1. `select_links` ne change pas.
- **Effet attendu.** Une copie avance sur les liaisons déjà ouvertes au
  lieu d'attendre une liaison vers un voisin précis. Le diagnostic limite
  ce gain : 3,9 % des attentes seulement sont concernées.
- **Coût radio/énergie.** Aucun octet de plus ; un tirage reste un envoi de
  données facturé par le moteur.
- **RAM.** Aucune. **CPU.** Négligeable.
- **Oracle.** Aucun : la décision lit le vecteur reçu du contact, la table
  du porteur et l'en-tête du message.
- **Références.** F. Ye, G. Zhong, S. Lu, L. Zhang, *GRAdient Broadcast: A
  Robust Data Delivery Protocol for Large Scale Sensor Networks*, Wireless
  Networks 11(3), 2005 ; S. Biswas, R. Morris, *ExOR: Opportunistic
  Multi-Hop Routing for Wireless Networks*, SIGCOMM 2005.

### H2 — Période d'annonce adaptée à la densité (`announce_load_share`, v1 : `None`)

- **Mécanisme.** Chaque nœud allonge sa période pour que ses annonces
  prennent au plus une part `s` du temps d'antenne de ses voisins :
  `période = max(announce_period_s, n × taille / (s × débit))`, où `n` est
  le nombre de voisins dont il a reçu un vecteur encore retenu, `taille`
  celle de l'annonce qu'il va émettre et `débit` le
  `transfer_rate_bytes_per_s` du run (`on_ble_config`). Si chaque nœud
  d'une zone fait de même, la part des annonces dans le budget d'un
  récepteur vaut à peu près `s` quelle que soit la densité. L'annonce porte
  sa période dans un en-tête de 2 octets, et le récepteur retient le
  vecteur `entry_ttl_s / announce_period_s` (= 3) périodes de cet émetteur
  au lieu de 15 s fixes. À `s = 0,1` et 50 voisins entendus (médiane du
  diagnostic), période ≈ 27 s au lieu de 5 s.
- **Effet attendu.** La part des annonces passe de 30,6 % (mesurée) à
  environ 10 % du temps radio, moins de collisions sur les canaux
  d'annonce, ~5 fois moins de reconstructions et de tirages de perte.
  Risque : un champ plus ancien ; le prochain saut reste choisi parmi les
  voisins du tick, donc un vecteur ancien ne peut au pire que mal orienter
  un tirage, borné par le TTL de sauts. Témoin sans code :
  `announce_period_s=30.0;entry_ttl_s=90.0`.
- **Faiblesse : rétroaction bornée.** `n` compte les émetteurs dont le
  vecteur est encore retenu, soit jusqu'à 3 de leurs périodes : un voisin
  parti reste compté jusqu'à 3 périodes, `n` est surestimé, la période
  s'allonge, et la rétention avec elle. La boucle est positive mais bornée
  par le renouvellement des voisins (84 % des paires à 30 m encore à portée
  après 100 s, revue de réalisme §3.2). Compter seulement les vecteurs
  reçus depuis moins de `entry_ttl_s` sous-compterait au contraire les
  voisins dont la période dépasse 15 s, et ferait osciller la période. À
  surveiller (`_periods`) si l'idée est un jour balayée.
- **Coût radio/énergie.** +2 octets par annonce, facturés comme le reste de
  l'annonce (`control_broadcasts`). Moins d'octets d'annonce émis et reçus.
- **RAM.** Un flottant par nœud : négligeable. **CPU.** Le plus fort gain
  possible : `control_broadcasts` pèse 31 % du run (g).
- **Oracle.** Aucun : `n` compte les vecteurs reçus ; le débit nominal de
  sa radio est connu du téléphone ; la période d'un émetteur arrive dans son
  annonce, facturée.
- **Références.** P. Levis, N. Patel, D. Culler, S. Shenker, *Trickle: A
  Self-Regulating Algorithm for Code Propagation and Maintenance in
  Wireless Sensor Networks*, NSDI 2004 (RFC 6206) ; ETSI TS 102 687,
  *Decentralized Congestion Control*.

### H3 — Troncature équitable du vecteur (`fair_truncation`, v1 : `False`)

- **Mécanisme.** Au-delà du plafond, les entrées restent triées par nombre
  de sauts, mais l'égalité se départage par un hachage entier fixe de
  `(destination, émetteur)` au lieu de l'identifiant : chaque émetteur
  garde un sous-ensemble différent et stable.
- **Effet attendu.** Moins de destinations sans champ (64 % des porteurs à
  2-5 sauts aujourd'hui) : plus de tirages, latence plus basse.
- **Coût radio/énergie.** Aucun. **RAM.** Aucune. **CPU.** Négligeable.
- **Oracle.** Aucun : table du nœud et son propre identifiant.
- **Références.** Propre au projet.

### H4 — Éviction qui protège les copies uniques (`keep_precious_on_eviction`, v1 : `False`)

- **Mécanisme.** `choose_eviction` évince, dans l'ordre FIFO, la première
  copie qui n'est ni un message du nœud, ni une copie à plusieurs jetons,
  ni une copie arrivée par tirage (marquée dans `on_forward`).
- **Diagnostic.** Sans objet ici : 169 évictions par run et aucun message
  perdu par éviction. L'idée ne vaudrait que dans un scénario où les
  tampons débordent (ancienne radio : 1,8 million d'évictions par run).
- **Coût, RAM, CPU.** Aucun octet ; une clé dans `routing_state` des copies
  tirées ; un parcours du tampon par éviction.
- **Oracle.** Aucun.
- **Références.** A. Krifa, C. Barakat, T. Spyropoulos, *Optimal Buffer
  Management Policies for Delay Tolerant Networks*, IEEE SECON 2008 ;
  A. Lindgren, K. S. Phanse, *Evaluation of Queueing Policies and
  Forwarding Strategies for Routing in Intermittently Connected Networks*,
  COMSWARE 2006.

### H5 — Réserve de sauts découplée du rayon du champ (`reserve_hops`, v1 : `None` = `horizon_hops`)

- **Mécanisme.** Hors tirage, une copie ne se réplique plus à partir de
  `hops ≥ ttl_hops − reserve_hops` au lieu de `ttl_hops − horizon_hops`.
- **Effet attendu.** 39 % des blocages actuels deviendraient des
  transmissions : copies plus loin, peut-être plus vite livrées, mais plus
  d'overhead et de temps de calcul.
- **Coût radio/énergie.** Plus d'envois de données, facturés par le moteur.
  **RAM.** Aucune (tampons plafonnés). **CPU.** Plus de `decide` : la seule
  idée qui ralentirait le run.
- **Oracle.** Aucun.
- **Références.** Propre au projet ; phases MANET et DTN séparées :
  J. Whitbeck, V. Conan, *HYMAD*, Computer Communications 33(13), 2010.

## 4. Méthode (si le critère change)

1. Porte : plafond de livraison et diagnostic (Task 0 du plan). Elle
   arrête le plan aujourd'hui.
2. Implémenter les idées gardées, désactivées par défaut, chacune avec son
   test, plus le test d'équivalence v1.
3. **Balayage A** : `""` (= v1) et chaque idée seule, graines 1 à 4.
4. **Balayage B** : l'ensemble `R` des idées qui passent, `R` moins chacune,
   et si H2 passe, deux autres valeurs de `s` et le témoin de période fixe.
5. Retirer du code les idées rejetées ; les retenues deviennent les défauts.
6. Validation : `horizon` contre `horizon_v2`, graines 42 1 2 3, adoption
   0,5.

## 5. Hors périmètre

`network.py`, `SimulationConfig` et ses défauts, `horizon.py`,
`fresh_spray.py`, les autres algorithmes, les défauts de la v1.

## 6. Résultats

**Résultat négatif.** Le critère « +1 point de livraison, positif sur
chaque graine » est hors d'atteinte pour `horizon` : plafond de 0,64 à
0,92 point selon la graine, 0,81 en moyenne (§2.2), et au plus ~0,26 point
récupérable sur la graine 1 (§2.3 f). Aucun code n'est écrit, aucun
balayage n'est lancé. Si l'utilisateur fixe un autre critère, la piste la
plus forte est H2 (temps de calcul, part ≤ 2 min), puis H3 (part ≤ 2 min) ;
H4 est sans objet dans ce scénario.
