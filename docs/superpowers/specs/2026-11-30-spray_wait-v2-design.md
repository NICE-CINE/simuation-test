# `spray_wait_v2` — design

> **Statut** : design (phase 2 de la mission « algos v2 », 30 nov. 2026),
> branche `feat/algos-v2`, révisé après la baseline v1 et le run de
> diagnostic. **Implémenté et validé le 1er déc. 2026** : seule H1
> (`useful_links_only`) est retenue, H2 et H3 sont retirées du code (§8).
> Plan : `docs/superpowers/plans/2026-11-30-spray_wait-v2.md`.

## Objectif

Relever le taux de livraison de `spray_wait` dans le simulateur actuel
(radio de foule de la PR #51, perte de port de la PR #52) sans dégrader
l'overhead ni l'énergie algo de plus de 20 %. La v2 est une sous-classe,
`SprayAndWaitV2Routing(SprayAndWaitRouting)`, enregistrée sous le nom
`spray_wait_v2` : `spray_wait` reste intact. Chaque idée est un paramètre de
constructeur dont la valeur « désactivée » redonne exactement la v1.

## 1. Scénarios

- **Réglage** (graines 1 2 3 4) : `--size small --duration 3600
  --adoption 0.25 --reply-probability 0.5 --followup-probability 0.3
  --gps-fix-failure 0.1 --random-charge --schedule --churn --set
  'ble.carry_loss_bins=((0.5,0.0),(0.35,5.0),(0.15,10.0))'`. 4 000
  festivaliers dont 1 000 avec l'appli, mobilité `group`, warm-up 2 700 s,
  cooldown 1 800 s (= TTL), radio de foule du CLI (portée 50 m en plein air,
  0,8 dB par corps, fading à mémoire de 20 s). Un run v1 : 25 min (avec ~10
  processus en parallèle ; 28 min seul pour le run de diagnostic), pic RSS
  ≤ 0,6 Go.
- **Validation** (graines 42 1 2 3) : le même avec `--adoption 0.5` (2 000
  téléphones). Baseline v1 de validation
  (`archives/2026-11-30_17-59-16_comparaison_small.csv`) : `spray_wait`
  90,31 ± 1,30 % (g42 90,85 ; g1 90,69 ; g2 89,09 ; g3 90,60), overhead 9,95,
  énergie algo 44,33 mAh/tél. ; 1 h 06 par run, pic RSS < 0,3 Go. La
  graine 42 ne sert jamais au réglage.
- **Perte de port** : activée par `--set ble.carry_loss_bins=...` (50 % en
  main, 35 % en poche à 5 dB, 15 % en sac à 10 dB), **sans changer les
  défauts du code** (`BleConfig.carry_loss_bins` reste une seule classe à
  0 dB). Un run sans ce `--set` n'est pas comparable.

## 2. Diagnostic

### 2.1 Ce que fait la v1

`L = 8` jetons par message, partage binaire dans `on_forward` (le porteur
garde `floor(n/2)`), phase *wait* à 1 jeton : `decide` renvoie `IGNORE` pour
tout contact qui n'est pas la destination (la livraison directe est faite
par le moteur avant `decide`). Ni `on_tick`, ni `select_links`, ni acks
(`uses_delivery_acks = False`) : une copie livrée reste en buffer jusqu'au
TTL (1 800 s) et continue à pulvériser ses jetons restants.

### 2.2 Baseline v1 (scénario de réglage)

Source : `archives/2026-11-30_12-08-26_comparaison_small.csv` (+
`_resume.csv`), code `f3dafcc`, arbre propre, analysée dans
`docs/resultats/2026-11-30-baseline-v1.md`. Moyenne ± IC95 sur les
graines 1 à 4.

| Métrique | `spray_wait` | `tide` | `gossip_a` |
|---|---|---|---|
| Livraison | **91,4 ± 1,1 %** (g1 91,66 ; g2 90,67 ; g3 92,26 ; g4 90,98) | 99,3 % | 99,6 % |
| Livrés ≤ 2 min | 21,6 ± 1,3 % | — | — |
| Livrés ≤ 10 min | 67,1 ± 2,2 % | — | — |
| Latence moy. / p95 | 433 ± 19 s / 1 306 ± 53 s | 166 s / 525 s | 143 s / 347 s |
| Overhead | 10,10 ± 0,11 | 99,2 | 486,1 |
| Énergie algo | **43,21 ± 0,87 mAh/tél.** (la plus haute des 5) | 38,80 | 39,45 |
| Part connexions dans l'énergie algo | 99,8 % | | |
| Réponses livrées | 96,8 ± 0,7 % | 99,5 % | 99,5 % |

Garde-fous de la v2 : overhead ≤ 12,1, énergie algo ≤ 51,9 mAh/tél. Marge
jusqu'à 100 % : 7,7 à 9,3 points selon la graine, donc +1 point est
atteignable.

Rappels plus anciens, non comparables (ancienne radio ou autre site) :
rapport de phase 1 (`docs/resultats/2026-11-30-resultats-tests.md` §2.2,
92,7 ± 0,5 %, 60,1 mAh/tél.) et revue de réalisme
(`docs/revue/2026-11-12-realisme.md` §3.3 et §7 : 7,7 à 8,0 ouvertures de
connexion par téléphone et par minute, le plus haut des algorithmes mesurés).

### 2.3 Run de diagnostic (graine 1)

Script : `/private/tmp/claude-501/-Users-nils-Desktop-IMT-simu/d688bae3-7d71-4a8b-8460-ef8911afc765/scratchpad/diag_spray_wait.py`
(la v1 instrumentée : les hooks observent et appellent le parent). Sortie :
`.../scratchpad/diag_out/diag_spray_wait_s1.json`, 1 674 s. **Son rapport
est identique, au dernier chiffre, à la ligne `spray_wait` graine 1 de la
baseline** (livraison 0,91658, overhead 10,0338, énergie algo
43,4429 mAh/tél., 1 918 messages) : l'instrumentation ne change rien.

**Pourquoi 160 des 1 918 messages spontanés (8,34 points) ne sont pas
livrés :**

| Cause | Messages | Points | Part des pertes |
|---|---|---|---|
| Un porteur et la destination à portée ≥ 13 s de suite (plus que la mise en connexion de 12 s), en moyenne 161 s, et pourtant pas de livraison | **102** | **5,32** | **64 %** |
| Jamais à portée d'un porteur, destination partie ou téléphone mort au TTL | 24 | 1,25 | 15 % |
| Jamais à portée d'un porteur, destination présente | 20 | 1,04 | 12 % |
| À portée, mais jamais 13 s de suite | 14 | 0,73 | 9 % |

Les réponses suivent le même profil (42 non livrées sur 1 354, dont 24
« à portée assez longtemps »). Le nombre moyen de copies vaut 8,0 pour les
livrés comme pour les non livrés : le budget est toujours entièrement
distribué, ce n'est pas lui qui manque.

**Les connexions :**

- 350 188 liens ouverts par `select_links` (3,9 par téléphone et par
  minute) : **92,1 % par un porteur dont toutes les copies attendent**, vers
  un voisin qui n'est pas une destination (322 658), 6,7 % vers une
  destination (23 302), 1,2 % par un porteur en spray (4 228). Les liens en
  attente seule ne transportent rien : `decide` renvoie `IGNORE`.
- 348 013 appels de `select_links` où une destination du porteur était à
  portée **sans être candidate**. Ce compte mélange trois cas : plus de
  place libre chez l'un des deux (6 liens au plus), rappel différé de 300 s,
  et destination **déjà connectée** au porteur (`taken` l'exclut des
  candidats alors que le lien existe). Il borne donc le blocage par le haut.
- 23 302 liens vers une destination. Ils sont comptés sur tout le run,
  cooldown compris, y compris pour les messages créés pendant le cooldown,
  alors que les 3 070 livraisons (spontanés et réponses) ne couvrent que
  les messages mesurés : le rapport (≥ 87 % de liens qui ne livrent rien)
  est surestimé. Il reste qu'une copie sans ack rappelle une destination
  qui a déjà le message.
- Énergie des connexions : 43 353 des 43 443 mAh d'énergie algo (99,8 %).

**Après livraison :** 2 366 des 30 661 transmissions (7,7 %, même
population : tout le run) pulvérisent un message déjà livré, et les copies
restent 42,3 millions de copies-secondes en buffer après leur livraison.
Ces deux compteurs couvrent tout le run, cooldown compris, y compris les
messages créés pendant le cooldown (30 661 transmissions dépassent les
3 272 × 7 = 22 904 possibles pour les seuls messages mesurés). Rapportés aux
seuls messages mesurés (« 0,77 transmission par livraison », « ~90 % du
temps de vie maximal de 47,1 millions de copies-secondes »), ils sont
**surestimés** ; la part exacte n'est pas mesurée. L'ordre de grandeur
reste : une copie livrée passe une grande part de sa vie en buffer.

### 2.4 Lecture

1. **La perte dominante est la rencontre ratée (5,3 points sur 8,3)** : un
   porteur et la destination restent en moyenne 161 s à portée sans
   livraison. L'explication la plus probable est le manque de place de
   connexion : un porteur en attente remplit ses 6 places avec des liens
   inutiles (92 % des ouvertures), qui prennent aussi des places chez ses
   voisins, dont les destinations. Mais le diagnostic ne prouve pas que la
   paire avait un lien prêt pendant ces 161 s : « à portée » est la portée
   moyenne, et le fading à mémoire ou la perte de port peuvent masquer le
   lien. Une part de ces 5,3 points n'est donc pas accessible à H1.
2. **Les copies livrées aggravent le point 1** : sans ack, elles restent
   longtemps en buffer, continuent à ouvrir des liens et rappellent la
   destination qui a déjà le message (chiffres surestimés, voir plus haut).
3. **L'attente aveugle ne coûte que 1,0 à 1,8 point** (destination présente
   jamais croisée, ou croisée trop brièvement) ; 1,25 point est
   irréductible (destination partie).
4. **L'énergie algo est entièrement celle des connexions** (99,8 %) ; c'est
   pourquoi la v1, la plus sobre en air, est la plus chère des 5.

### 2.5 Effet des PR #51 et #52

- **PR #51 (nouvelle radio)** : portée réduite par la foule, fading à
  mémoire, rappel différé de 300 s après une fermeture pour inactivité. Le
  rappel différé déplace les liens inutiles vers d'autres voisins au lieu de
  les supprimer (revue de réalisme, §7), d'où les 348 013 appels où une
  destination à portée n'est pas candidate.
- **PR #52 (perte de port)** : la portée d'une paire dépend des deux pertes
  (jusqu'à 2 × 10 dB). Son effet propre sur la v1 n'est pas mesuré : la
  baseline n'a pas de run sans le `--set`, et la décision n'en a pas
  besoin (même scénario pour la v1 et la v2).

## 3. Hypothèses

Trois idées, chacune un paramètre de `SprayAndWaitV2Routing.__init__`. La
valeur « désactivée » est celle de la v1. Pour le sweep, la v2 porte les
valeurs candidates ; après l'ablation, seules les idées retenues restent
dans le code.

| | Paramètre | Désactivé (v1) | Candidat | Cible (diagnostic) |
|---|---|---|---|---|
| H1 | `useful_links_only: bool` | `False` | `True` | 5,32 points de rencontres ratées, 92 % des ouvertures, énergie |
| H2 | `delivery_acks: bool` | `False` | `True` | copies livrées (~90 % du temps de vie), ≥ 87 % des liens vers une destination, 0,77 transmission par livraison |
| H3 | `focus_min_gain_s: Optional[float]` | `None` | `60.0` (variante 300) | 1,0 à 1,8 point d'attente aveugle, latence |

### H1 — Ne se connecter qu'à qui peut recevoir (`useful_links_only`)

- **Mécanisme** : surcharge de `select_links`. Si aucune copie du porteur n'a
  plus d'un jeton (toutes en attente), seuls les voisins qui sont la
  destination d'un de ses messages restent candidats ; sinon, comportement
  de base (destinations d'abord, puis les plus proches). Liste vide → aucun
  lien ouvert ce tick.
- **Effet attendu** : 92 % des ouvertures disparaissent ; les places de
  connexion se libèrent chez les porteurs comme chez les destinations, donc
  une partie des 102 rencontres ratées (5,32 points) aboutit : celles
  bloquées par les places, pas celles dont le lien était masqué (fading,
  perte de port), que le diagnostic ne sépare pas. Livraison +1 à +4
  points (fourchette large pour cette raison), latence et part ≤ 2 min en
  hausse ; énergie algo divisée par 2 ou plus (99,8 % viennent des
  connexions).
- **Coût radio/énergie** : négatif. Rien de nouveau à facturer.
- **RAM** : aucune.
- **Oracle** : aucun. Le filtre lit le buffer du porteur et l'identifiant des
  voisins, vu dans leurs annonces : exactement ce que
  `RoutingAlgorithm.select_links` lit déjà (« a phone recognizes them in
  their advertisements »). L'ordre par distance (proxy RSSI) est celui de la
  classe de base, inchangé.
- **Interaction** : avec H1, un porteur en attente ne compose plus vers des
  voisins quelconques, et ses voisins en attente non plus : un lien entre
  un porteur en attente et un contact qui n'est pas la destination n'existe
  plus que si l'un des deux est en spray (1,2 % des liens ouverts dans le
  diagnostic). **Sous H1, le gain par retrait de H3 est donc presque nul
  par construction** ; H3 se juge surtout sans H1. Sans H2, les porteurs de messages déjà livrés continuent de
  rappeler la destination.
- **Référence** : propre au projet (revue de réalisme §3.3 et §7, run de
  diagnostic ci-dessus).

### H2 — Acks de livraison (`delivery_acks`)

- **Mécanisme** : `self.uses_delivery_acks = delivery_acks` (attribut
  d'instance lu par le moteur). La destination émet un ack à la livraison ;
  le porteur qui livre l'apprend aussitôt ; les autres l'apprennent par
  connexion (`_exchange_metadata`) et suppriment leur copie
  (`BaseNode.learn_ack`). Avec H1, un porteur de message déjà livré qui
  rappelle la destination reçoit l'ack au premier lien et cesse de composer.
- **Effet attendu** : moins de copies vivantes après livraison, donc moins
  de liens inutiles vers les destinations et de places occupées ; overhead
  en baisse, de moins de 0,77 transmission par livraison (borne haute,
  surestimée, §2.3). Livraison : +0 à +1 point seule, davantage avec H1.
- **Coût radio/énergie** : facturé par le moteur : 210 o par ack sur le lien
  de livraison (renvois, temps d'antenne et canal compris), 210 o par ack
  transmis sur une connexion, et 4 o par identifiant d'`outbox` en plus dans
  les résumés.
- **RAM** : `acked`/`outbox` par nœud, élagués au TTL : négligeable.
- **Oracle** : aucun ; ce sont les acks du moteur, sans ensemble global.
- **Référence** : « vaccin » / anti-paquets : Z. J. Haas, T. Small, *A New
  Networking Model for Biological Applications of Ad Hoc Sensor Networks*,
  IEEE/ACM Transactions on Networking 14(1), 2006.

### H3 — Focus de la dernière copie (`focus_min_gain_s`)

- **Mécanisme** : Spray and Focus. `on_tick` tient, pour chaque nœud, la
  dernière date où chaque autre nœud était à portée (même table que
  `fresh_spray`). En phase d'attente, `decide` renvoie `FORWARD` vers un
  contact qui n'a pas le message et qui a croisé la destination plus
  récemment que le porteur d'au moins `focus_min_gain_s` secondes (porteur
  qui ne l'a jamais croisée : −∞). Dans `on_forward`, une copie à 1 jeton
  est **déplacée** : la copie transmise garde 1 jeton, le porteur retire la
  sienne (seulement dans `on_forward`, donc seulement si la copie est
  arrivée). Les dates ne font qu'avancer : pas de ping-pong. La limite de
  8 sauts du moteur borne les transferts (elle ne bloque jamais la
  livraison).
- **Effet attendu** : les copies en attente glissent vers la destination.
  Plafond du diagnostic : 1,0 à 1,8 point (20 messages jamais croisés,
  14 croisés trop brièvement), plus un effet possible sur la latence (21,6 %
  seulement livrés en ≤ 2 min). **Risque réel d'échouer au seuil de
  1 point** ; gardée parce qu'elle vise la seule perte que H1 et H2 ne
  touchent pas, et que la latence NICE est rapportée.
- **Coût radio/énergie** : une transmission par transfert, dans l'overhead
  (marge : 12,1 − 10,1 = 2,0 transmissions par livraison, plus ce que H2
  rend) : d'où la variante à 300 s. La table du contact est facturée
  une fois par connexion par `connection_table_bytes` =
  `per_destination_table_bytes(peer)` (8 o par destination que le pair
  porte), 0 quand H3 est désactivé.
- **RAM** : au plus N² entrées (N téléphones actifs). Réglage : 1 000
  téléphones, ≤ 10⁶ entrées, ~100 à 150 Mo par processus (pic v1 ≤ 0,6 Go,
  donc ≤ 0,75 Go : 12 workers). Validation : 2 000 téléphones, ≤ 4 × 10⁶
  entrées, ~400 à 600 Mo par processus (pic v1 < 0,3 Go, donc < 1 Go).
  **Sonde RSS avant le sweep.** CPU : une écriture de dict par paire voisine
  et par tick, quelques minutes par run.
- **Oracle** : aucun. « À portée » = annonce entendue, comme pour
  `fresh_spray`, `prophet` et `band_fanout` ; ce que `decide` lit du contact
  est facturé par `connection_table_bytes` ; la date du porteur est sa
  propre mémoire. Le focus ne sert pas dans `select_links` (lire la table
  d'un voisin avant la connexion serait l'oracle signalé pour
  `band_fanout`).
- **Écarts assumés (convention du dépôt, comme `fresh_spray`)** : la table
  du contact est facturée une seule fois par connexion, mais `decide` la lit
  à jour à chaque tick tant que la connexion dure ; et `on_tick` compte
  « à portée » toute paire dans la portée mutuelle, sans perte d'annonce
  (fading, perte de port), donc un peu plus de rencontres qu'un téléphone
  n'en entendrait.
- **Référence** : T. Spyropoulos, K. Psounis, C. S. Raghavendra, *Spray and
  Focus: Efficient Mobility-Assisted Routing for Heterogeneous and
  Correlated Mobility*, IEEE PerCom Workshops, 2007 ; H. Dubois-Ferrière,
  M. Grossglauser, M. Vetterli, *Age Matters: Efficient Route Discovery in
  Mobile Ad Hoc Networks Using Encounter Ages*, ACM MobiHoc, 2003 (FRESH).

## 4. Idées écartées

- **Réinjection par la source (ancienne H4, `reinjection_s`)** : retirée
  après le diagnostic. Elle vise la même perte que H3 (1,0 à 1,8 point au
  plus), et ce n'est pas le nombre de copies qui manque (8,0 en moyenne pour
  les non livrés aussi). Elle aurait coûté jusqu'à 3 copies de plus pour
  chaque message sans ack à 600 s, alors que l'overhead n'a que 2
  transmissions de marge.
- **Retoucher `initial_copies` (4/16/32, sweep du 22 nov.)** : le budget est
  toujours entièrement distribué et 64 % des pertes ont eu une copie à côté
  de la destination : plus de copies ne vise pas la bonne perte. En plus, la
  factory du registre passe `--spray-initial-copies` (8) à `spray_wait_v2`,
  donc un autre défaut de constructeur serait ignoré par `main.py` et
  `compare_algorithms.py`. Le repère `initial_copies=16` est retiré du
  sweep.
- **Budget de copies selon la densité** : `dasfv` et `tide` le font ; `dasfv`
  livre autant que `spray_wait` (91,8 %).
- **Libérer une place pour une destination à portée** (fermer un lien
  inutile) : demande de toucher `network.py`, hors périmètre ; H1 supprime
  ces liens en amont.
- **Îlots, choix d'éviction, bornes** : demandent la liste des voisins du
  contact (à facturer), la v1 n'a aucune éviction, et les scénarios n'ont
  pas de bornes.

## 5. Critères de décision et méthode

- Métrique principale : `delivery_ratio`. Garde-fous : `overhead` et
  `avg_algo_energy_consumed_mah` ≤ +20 % par rapport à la v1 sur le même
  scénario (≤ 12,1 et ≤ 51,9 mAh/tél. d'après la baseline).
- Une règle est retenue si le gain moyen dépasse **1 point** de livraison
  **et** que le gain est positif sur **chaque** graine de réglage (1 à 4).
  La graine 42 ne sert qu'à la validation finale.
- Rapporter aussi `delivered_within_120s_ratio` (≤ 2 min, parfait ; v1
  21,6 %) et `delivered_within_600s_ratio` (≤ 10 min, acceptable ; v1
  67,1 %).
- **Ablation** : un seul sweep `scripts/sweep_routing.py` sur `spray_wait_v2`
  (9 variantes × 4 graines = 36 runs) : les 8 combinaisons de H1, H2 et
  H3 à 60 s (plan factoriel complet : v1, chaque idée seule, chaque paire,
  toutes), plus toutes avec H3 à 300 s. La ligne v1 doit redonner, graine
  par graine, la baseline v1 (contrôle de déterminisme). Le gain d'une idée
  est mesuré **par retrait** (combinaison − combinaison sans elle, graine
  par graine) ; après chaque rejet, le gain des idées restantes est
  recalculé dans la combinaison restante, jusqu'à stabilité. La
  combinaison finale doit aussi battre la v1 (> 1 point en moyenne, > 0 sur
  chaque graine) et respecter les garde-fous.
- Une idée rejetée est **retirée du code** (paramètre, branches, tests), pas
  laissée désactivée. Les idées retenues deviennent les défauts de
  `SprayAndWaitV2Routing`, sans toucher `SprayAndWaitRouting`.
- Si l'ensemble retenu n'est pas une ligne du sweep, un run de confirmation
  (v2 finale contre v1, graines 1 à 4) vérifie la règle et les garde-fous.
- La validation compare `spray_wait_v2` à la baseline v1 de validation
  (`archives/2026-11-30_17-59-16_comparaison_small.csv`, mêmes graines 42 1
  2 3, même commande) : seuls les 4 runs de la v2 sont à lancer. Garde-fous
  de validation : overhead ≤ 11,94, énergie algo ≤ 53,2 mAh/tél. On
  rapporte moyenne ± IC95 et l'écart apparié graine par graine (graine 42
  mise en avant). La décision est prise au réglage : si l'écart moyen de
  validation est négatif, le résultat est rapporté « non confirmé en
  validation », sans retoucher le code.

## 6. Risques et points à trancher

- **H2 et H3 peuvent échouer au seuil de 1 point par retrait** : H2 parce
  qu'une bonne part de son effet passe par H1 et se mesure peut-être mieux
  sur l'énergie, H3 parce que son plafond est de 1,0 à 1,8 point et que
  son gain par retrait sous H1 est presque nul par construction. La règle
  s'applique telle quelle ; si une idée rejetée baisse l'énergie algo de
  plus de 20 %, l'orchestrateur le signale à l'utilisateur.
- **Overhead de H3** : 2 transmissions de marge par livraison. Sur le petit
  run des tests, H3 seule fait +64 % d'overhead et toutes les idées +17 %
  (relecture du 30 nov.) ; la variante à 300 s le borne.
- **RAM de H3** : sonde avant le sweep et avant la validation.

## 7. Hors périmètre

`network.py`, `SimulationConfig` et ses défauts (la perte de port reste un
`--set`), les autres algorithmes, `SprayAndWaitRouting` et ses défauts, les
scripts de sweep.

## 8. Résultats (1er déc. 2026)

Décision et chiffres complets : `docs/algorithmes/specs/SPRAY-WAIT-V2.md` et
`docs/resultats/2026-12-01-optimisation-v2.md` (§4.2, §5.2, §6 b).

- Sweep d'ablation `archives/2026-12-01_13-50-43_sweep_spray_wait_v2.csv`
  (commit `efd46c4`) : la variante v1 redonne la baseline graine par graine.
- **H1 retenue** : 95,95 % contre 91,39 % (+4,56 points, positif sur chaque
  graine), overhead ×0,92, énergie algo ×0,26.
- **H2 rejetée** : retirée de H1 + H2 + H3, elle fait −0,33 point ; elle
  baisse pourtant l'énergie algo de 32 % ajoutée à H1, sans gain de livraison.
- **H3 rejetée** sur le garde-fou : H1 + H3 livre 98,76 % mais l'overhead
  passe à ×5,60 (×2,06 encore à 300 s).
- Validation (adoption 0,5, graines 42 1 2 3,
  `archives/2026-12-01_16-30-50_comparaison_small.csv`) : 95,79 % contre
  90,31 %, +5,48 ± 0,98 point, positif sur les quatre graines.
- Limite : le gain repose sur la découverte parfaite des voisins par le
  simulateur (borne haute, voir `docs/algorithmes/spray_wait_v2.md`).
