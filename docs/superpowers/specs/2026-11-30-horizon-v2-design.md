# HORIZON v2 — design

> **Statut** : spec de la phase 2 de la mission « v2 de 5 algorithmes »
> (30 nov. 2026), branche `feat/algos-v2`. Aucun code n'est encore écrit ;
> le plan d'implémentation est
> `docs/superpowers/plans/2026-11-30-horizon-v2.md`. Les chiffres marqués
> `[À CHIFFRER : baseline]` attendent la baseline v1 en cours sur la VM
> (scénario de réglage, graines 1 à 4) ; ceux marqués
> `[À CHIFFRER : diag]` attendent le run instrumenté du §2.4.

## Objectif

Une v2 de `horizon`, `horizon_v2`, qui livre plus que la v1 sur le scénario
de réglage, sans dépasser ses garde-fous d'overhead et d'énergie, et sans
être plus lente à simuler : `horizon` est déjà le plus lent des cinq
algorithmes de la mission (≈ 1 h 30 par run de réglage, 4 h ou plus en
validation).

`horizon_v2` est une sous-classe de `HorizonRouting`
(`src/festival_ble_sim/routing/horizon_v2.py`), enregistrée sous son propre
nom dans `routing/registry.py`. `horizon.py` et `fresh_spray.py` ne
changent pas. Chaque idée est un paramètre du constructeur ; désactivées,
elles redonnent la v1 au message près (test d'équivalence).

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

### 2.2 Ce que disent les anciens résultats (ancienne radio, à titre indicatif)

Rapport de phase 1 (`docs/resultats/2026-11-30-resultats-tests.md`, fusion
du 28 oct., 4 000 téléphones, 12 600 s, 5 graines, avant les PR #51 et
#52 : chiffres **non comparables** aux nouveaux, utiles pour le diagnostic) :

| | `horizon` | `spray_wait` | `gossip_a` |
|---|---|---|---|
| Livraison | 91,8 ± 0,5 % | 92,7 ± 0,5 % | 98,8 ± 0,1 % |
| Latence moyenne / p95 | 449 s / 1 062 s | 365 s / 1 152 s | 120 s / 295 s |
| Sauts | 3,69 | 2,35 | 3,25 |
| Overhead | 474 | 8,8 | 440 |
| Évictions de tampon | 1 780 069 | 0 | 2 412 |
| Réceptions de diffusion perdues | 215 048 899 | 0 | 0 |
| Borne basse de la part livrée en ≤ 10 min | 23,2 % | 36,4 % | 93,8 % |

Trois signaux : la latence moyenne la plus haute des sept premiers malgré
un gradient censé la réduire ; 215 millions de réceptions de vecteurs
perdues par run (15 901 par message livré) ; près de 1,8 million
d'évictions de tampon par run.

### 2.3 Mécanismes (lecture du code, calculs sur le scénario de réglage)

**(a) Les annonces mangent le budget d'antenne des données.** Une annonce
est plafonnée à `max_announce_bytes // 9` = 183 entrées (1 647 o), envoyée
toutes les 5 s par chaque nœud. Dans `network._send_control_broadcast`,
chaque récepteur à portée paie la taille de l'annonce sur son budget de
31 000 o par tick **avant** le tirage de perte (une annonce perdue coûte
quand même son temps d'antenne), et la réception est sautée (sans
compter de perte) quand le budget restant ne suffit plus. Un nœud à `n`
voisins reçoit `n × 1 647 / 5` = `n × 329` o/s de vecteurs : dès
`n ≥ 94` voisins, les annonces seules dépassent le budget radio. La revue
de réalisme (§3.1, preset `small`, 30 % d'adoption) donne 139 voisins
en moyenne à 15 m de portée et 329 à 30 m, soit ~115 à ~275 à 25 %.
Dans la foule, le budget est donc épuisé une bonne partie des ticks, et
les données (1 000 à 3 800 o par message) attendent le tick suivant
(« stays queued, retried next tick »). C'est cohérent avec la latence
élevée de la v1. `[À CHIFFRER : diag]` part du temps d'antenne prise par
la réception des annonces (`announce_rx_share_of_airtime`), réceptions
sautées faute de budget, histogramme du nombre de voisins entendus.

**(b) Les canaux d'annonce saturent.** Chaque nœud émet 329 o/s, soit
1,06 % de son budget. La charge entendue sur les 3 canaux d'annonce vaut
`n × 1,06 %` : à 115 voisins, la probabilité de collision d'une réception
vaut `1 − exp(−1,22 / 3)` ≈ 33 %, avant le signal faible, le fading
(σ, corrélé sur 20 s) et la perte de port. C'est l'ordre de grandeur des
« ~1/3 de réception par lien » déjà mesurés (spec `HORIZON.md`, §3) et des
215 millions de pertes de la phase 1.

**(c) Le champ est tronqué à 1 ou 2 sauts, et biaisé contre les grands
identifiants.** Avec plus de 183 destinations à 2 sauts, le plafond coupe
le vecteur au premier ou au deuxième saut. La troncature trie sur
`(sauts, identifiant)` : à saut égal, les plus petits identifiants passent
et les grands ne sont jamais annoncés au-delà du premier saut. Une
destination à grand identifiant n'a alors de champ qu'à 1 saut, et le
tirage ne l'aide presque jamais. `[À CHIFFRER : diag]` histogrammes
d'entrées et de profondeur des vecteurs, part des annonces tronquées, part
des porteurs dont le champ ignore une destination pourtant à 2 à 5 sauts
réels (`field_vs_truth`).

**(d) Le tirage attend un lien précis.** `decide` ne pousse une copie
qu'au **meilleur** prochain saut (distance minimale, puis le plus proche) ;
tout autre contact reçoit `IGNORE`, même s'il est lui aussi plus près du
destinataire. Or `decide` n'est appelé que sur les liaisons prêtes : un
prochain saut sans liaison doit attendre une place libre (6 au plus, sur
les deux bouts), puis 12 s d'établissement (`connection_setup_s`), et il
peut changer entre-temps. Pendant ce temps, la copie n'avance pas.
`[À CHIFFRER : diag]` `pull_forward`, `pull_wait`, et
`pull_wait_contact_also_progress` (attentes où le contact connecté était
lui aussi plus près).

**(e) La réserve de sauts dépasse la profondeur réelle du champ.** Hors
tirage, une copie à `hops ≥ ttl_hops − horizon_hops` = 8 − 5 = 3 ne se
réplique plus. Si le champ ne porte qu'à 1 ou 2 sauts (point c), ces
5 sauts réservés ne servent jamais en entier, et une copie à 3 sauts
attend que le destinataire passe à 1 ou 2 sauts. `[À CHIFFRER : diag]`
`reserve_ignore` et `reserve_ignore_fresh_spray_would_forward`, profondeur
des vecteurs.

**(f) Évictions.** La réplique « a vu la destination » de `fresh_spray`
(fenêtre de 1 200 s) touche presque tout le monde dans une foule où chacun
« rencontre » des centaines de voisins (revue de réalisme, §4.7) : les
tampons de 100 messages débordent, et l'éviction FIFO jette la copie la
plus ancienne, qui peut être la copie unique d'un message tiré (le
porteur supprime la sienne au tirage) ou celle de la source.
`[À CHIFFRER : baseline]` `buffer_eviction_count` ;
`[À CHIFFRER : diag]` évictions de messages propres et de copies à
plusieurs jetons, sort des messages non livrés (copies disparues avant le
TTL, ou vivantes jusqu'au TTL ; destinataire parti, mort, ou présent).

**(g) Coût de calcul.** Toutes les 5 s, chaque nœud reconstruit son
vecteur en parcourant le dernier vecteur de chacun de ses voisins
(`n × 183` entrées) et trie le résultat ; le moteur tire ensuite une perte
par récepteur. À 1 000 téléphones et ~115 voisins : ~200 annonces par
tick, ~4 millions d'entrées parcourues et ~23 000 tirages de perte par
tick, sur 5 400 ticks. Ordre de grandeur : plus de la moitié du temps du
run. `[À CHIFFRER : diag]` secondes passées dans chaque hook de
l'algorithme (`cpu_s_in_algorithm_hooks`) contre `wall_s`.

### 2.4 Run de diagnostic demandé

Script : `/private/tmp/claude-501/-Users-nils-Desktop-IMT-simu/d688bae3-7d71-4a8b-8460-ef8911afc765/scratchpad/diag_horizon.py`
(hors dépôt, non lancé). Sous-classe `HorizonRouting` en lecture seule
(aucun tirage aléatoire, aucun état écrit dans les messages ni les nœuds) :
le run est celui de `horizon` à la même graine. Il écrit un JSON avec le
rapport, `stats`, les compteurs des points (a) à (g) et le sort des
messages non livrés. Configuration construite comme
`scripts/sweep_routing.py` (`compare_algorithms.build_config` +
`run_config_kwargs`, `presets.mobility_factory` : les deux pièges de
`CLAUDE.md` sont évités). Commande (VM, racine du dépôt, venv actif, dans
tmux, un seul processus, ~0,6 Go) :

```bash
python /chemin/vers/diag_horizon.py --seed 1 --size small --duration 3600 \
    --adoption 0.25 --reply-probability 0.5 --followup-probability 0.3 \
    --gps-fix-failure 0.1 --random-charge --schedule --churn \
    --set 'ble.carry_loss_bins=((0.5,0.0),(0.35,5.0),(0.15,10.0))' \
    --out diag_horizon_seed1.json
```

Graine 1 : une graine de réglage, jamais la 42. Ce run sert au diagnostic,
pas à une décision ; il n'est pas archivé dans `archives/` (le script
n'est pas commité).

## 3. Hypothèses

Cinq idées, chacune derrière un paramètre de `HorizonV2Routing.__init__`
dont la valeur v1 la désactive. Aucune ne touche `network.py`,
`SimulationConfig`, `horizon.py` ou `fresh_spray.py`.

### H1 — Tirage vers tout lien prêt qui progresse (`pull_any_progress`, v1 : `False`)

- **Mécanisme.** Quand le porteur a un prochain saut de tirage mais que le
  contact n'est pas ce meilleur saut, la copie lui est quand même tirée si
  le dernier vecteur reçu de ce contact (dans `entry_ttl_s`) le place
  strictement plus près du destinataire que le porteur, et si le TTL de
  sauts permet encore d'arriver (`hops + dist_contact ≤ ttl_hops`). Même
  `on_forward` que le tirage v1 (les jetons suivent, le porteur supprime
  sa copie, une borne garde la sienne). `select_links` ne change pas : le
  meilleur saut garde sa priorité pour les nouvelles liaisons.
- **Effet attendu.** Une copie avance sur les liaisons déjà ouvertes au
  lieu d'attendre 12 s une liaison vers un voisin précis (point d).
  Latence plus basse, plus de copies livrées avant le TTL ; la distance
  strictement décroissante empêche les boucles, bornées de toute façon par
  le TTL de sauts.
- **Coût radio/énergie.** Aucun octet de plus. Un tirage reste un envoi de
  données sur une liaison, facturé par le moteur (temps d'antenne,
  renvois, énergie tx/rx). Le nombre d'envois peut même baisser (moins de
  copies bloquées qui finissent répliquées).
- **RAM.** Aucune. **CPU.** Une lecture de dictionnaire par appel de
  `decide` concerné : négligeable.
- **Oracle.** Aucun : la décision lit le vecteur reçu du contact
  (`_heard[porteur][contact]`), la table du porteur et l'en-tête du
  message, exactement ce que la v1 lit déjà pour le meilleur saut.
- **Références.** Transmission à « tout voisin de coût inférieur » :
  F. Ye, G. Zhong, S. Lu, L. Zhang, *GRAdient Broadcast: A Robust Data
  Delivery Protocol for Large Scale Sensor Networks*, Wireless Networks
  11(3), 2005 ; routage opportuniste : S. Biswas, R. Morris, *ExOR:
  Opportunistic Multi-Hop Routing for Wireless Networks*, SIGCOMM 2005.

### H2 — Période d'annonce adaptée à la densité (`announce_load_share`, v1 : `None`)

- **Mécanisme.** Chaque nœud allonge sa période pour que ses annonces
  prennent au plus une part `s` du temps d'antenne de ses voisins :
  `période = max(announce_period_s, n × taille / (s × débit))`, où `n` est
  le nombre de voisins dont il a reçu un vecteur encore retenu, `taille`
  celle de l'annonce qu'il va émettre et `débit` le
  `transfer_rate_bytes_per_s` du run (`on_ble_config`). Si chaque nœud
  d'une zone fait de même, un récepteur à `n` voisins reçoit
  `Σ s × débit / n ≈ s × débit` : la part des annonces dans son budget
  vaut `s` quelle que soit la densité. L'annonce porte sa période dans un
  en-tête de 2 octets, et le récepteur retient le vecteur
  `entry_ttl_s / announce_period_s` (= 3) périodes de cet émetteur au lieu
  de 15 s fixes. Valeur de départ du balayage : `s = 0,1` ; en foule
  (`n` ≈ 115, 1 649 o), période ≈ 61 s et rétention ≈ 3 min.
- **Effet attendu.** Le budget d'antenne revient aux données (point a), la
  charge des canaux d'annonce tombe à `s` (collision ≈ 3 % au lieu de
  ~33 %, point b) : moins d'attente des données, des annonces qui
  arrivent. Risque : un champ plus ancien (la foule bouge peu : 84 % des
  paires à 30 m encore à portée après 100 s, revue §3.2) ; le prochain
  saut reste choisi parmi les voisins du tick, donc un vecteur ancien ne
  peut au pire que mal orienter un tirage, borné par le TTL de sauts.
  Témoin sans code, au balayage B si H2 passe :
  `announce_period_s=30.0;entry_ttl_s=90.0` (période fixe plus longue),
  pour savoir si l'adaptation sert à quelque chose.
- **Coût radio/énergie.** +2 octets par annonce, facturés comme le reste
  de l'annonce (`control_broadcasts` → temps d'antenne, charge du canal
  d'annonce, énergie tx/rx du moteur). En foule, environ 10 fois moins
  d'octets d'annonce émis et reçus : l'énergie algo ne peut que baisser
  de ce côté.
- **RAM.** Un flottant par nœud (`_periods`) ; les vecteurs retenus plus
  longtemps sont des objets déjà alloués (au plus deux par émetteur) :
  négligeable. **CPU.** Gain attendu le plus fort de la v2 : reconstructions
  et tirages de perte divisés par le rapport des périodes (~10 en foule),
  soit l'essentiel du point (g).
- **Oracle.** Aucun : `n` compte les vecteurs que le nœud a reçus, pas la
  liste de voisins du moteur ; le débit nominal de sa propre radio est une
  constante connue du téléphone ; la période d'un émetteur arrive dans son
  annonce, facturée.
- **Références.** P. Levis, N. Patel, D. Culler, S. Shenker, *Trickle: A
  Self-Regulating Algorithm for Code Propagation and Maintenance in
  Wireless Sensor Networks*, NSDI 2004 (RFC 6206) ; ETSI TS 102 687,
  *Decentralized Congestion Control* (fréquence de balise réglée sur la
  charge du canal).

### H3 — Troncature équitable du vecteur (`fair_truncation`, v1 : `False`)

- **Mécanisme.** Quand le vecteur dépasse le plafond, les entrées restent
  triées d'abord par nombre de sauts, mais l'égalité se départage par un
  hachage entier fixe de `(destination, émetteur)` au lieu de
  l'identifiant. Chaque émetteur garde un sous-ensemble différent et
  stable des destinations à `k` sauts.
- **Effet attendu.** Plus de destination « invisible » au-delà du premier
  saut (point c) : une destination à 2 sauts est annoncée par au moins un
  des voisins communs avec une probabilité `1 − (1 − f)^c` (`f` part
  gardée, `c` voisins communs) au lieu de 0 ou 1 selon son identifiant.
  Plus de tirages, latence plus basse pour les grands identifiants.
- **Coût radio/énergie.** Aucun : même taille d'annonce. **RAM.** Aucune.
  **CPU.** Même tri, clé un peu plus chère : négligeable.
- **Oracle.** Aucun : clé calculée à partir de la table du nœud et de son
  propre identifiant.
- **Références.** Propre au projet (échantillonnage déterministe par
  hachage).

### H4 — Éviction qui protège les copies uniques (`keep_precious_on_eviction`, v1 : `False`)

- **Mécanisme.** `choose_eviction` évince, dans l'ordre FIFO, la première
  copie qui n'est ni un message du nœud lui-même (`src_id`), ni une copie
  à plusieurs jetons, ni une copie arrivée par tirage (marquée
  `routing_state["pulled"]` dans `on_forward`, retirée des copies
  répliquées à partir d'elle). S'il n'y en a pas, FIFO de la v1.
- **Effet attendu.** Les répliques à 1 jeton « a vu la destination »,
  présentes en de nombreux exemplaires, partent avant la copie unique d'un
  tirage ou celle de la source (point f). Gain seulement si le diagnostic
  montre des messages perdus par éviction (`copies_gone_before_ttl` avec
  destinataire présent).
- **Coût radio/énergie.** Aucun octet : le marqueur voyage avec la copie
  comme les jetons (un bit de l'en-tête applicatif). **RAM.** Une clé de
  plus dans `routing_state` des copies tirées : négligeable. **CPU.** Un
  parcours du tampon (100 copies) par éviction.
- **Oracle.** Aucun : seulement le tampon du nœud.
- **Références.** A. Krifa, C. Barakat, T. Spyropoulos, *Optimal Buffer
  Management Policies for Delay Tolerant Networks*, IEEE SECON 2008 ;
  A. Lindgren, K. S. Phanse, *Evaluation of Queueing Policies and
  Forwarding Strategies for Routing in Intermittently Connected Networks*,
  COMSWARE 2006.

### H5 — Réserve de sauts découplée du rayon du champ (`reserve_hops`, v1 : `None` = `horizon_hops`)

- **Mécanisme.** Hors tirage, une copie ne se réplique plus à partir de
  `hops ≥ ttl_hops − reserve_hops` au lieu de `ttl_hops − horizon_hops`.
  Le rayon du champ (`horizon_hops`) et la réserve deviennent deux
  réglages. Valeur du balayage : 3 (spray jusqu'au saut 5 au lieu de 3).
- **Effet attendu.** Si le champ ne porte qu'à 1 ou 2 sauts (point e), les
  copies vont plus loin en DTN avant d'attendre ; plus de livraisons pour
  les destinataires hors champ. Risque : plus de copies, donc plus
  d'overhead et d'évictions (garde-fou de +20 %).
- **Coût radio/énergie.** Plus d'envois de données, facturés par le moteur
  comme tout envoi. **RAM.** Aucune (les tampons sont plafonnés à 100).
  **CPU.** Plus de copies, donc plus d'appels à `decide` : la seule idée
  qui peut ralentir le run (voir le critère de temps, §1).
- **Oracle.** Aucun.
- **Références.** Propre au projet ; l'idée d'une phase MANET bornée et
  d'une phase DTN distincte vient de J. Whitbeck, V. Conan, *HYMAD*,
  Computer Communications 33(13), 2010.

### Hors hypothèses

- **Tie-break physique du prochain saut.** `_next_hop` (v1) départage les
  voisins à distance égale par la distance réelle (`node.position`). La v2
  l'hérite sans le changer ; c'est l'équivalent d'un RSSI, que le
  téléphone mesure sur l'annonce reçue. H1 réduit plutôt la dépendance à
  ce choix.
- **Fenêtre « a vu la destination »** (`met_dst_window_s`, paramètre de
  `fresh_spray`). Elle pèse sur le point (f), mais c'est un réglage de la
  classe parente ; on ne le balaye que si le diagnostic montre que les
  évictions dominent les pertes et que H4 ne suffit pas.

## 4. Méthode

1. Implémenter les cinq idées, désactivées par défaut (`HorizonV2Routing()`
   = v1), chacune avec son test unitaire, plus le test d'équivalence v1.
2. **Balayage A** (un facteur à la fois) : `""` (= v1) et chaque idée
   seule, graines 1 à 4, scénario de réglage.
3. **Balayage B** (combinaison et ablation) : l'ensemble `R` des idées qui
   passent, `R` moins chacune, et si H2 passe, deux autres valeurs de `s`
   et le témoin de période fixe.
4. Les idées rejetées sont **retirées du code** ; les retenues deviennent
   les défauts de `HorizonV2Routing`.
5. Validation : `horizon` contre `horizon_v2`, graines 42 1 2 3, adoption
   0,5.

Détail des commandes, du budget de calcul et des règles de décision : le
plan.

## 5. Hors périmètre

`network.py`, `SimulationConfig` et ses défauts, `horizon.py`,
`fresh_spray.py`, les autres algorithmes, les défauts de la v1.

## 6. Résultats

À remplir après les balayages (moyennes, écarts appariés par graine,
parts NICE, `wall_s`), avec le nom des archives.
