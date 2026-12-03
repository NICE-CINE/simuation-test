# HORIZON v2 — design

> **Statut** : validée le 3 déc. 2026 (critère « latence ou énergie »
> passé, PASS-LE, chiffres en §6). Spec de la phase 2 de la mission « v2 de 5 algorithmes »
> (30 nov. 2026), branche `feat/algos-v2`. Le plan d'implémentation est
> `docs/superpowers/plans/2026-11-30-horizon-v2.md`.
>
> **Révisée le 2 déc. 2026 : critère latence ou énergie.** Le 30 nov., le
> critère « +1 point de livraison » était hors d'atteinte (`horizon` v1 livre
> déjà 99,2 %, §2.2) et le plan s'était arrêté à sa porte sans code. Le
> 1er déc., l'utilisateur a remplacé ce critère par « latence **ou**
> énergie » (§1). Le diagnostic (§2) reste valable ; les hypothèses sont
> reclassées selon ce qu'elles visent (§3) ; H1, H4 et H5 sont écartées
> (relecture du 2 déc.) et une nouvelle idée, H6 `useful_links_only`, vise
> l'énergie et la latence. Trois idées entrent dans l'ablation : H2, H3,
> H6.

## Objectif

Une v2 de `horizon`, `horizon_v2`, qui livre **plus vite** (part livrée en
2 min au plus) **ou** consomme **moins d'énergie algo** que la v1 sur le
scénario de réglage, sans perdre de livraison au-delà de 0,2 point et sans
dépasser les garde-fous d'overhead et d'énergie (§1).

`horizon_v2` est une sous-classe de `HorizonRouting`
(`src/festival_ble_sim/routing/horizon_v2.py`), enregistrée sous son propre
nom dans `routing/registry.py`. `horizon.py` et `fresh_spray.py` ne
changent pas. Chaque idée est un paramètre du constructeur ; désactivées,
elles redonnent la v1 au message près (test d'équivalence).

## 1. Critères de décision

Critère de l'utilisateur (1er déc. 2026), commun à `gossip_a`, `tide` et
`horizon`. Mesuré sur le scénario de réglage, graines 1 2 3 4, apparié par
graine contre la v1 :

- Une idée (ou un ensemble) est **retenue** si :
  - **(L)** le gain moyen de `delivered_within_120s_ratio` dépasse
    **+2 points** ET il est positif sur **chaque** graine ;
  - **OU (E)** `avg_algo_energy_consumed_mah` baisse de plus de **10 %** en
    moyenne (rapport des moyennes < 0,90) ET baisse sur **chaque** graine.
- **Garde-fous** (toujours, contre la v1) : `delivery_ratio` moyen pas plus
  de **0,2 point** sous la v1 ; `overhead` ≤ ×1,20 ;
  `avg_algo_energy_consumed_mah` ≤ ×1,20.
- **Alerte latence** (décision de l'orchestrateur, la même pour les trois
  algos) : si l'ensemble retenu ne passe que sur (E) et que sa part ≤ 2 min
  moyenne baisse de plus de 2 points contre la v1, ou que sa latence p95
  augmente de plus de 20 %, le script de verdict affiche `ALERTE LATENCE`
  et on s'arrête avant d'en faire les défauts : l'utilisateur décide. Même
  règle en validation.
- **Rapportés aussi** : `delivered_within_600s_ratio`, `avg_latency_s`,
  `p95_latency_s`, `delivery_ratio`, l'énergie de connexion par téléphone
  (`total_connection_energy_consumed_mah` ramenée par téléphone) et, propre
  à `horizon`, le temps de calcul (`wall_s` du balayage). Le temps de calcul
  est rapporté, il ne change pas la décision.
- **Méthode** : ablation comme `dasfv_v2` et `spray_wait_v2` (tout activé,
  tout désactivé = v1, chaque idée seule, chaque idée retirée) ; l'ensemble
  retenu doit lui-même passer le critère contre la v1 ; une idée qui ne
  passe pas est **retirée du code**.
- **La graine 42 n'est jamais utilisée pour régler.** Le script de verdict
  refuse toute ligne de graine 42 au réglage, exige exactement les graines
  1 2 3 4 (42 1 2 3 en validation) et refuse de conclure si
  `messages_created` diffère graine par graine (runs non appariés).
- **Validation** : scénario de validation (adoption 0,5, graines 42 1 2 3),
  `horizon_v2` seule, comparée à la baseline v1 de validation déjà archivée
  (`archives/2026-11-30_17-59-16_comparaison_small.csv`). Le critère doit y
  tenir dans le même sens (gain de la métrique retenue, garde-fous), sans
  exiger la marge de réglage (+2 points, −10 %) graine par graine.

Seuils concrets au réglage (v1, §2.2) :

| | Seuil | v1 (moyenne) |
|---|---|---|
| (L) part ≤ 2 min | > 32,5 % en moyenne, et > 31,80 / 29,74 / 29,46 / 31,06 % sur les graines 1 à 4 | 30,5 % |
| (E) énergie algo | < 38,71 mAh/tél. en moyenne (−4,30), et < 42,89 / 42,36 / 42,98 / 43,79 sur les graines 1 à 4 | 43,01 |
| Garde-fou livraison | ≥ 98,99 % en moyenne | 99,19 % |
| Garde-fou overhead | ≤ 221,7 | 184,7 |
| Garde-fou énergie | ≤ 51,6 mAh/tél. | 43,01 |

**(E) ne s'atteint qu'en ouvrant moins de connexions.** L'énergie algo hors
connexions (émission et réception) vaut 3,95 mAh par téléphone en moyenne,
moins que les 4,30 mAh à gagner : même des annonces et des données
gratuites ne suffiraient pas. Seules les idées qui ouvrent moins de liens
(H6) peuvent passer (E).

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

### 2.2 Baseline v1

Réglage : `archives/2026-11-30_12-08-26_comparaison_small.csv` (code
`f3dafcc`, `dirty` = False), analysée dans
`docs/resultats/2026-11-30-baseline-v1.md`. Valeurs par graine recalculées
depuis le CSV ; énergie de connexion par téléphone =
`total_connection_energy_consumed_mah × avg_algo / total_algo`.

| `horizon` v1, réglage | g1 | g2 | g3 | g4 | Moyenne ± IC95 |
|---|---|---|---|---|---|
| Livraison (%) | 99,17 | 99,16 | 99,08 | 99,36 | 99,19 ± 0,19 |
| ≤ 2 min (%) | 31,80 | 29,74 | 29,46 | 31,06 | 30,5 ± 1,8 |
| ≤ 10 min (%) | 97,50 | 97,60 | 97,05 | 97,61 | 97,4 ± 0,4 |
| Latence moyenne (s) | 190 | 200 | 204 | 196 | 198 ± 10 |
| Latence p95 (s) | 418 | 465 | 457 | 428 | 442 ± 36 |
| Overhead | 191,67 | 186,41 | 179,63 | 181,18 | 184,72 ± 8,69 |
| Énergie algo (mAh/tél.) | 42,89 | 42,36 | 42,98 | 43,79 | 43,01 ± 0,94 |
| dont connexions (mAh/tél.) | 38,92 | 38,46 | 39,04 | 39,83 | 39,06 (90,8 %) |

Autres colonnes (moyennes) : 4,10 sauts, 211 ± 255 évictions, réponses
livrées à 98,8 %.

Validation (adoption 0,5) : `archives/2026-11-30_17-59-16_comparaison_small.csv`
(code `89df970`, `dirty` = False), graines 42 / 1 / 2 / 3 :

| `horizon` v1, validation | g42 | g1 | g2 | g3 | Moyenne ± IC95 |
|---|---|---|---|---|---|
| Livraison (%) | 98,82 | 98,11 | 98,27 | 98,72 | 98,48 ± 0,55 |
| ≤ 2 min (%) | 24,71 | 21,42 | 22,67 | 23,62 | 23,1 ± 2,2 |
| ≤ 10 min (%) | 95,42 | 93,34 | 94,01 | 94,41 | 94,3 ± 1,4 |
| Latence moyenne / p95 (s) | 232 / 536 | 254 / 593 | 245 / 579 | 240 / 571 | 243 ± 14 / 570 |
| Overhead | 317,49 | 343,40 | 330,60 | 324,79 | 329,07 ± 17,43 |
| Énergie algo (mAh/tél.) | 42,42 | 42,56 | 42,00 | 42,29 | 42,32 ± 0,38 |
| dont connexions | 37,78 | 37,80 | 37,23 | 37,66 | 37,62 (88,9 %) |

5 h 11 par run de validation (graine 1, CPU en partie surchargé), pic RSS
~2 Go ; ~1 h 30 par run au réglage avec ~10 processus, pic RSS ≤ 0,7 Go
(journal systemd de la VM).

**Historique (critère du 30 nov.).** Le plafond de livraison
`100 − livraison` valait 0,83 / 0,84 / 0,92 / 0,64 point (moyenne 0,81) :
aucun gain de plus d'un point n'était possible, et sur la graine 1 au plus
~0,26 point était récupérable (§2.3 f). C'est ce qui a arrêté le plan.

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
contre 1,6 Go de données). Avec les coûts d'`EnergyConfig` (réception
6,3·10⁻⁸ mAh/o + 1,7·10⁻⁵ par réception, émission 2,4·10⁻⁷ mAh/o +
2,9·10⁻⁵ par émission), les annonces coûtent ≈ 3,1 mAh par téléphone
(réception 2,4 + 0,4, émission 0,3) : ~7 % de l'énergie algo.

**(i) Ce que les v2 déjà faites apprennent** (`docs/resultats/2026-12-01-optimisation-v2.md`).
Dans `spray_wait` v1, 92 % des liens ne transportaient rien et prenaient
des places de connexion aux deux bouts, destinations comprises ; ne
composer que vers les destinations quand toutes les copies attendent
(`spray_wait_v2`, `useful_links_only`) a donné une énergie algo ×0,26 et
une part ≤ 2 min de 21,6 à 37,2 %. Chez `horizon`, une copie quitte la
phase de spray vite (16 jetons, coupés en deux à chaque contact : quatre
contacts suffisent), puis attend son destinataire, un prochain saut du
champ ou, via `fresh_spray`, un contact qui a vu le destinataire. Une
part inconnue mais probablement grande des porteurs n'a donc que des
copies en attente, et compose quand même vers ses voisins les plus
proches (`select_links` de la v1 : prochains sauts, destinations, puis les
plus proches). C'est le levier de H6.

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
- Chaque lien que `select_links` choisit est une connexion ouverte
  (`network._update_connections`) : 12 s d'établissement facturées aux deux
  bouts (`connection_setup_mah`), une place sur chacun des deux téléphones
  (6 au plus), 3 mA par lien au-delà du premier tant qu'il reste ouvert, et
  il ne se ferme qu'après 30 s sans données.
- `_next_hop` départage les voisins à distance égale par la distance réelle
  (`node.position`). **C'est un oracle hérité de la v1**, présenté comme
  l'équivalent d'un RSSI mesuré sur l'annonce reçue, mais sans le bruit ni
  le fading d'un vrai RSSI. La v2 l'hérite sans le changer et doit le dire
  dans le « Non modélisé » de sa spec (`docs/algorithmes/specs/HORIZON-V2.md`).

## 3. Hypothèses

### 3.1 Reclassement selon le nouveau critère

Effets attendus estimés à partir du diagnostic (§2.3) et des seuils du §1 ;
aucun n'est mesuré. « Seule » : l'idée seule contre la v1.

| Idée | Paramètre (valeur v1) | Vise | Effet attendu | Peut passer seule ? | Ablation |
|---|---|---|---|---|---|
| H1 | `pull_any_progress` (`False`) | L, faiblement | ≤ 2 min +0 à +1 pt : 3,9 % des attentes de tirage avaient un contact lié qui progressait (d) ; énergie ≈ 0 | non : ne peut ni passer seule (L demande > +2) ni coûter +2 points au retrait ; et H6 l'annule en partie (un porteur en attente ne compose plus les contacts qui progressent sans être le meilleur saut) | **écartée** |
| H2 | `announce_load_share` (`None`) | L (et E faible, temps de calcul) | ≤ 2 min −1 à +3 pts (signe incertain : réception meilleure, 44 % → plus, mais champ plus ancien, période ~27 s au lieu de 5, plafonnée à 30 s) ; énergie −2 mAh/tél. (−5 %) : annonces ≈ 3,1 mAh, réduites des deux tiers (h) ; calcul −20 à −30 % (`control_broadcasts` = 31 %, g) | L peut-être ; E non (−5 % < −10 %) | **oui** |
| H3 | `fair_truncation` (`False`) | L | ≤ 2 min +1 à +4 pts : le champ manque la destination pour 64 % des porteurs à 2-5 sauts (b), donc plus de tirages ; énergie ≈ 0 | L peut-être | **oui** |
| H4 | `keep_precious_on_eviction` (`False`) | aucun (livraison seule) | sans objet : 169 évictions par run, aucun message perdu par éviction (f) | non | **écartée** |
| H5 | `reserve_hops` (`None` = 5) | L (faible), contre l'overhead | ≤ 2 min 0 à +2 pts (copies plus loin) ; overhead en hausse : 39 % des 161,8 M blocages de la réserve auraient transmis (e), risque réel de dépasser ×1,20 ; énergie ≈ 0 à + | peu probable (garde-fou) | **écartée** |
| H6 (nouvelle) | `useful_links_only` (`False`) | **E et L** | énergie algo ×0,4 à ×0,8 (connexions = 90,8 %) ; ≤ 2 min +2 à +8 pts (places libérées pour les prochains sauts et les destinations) ; overhead en baisse ; calcul en baisse (moins de liens, donc moins de `decide`, 23 % du run) | **oui, la seule qui puisse passer (E)** | **oui** |

Trois idées dans l'ablation : H2, H3, H6. Écartées (relecture du 2 déc.,
décision de l'orchestrateur) :

- **H4** ne vise que la livraison, et le diagnostic la montre sans objet
  dans ce scénario ;
- **H1** attend +0 à +1 point : elle ne peut ni passer (L) seule ni coûter
  +2 points quand on la retire ; et elle ne complète pas H6, qui empêche
  justement le porteur en attente de composer les contacts qui progressent
  sans être le meilleur saut ;
- **H5** a un gain de latence faible et un vrai risque de dépasser le
  garde-fou d'overhead.

Avec trois idées, l'ablation (8 variantes, §4) mesure tous les
sous-ensembles : pas de balayage de confirmation. Aucune autre idée
nouvelle : le temps de calcul (1 h 30 par run) borne l'ablation.

Les gains attendus de H3 et H6 reposent, comme ceux des deux v2 déjà
faites, sur la **découverte parfaite des voisins** du simulateur (limite
n° 2 de `docs/revue/2026-11-12-realisme.md`) : chaque téléphone connaît à
chaque seconde tous ses voisins à portée et reconnaît sans délai son
destinataire et ses prochains sauts parmi eux. Ce sont des bornes hautes.

### H1 — Tirage vers tout lien prêt qui progresse (`pull_any_progress`, v1 : `False`) — écartée

Écartée le 2 déc. (§3.1) : gain attendu trop faible pour le critère, et en partie annulée par H6. Elle n'est pas implémentée ; sa description reste pour référence.

- **Vise** : L.
- **Mécanisme.** Quand le porteur a un prochain saut de tirage mais que le
  contact n'est pas ce meilleur saut, la copie lui est quand même tirée si
  le dernier vecteur reçu de ce contact (dans `entry_ttl_s`) le place
  strictement plus près du destinataire que le porteur, et si le TTL de
  sauts permet encore d'arriver (`hops + dist_contact ≤ ttl_hops`). Même
  `on_forward` que le tirage v1. `select_links` ne change pas.
- **Effet attendu.** Une copie avance sur les liaisons déjà ouvertes au
  lieu d'attendre une liaison vers un voisin précis. Le diagnostic limite
  ce gain : 3,9 % des attentes seulement sont concernées. ≤ 2 min +0 à
  +1 point.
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

- **Vise** : L ; E de façon marginale ; temps de calcul.
- **Mécanisme.** Chaque nœud allonge sa période pour que ses annonces
  prennent au plus une part `s` du temps d'antenne de ses voisins :
  `période = max(announce_period_s, min(30 s, n × taille / (s × débit)))`, où `n` est
  le nombre de voisins dont il a reçu un vecteur encore retenu, `taille`
  celle de l'annonce qu'il va émettre et `débit` le
  `transfer_rate_bytes_per_s` du run (`on_ble_config`). Si chaque nœud
  d'une zone fait de même, la part des annonces dans le budget d'un
  récepteur vaut à peu près `s` quelle que soit la densité. L'annonce porte
  sa période dans un en-tête de 2 octets, et le récepteur retient le
  vecteur `entry_ttl_s / announce_period_s` (= 3) périodes de cet émetteur
  au lieu de 15 s fixes. À `s = 0,1` et 50 voisins entendus (médiane du
  diagnostic), période ≈ 27 s au lieu de 5 s ; à 99 voisins, elle
  atteindrait ~53 s (rétention 158 s) sans plafond. **Plafond de 30 s**
  (constante `_MAX_PERIOD_S`), soit une rétention d'au plus 90 s : au-delà,
  un vecteur survivrait à la plupart des paires de voisins (84 % des paires
  à 30 m encore à portée après 100 s, revue de réalisme §3.2). Une seule
  valeur, `s = 0,1`, est mesurée (budget de variantes, §4).
- **Effet attendu.** La part des annonces passe de 30,6 % (mesurée) à
  environ 10 % du temps radio, moins de collisions sur les canaux
  d'annonce, ~5 fois moins de reconstructions et de tirages de perte.
  Énergie : les annonces coûtent ≈ 3,1 mAh par téléphone (§2.3 h) ; en
  retirer les deux tiers fait ≈ −2 mAh, soit −5 % : **H2 seule ne peut pas
  passer (E)**, elle peut s'ajouter à H6. Latence : signe incertain (−1 à
  +3 points) ; un champ plus ancien contre une meilleure réception et du
  budget rendu aux données. Le prochain saut reste choisi parmi les
  voisins du tick, donc un vecteur ancien ne peut au pire que mal orienter
  un tirage, borné par le TTL de sauts.
- **Faiblesse : rétroaction bornée.** `n` compte les émetteurs dont le
  vecteur est encore retenu, soit jusqu'à 3 de leurs périodes : un voisin
  parti reste compté jusqu'à 3 périodes, `n` est surestimé, la période
  s'allonge, et la rétention avec elle. La boucle est positive mais bornée
  par le renouvellement des voisins et par le plafond de 30 s. Compter seulement les vecteurs
  reçus depuis moins de `entry_ttl_s` sous-compterait au contraire les
  voisins dont la période dépasse 15 s, et ferait osciller la période. À
  surveiller (`_periods`).
- **Coût radio/énergie.** +2 octets par annonce, facturés comme le reste de
  l'annonce (`control_broadcasts`). Moins d'octets d'annonce émis et reçus.
- **RAM.** Un flottant par nœud ; `_heard` garde ses vecteurs jusqu'à 90 s
  au lieu de 15 s, mais toujours au plus une entrée par paire
  récepteur-émetteur (le vecteur le plus récent remplace l'ancien) :
  négligeable. **CPU.** Le plus fort gain de calcul : `control_broadcasts` pèse 31 % du run (g).
- **Oracle.** Aucun : `n` compte les vecteurs reçus ; le débit nominal de
  sa radio est connu du téléphone ; la période d'un émetteur arrive dans son
  annonce, facturée.
- **Références.** P. Levis, N. Patel, D. Culler, S. Shenker, *Trickle: A
  Self-Regulating Algorithm for Code Propagation and Maintenance in
  Wireless Sensor Networks*, NSDI 2004 (RFC 6206) ; ETSI TS 102 687,
  *Decentralized Congestion Control*.

### H3 — Troncature équitable du vecteur (`fair_truncation`, v1 : `False`)

- **Vise** : L.
- **Mécanisme.** Au-delà du plafond, les entrées restent triées par nombre
  de sauts, mais l'égalité se départage par un hachage entier fixe de
  `(destination, émetteur)` au lieu de l'identifiant : chaque émetteur
  garde un sous-ensemble différent et stable.
- **Effet attendu.** Moins de destinations sans champ (64 % des porteurs à
  2-5 sauts aujourd'hui) : plus de tirages, ≤ 2 min +1 à +4 points.
  Énergie ≈ 0 (un peu plus de liens vers des prochains sauts, que
  `select_links` met déjà en tête).
- **Coût radio/énergie.** Aucun. **RAM.** Aucune. **CPU.** Négligeable.
- **Oracle.** Aucun : table du nœud et son propre identifiant.
- **Références.** Propre au projet.

### H4 — Éviction qui protège les copies uniques (`keep_precious_on_eviction`) — écartée

Elle ne vise que la livraison, et le diagnostic la montre sans objet ici :
169 évictions par run et aucun message perdu par éviction (§2.3 f). Elle ne
vaudrait que dans un scénario où les tampons débordent (ancienne radio :
1,8 million d'évictions par run). Elle n'est pas implémentée.

### H5 — Réserve de sauts découplée du rayon du champ (`reserve_hops`, v1 : `None` = `horizon_hops`) — écartée

Écartée le 2 déc. (§3.1) : gain de latence faible, vrai risque de dépasser le garde-fou d'overhead. Elle n'est pas implémentée ; sa description reste pour référence.

- **Vise** : L, faiblement ; elle va contre l'overhead.
- **Mécanisme.** Hors tirage, une copie ne se réplique plus à partir de
  `hops ≥ ttl_hops − reserve_hops` au lieu de `ttl_hops − horizon_hops`.
  Elle aurait été mesurée à `reserve_hops = 3`.
- **Effet attendu.** 39 % des blocages actuels deviendraient des
  transmissions : copies plus loin, peut-être plus vite livrées (≤ 2 min
  0 à +2 points), mais plus d'overhead (risque de dépasser ×1,20) et de
  temps de calcul.
- **Coût radio/énergie.** Plus d'envois de données, facturés par le moteur.
  **RAM.** Aucune (tampons plafonnés). **CPU.** Plus de `decide` : la seule
  idée qui ralentirait le run.
- **Oracle.** Aucun.
- **Références.** Propre au projet ; phases MANET et DTN séparées :
  J. Whitbeck, V. Conan, *HYMAD*, Computer Communications 33(13), 2010.

### H6 — Liens utiles seulement (`useful_links_only`, v1 : `False`) — nouvelle

- **Vise** : **E et L**.
- **Mécanisme.** Dans `select_links`, un porteur dont **aucune** copie ne
  peut plus se répandre ne compose que vers les destinations de ses copies
  et leurs prochains sauts de tirage. Une copie « peut se répandre » si
  elle a plus d'un jeton, qu'elle est hors de la réserve de sauts
  (`hops < ttl_hops − horizon_hops`) et qu'elle n'a pas de prochain saut de tirage (sinon
  `decide` de la v1 ne l'envoie qu'à ce prochain saut). Dès qu'une copie
  peut se répandre, `select_links` est celui de la v1. `decide` ne change
  pas : un lien ouvert par l'autre bout sert comme en v1. C'est l'idée de
  `spray_wait_v2` (`useful_links_only`) transposée à `horizon`.
- **Effet attendu.** Les connexions font 39,06 des 43,01 mAh (90,8 %) ;
  chaque lien ouvert coûte 12 s d'établissement aux deux bouts, une place
  sur chacun et 3 mA au-delà du premier pendant au moins 30 s. Énergie algo
  ×0,4 à ×0,8 selon la part des porteurs qui n'ont que des copies en
  attente (non mesurée ; `spray_wait_v2` : ×0,26) ; (E) demande ×0,90 au
  plus, soit couper ≥ 11 % de l'énergie de connexion. Latence : les places
  libérées aux deux bouts servent aux prochains sauts et aux destinations
  (≤ 2 min +2 à +8 points ; `spray_wait_v2` : +15,6). Overhead en baisse
  (moins de réplications `met_dst`). Calcul en baisse.
- **Risques.** (1) Un porteur en attente ne compose plus vers un voisin qui
  a vu le destinataire (`met_dst`) ou plus récemment que lui (*focus*) :
  ces voisins ne se reconnaissent qu'après connexion (leur table est
  facturée par `connection_table_bytes`). Si ces réplications portaient
  des livraisons, la livraison baisse (garde-fou −0,2 point). (2) Moins de
  connexions, donc les acks de livraison circulent moins vite : des copies
  livrées restent plus longtemps dans les tampons. (3) Les balises ne sont
  pas traitées à part (le scénario n'en a pas) : un porteur en attente ne
  compose plus vers une balise.
- **Coût radio/énergie.** Aucun octet de plus ; moins de connexions.
- **RAM.** Aucune. **CPU.** Un passage sur le tampon par appel de
  `select_links`, comme la v1 (`_pull_target` est en cache par tick) ; moins
  de liens, donc moins d'appels à `decide`.
- **Oracle.** Aucun de plus que la v1 : la destination reconnue parmi les
  voisins (même hypothèse que `RoutingAlgorithm.select_links`, limite n° 2
  de la revue de réalisme) et les prochains sauts tirés des vecteurs reçus.
- **Références.** `spray_wait_v2` (propre au projet, `docs/algorithmes/specs/SPRAY-WAIT-V2.md`) ;
  phase d'attente de T. Spyropoulos, K. Psounis, C. S. Raghavendra,
  *Spray and Wait*, WDTN 2005.

## 4. Méthode

1. **Porte** (Task 0 du plan) : critère atteignable ? Oui. (L) : 69 points
   de marge sur la part ≤ 2 min. (E) : seulement par les connexions
   (§1), donc H6 doit être dans l'ablation.
2. Implémenter H2, H3, H6, désactivées par défaut, chacune avec ses
   tests (dont les `ValueError` de ses paramètres), plus le test
   d'équivalence v1 et un test d'intégration « tout activé ».
3. **Balayage d'ablation** (8 variantes × graines 1 à 4 = 32 runs, 3 vagues
   de 12 workers, ≈ 4 h 30 à 5 h) : `""` (= v1), tout activé, chaque idée
   seule (3), tout sauf chaque idée (3). Ce sont tous les sous-ensembles des
   trois idées. Contrôle de déterminisme : la ligne `""` redonne la
   baseline v1.
4. **Règle fixe** (script de verdict) :
   - une idée est candidate si elle passe seule contre la v1 (critère et
     garde-fous) ou si la retirer de « tout activé » coûte (L) ou (E) ;
   - l'ensemble des candidates et chacun de ses « moins une idée » sont
     déjà dans l'ablation (tous les sous-ensembles y sont) : pas de
     confirmation ; si le script en demande une, c'est qu'un run manque, à
     relancer ;
   - dans l'ensemble mesuré, une idée dont le retrait ne coûte ni (L) ni
     (E) est retirée, une à la fois (la plus faible seule d'abord : deux
     idées redondantes ont chacune l'air inutile à côté de l'autre) ;
   - l'ensemble final doit passer contre la v1 ; sinon on prend le
     sous-ensemble mesuré qui passe, puis la meilleure idée seule, puis
     rien ;
   - s'il ne passe que sur (E) et que la latence se dégrade (part ≤ 2 min
     −2 points ou p95 +20 %), `ALERTE LATENCE` : arrêt avant les défauts,
     l'utilisateur décide (§1).
5. Retirer du code les idées rejetées ; les retenues deviennent les défauts.
6. **Validation** : `horizon_v2` seule, graines 42 1 2 3, adoption 0,5,
   contre `archives/2026-11-30_17-59-16_comparaison_small.csv`. Le
   critère doit tenir dans le même sens (gain de la métrique retenue,
   garde-fous, pas d'`ALERTE LATENCE`). 4 runs, ≈ 5 h 15.

## 5. Hors périmètre

`network.py`, `SimulationConfig` et ses défauts, `horizon.py`,
`fresh_spray.py`, les autres algorithmes, les défauts de la v1.

## 6. Résultats

**Critère du 30 nov. (« +1 point de livraison ») : résultat négatif.**
Plafond de 0,64 à 0,92 point selon la graine, 0,81 en moyenne (§2.2), et
au plus ~0,26 point récupérable sur la graine 1 (§2.3 f). Aucun code
n'avait été écrit.

**Critère du 1er déc. (« latence ou énergie ») : ablation faite, ensemble
retenu `F = {useful_links_only=True}` (H6), qui passe L et E.** Validation
(Task 8) : **validée**, PASS-LE.

Validation (adoption 0,5, graines 42 1 2 3, `horizon_v2` contre
`horizon` v1 de `archives/2026-11-30_17-59-16_comparaison_small.csv`).
Archive : `archives/2026-12-02_23-50-32_comparaison_small.csv` (+ `.json`,
`_resume.csv`, commit 679e296, `dirty` = False). Moyennes sur 4 graines,
recalculées par script depuis les deux CSV :

| Métrique | v1 `horizon` | v2 `horizon_v2` | Écart |
|---|---|---|---|
| Livraison | 98,48 % | 98,96 % | +0,48 point |
| Livrés ≤ 2 min | 23,11 % | 33,27 % | +10,16 points (+10,37 / +10,31 / +9,62 / +10,34 sur 1 / 2 / 3 / 42) |
| Livrés ≤ 10 min | 94,30 % | 97,33 % | +3,04 points |
| Latence moyenne | 242,5 s | 189,9 s | −52,6 s (×0,78) |
| Overhead | 329,07 | 291,81 | ×0,89 |
| Énergie algo (mAh/tél.) | 42,32 | 36,69 | ×0,87 |

Critère « latence ou énergie » : gain de la part ≤ 2 min et de l'énergie
sur chaque graine, garde-fous tenus (livraison, overhead, énergie),
pas d'`ALERTE LATENCE`. Verdict : PASS-LE (`--validation --retained LE`).

Archive : `archives/2026-12-02_14-29-42_sweep_horizon_v2.csv` (+ `.json`,
code `e699957`, `dirty` = False), scénario de réglage, graines 1 à 4,
`scripts/sweep_routing.py --algorithm horizon_v2`, 12 workers, 8 variantes ×
4 graines ; pic mémoire 8,1 Go, aucun OOM. La variante `defaults` (= v1)
reproduit la baseline de §2.2. Chiffres recalculés depuis le CSV ; énergie de
connexion par téléphone = `avg_algo × total_connection / total_algo`.

Chaque variante contre la v1 (écarts appariés par graine, moyenne sur 4) :

| Variante (idées activées) | ≤ 2 min (%) | écart g1 / g2 / g3 / g4 | Énergie algo | dont connexions | Livraison | Overhead | ≤ 10 min (%) | Latence / p95 (s) | `wall_s` (min) | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| aucune (v1) | 30,52 | — | 43,01 | 39,06 | 99,19 | 184,72 | 97,44 | 198 / 442 | 99,9 | — |
| H6 | 45,43 | +11,84 / +17,27 / +13,69 / +16,87 | 31,24 (×0,73) | 27,45 (×0,70) | 99,33 | 154,13 | 98,76 | 149 / 324 | 89,0 | PASS L et E |
| H2 | 26,18 | −4,22 / −4,36 / −5,03 / −3,72 | 42,28 (×0,98) | 40,55 | 98,82 | 168,24 | 95,56 | 225 / 518 | 75,5 | échec livraison |
| H3 | 26,14 | −5,06 / −3,91 / −3,76 / −4,77 | 42,83 (×1,00) | 38,90 | 98,97 | 181,80 | 97,19 | 208 / 450 | 98,1 | échec livraison |
| H2 + H3 | 22,51 | −8,29 / −7,04 / −9,47 / −7,21 | 42,18 (×0,98) | 40,48 | 98,44 | 165,15 | 94,38 | 245 / 565 | 65,4 | échec livraison |
| H2 + H6 | 41,54 | +7,77 / +11,85 / +10,57 / +13,90 | 30,03 (×0,70) | 28,44 | 99,19 | 138,02 | 98,15 | 165 / 382 | 59,9 | PASS L et E |
| H3 + H6 | 38,25 | +4,85 / +8,11 / +7,80 / +10,18 | 31,48 (×0,73) | 27,69 | 99,27 | 152,86 | 98,61 | 163 / 346 | 91,3 | PASS L et E |
| H2 + H3 + H6 | 35,20 | +1,77 / +5,37 / +4,39 / +7,21 | 32,73 (×0,76) | 31,14 | 99,05 | 140,31 | 97,56 | 189 / 445 | 68,2 | PASS L et E |

Retraits (ensemble complet contre ensemble moins une idée, gain de l'idée
dans l'ensemble) : H2 −3,05 points de ≤ 2 min, H3 −6,34, H6 +12,69 (énergie
×0,76 contre ×1,0 sans H6). Les retraits de H2 et H3 ne coûtent ni L ni E ;
celui de H6 coûte L et E. Règle de la Task 5 : seule H6 est candidate (seule
contre la v1 : PASS ; retrait : coûte L et E).

**Retenu : `F = {useful_links_only=True}`** — ≤ 2 min +14,92 points (positif sur
chaque graine), énergie algo ×0,73 (en baisse sur chaque graine), livraison
+0,14 point, overhead ×0,83, p95 ×0,73 ; pas d'`ALERTE LATENCE`. `wall_s` de F :
×0,89. H2 et H3, rejetées (livraison et ≤ 2 min en baisse seules), sont
retirées du code.
