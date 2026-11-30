# `spray_wait_v2` — design

> **Statut** : design (phase 2 de la mission « algos v2 », 30 nov. 2026),
> branche `feat/algos-v2`. Rien n'est encore implémenté. Plan :
> `docs/superpowers/plans/2026-11-30-spray_wait-v2.md`. Les chiffres de la
> baseline v1 sur le scénario de réglage (graines 1 à 4) sont en cours sur la
> VM : les endroits qui les attendent sont marqués `[À CHIFFRER : baseline]`.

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
  processus en parallèle), pic RSS ≤ 0,6 Go.
- **Validation** (graines 42 1 2 3) : le même avec `--adoption 0.5` (2 000
  téléphones). La graine 42 ne sert jamais au réglage.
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

### 2.2 Chiffres disponibles

| Source | Conditions | Livraison | Latence moy. | Énergie algo | Autres |
|---|---|---|---|---|---|
| Rapport de phase 1 (`docs/resultats/2026-11-30-resultats-tests.md` §2.2) | ancienne radio (avant PR #51), 4 000 tél., 12 600 s, 5 graines | 92,7 ± 0,5 % (rang 5/17) | 365 s, p95 1 152 s | 60,1 mAh/tél. | overhead 8,8 ; 35 ko par message livré ; 2,35 sauts ; 0 éviction ; réponses 96,0 % ; part ≤ 10 min ≥ 36,4 % (borne) |
| Revue de réalisme (`docs/revue/2026-11-12-realisme.md` §3.3 et §7) | nouveau moteur, `small`, 400 tél., 1 graine | 92,0 à 97,1 % (`tide`, `fresh_spray`, `epidemic` : 100 %) | 295 à 399 s (`tide` 114 à 215 s) | 15,6 à 16,0 mAh/tél., **99,8 à 99,9 % en connexions** | **7,7 à 8,0 ouvertures de connexion par téléphone et par minute**, le plus haut des quatre (`fresh_spray` 5,1 à 5,9 ; `tide` 4,9 à 5,6 ; `epidemic` 2,7 à 3,0) |
| Mesure de phase 0 (non archivée) | scénario de réglage, graine 1 | 91,7 % (`tide` 99,3 ; `gossip_a` 99,6 ; `dasfv` 91,4) | `[À CHIFFRER : baseline]` | `[À CHIFFRER : baseline]` | — |
| Baseline v1 | scénario de réglage, graines 1 à 4 | `[À CHIFFRER : baseline]` | `[À CHIFFRER : baseline]` | `[À CHIFFRER : baseline]` | `delivered_within_120s_ratio`, `delivered_within_600s_ratio`, overhead : `[À CHIFFRER : baseline]` |

Les chiffres de la phase 1 viennent de l'ancienne radio (portée fixe de
30 m, fading indépendant par tick, rappel immédiat) : ils ne se comparent pas
aux nouveaux, mais ils situent l'algorithme (sobre sur l'air, lent, dominé
par `gossip_a` sur la livraison comme sur l'énergie algo).

### 2.3 Où la v1 perd des messages

Sur la graine 1 du scénario de réglage, `gossip_a` livre 99,6 % des
messages : la part des pertes inévitables (destination partie ou téléphone
mort avant toute rencontre) est donc d'au plus 0,4 point. Les 8,3 points
que perd `spray_wait` sont presque tous des pertes de routage, de trois
sortes :

1. **Attente aveugle.** Après trois partages, les 8 copies sont toutes à
   1 jeton, près de la source (mobilité de groupe : elles partent avec les
   amis et voisins de la source). La livraison ne dépend plus que du hasard
   qui amènera un porteur près de la destination dans les 1 800 s. Aucune
   copie ne se rapproche de la destination, aucune n'est relancée si elle
   part du mauvais côté du site. C'est ce que corrigent `tide` (îlots,
   jetons pondérés, réinjection par la source : +7,6 points sur la graine 1)
   et Spray and Focus dans la littérature.
2. **Rencontre ratée.** Un porteur passe près de la destination mais la
   connexion ne s'établit pas à temps : il faut 12 s de mise en connexion
   (`connection_setup_s`), une place libre parmi les 6 liens
   (`max_concurrent_links`) **aux deux bouts**, et un lien qui ne soit pas
   masqué (fading à mémoire de 20 s, perte de port jusqu'à 2 × 10 dB qui
   réduit la portée de la paire). Le point aggravant est propre à la v1 :
   *un téléphone qui porte un message remplit ses six places en permanence*
   (revue de réalisme, §7). Toutes ses copies étant en attente, ces liens
   ne servent à rien (`decide` renvoie `IGNORE`), mais ils occupent aussi
   les places de ses voisins, dont la destination. Quand le porteur utile
   arrive, la destination n'a souvent plus de place avant la fermeture d'un
   lien inactif (30 s).
3. **Copies après livraison.** Sans acks, une copie livrée continue à
   pulvériser ses jetons restants et à ouvrir des liens jusqu'au TTL. Elle
   ne fait pas perdre de message directement, mais elle consomme de l'air et
   des places de connexion.

La répartition entre (1) et (2) n'est pas connue : c'est l'objet du run de
diagnostic (§2.6). `[À CHIFFRER : diagnostic]`

### 2.4 Où la v1 perd de l'énergie

L'énergie algo de `spray_wait` vient à 99,8 % des connexions (revue de
réalisme). Chaque ouverture facture 12 s d'annonce + scan aux deux bouts
(`connection_setup_mah`), plus 3 mA par lien tenu au-delà du premier. La v1
ouvre 7,7 à 8,0 liens par téléphone et par minute alors qu'elle émet le
moins d'octets : la quasi-totalité de ces liens relient un porteur en phase
d'attente à un voisin qui n'est pas la destination. C'est pourquoi la v1,
42,9 fois plus sobre en octets que `gossip_a`, dépense plus d'énergie algo
que lui (rapport de phase 1, §2.2).

### 2.5 Effet des PR #51 et #52

- **PR #51 (nouvelle radio)** : portée réduite par la foule, fading à
  mémoire (un lien masqué le reste une vingtaine de secondes), rappel
  différé de 300 s après une fermeture pour inactivité. Pour la v1, les
  rencontres utiles sont plus courtes et plus rares (point 2 ci-dessus),
  et le rappel différé pousse ses liens inutiles vers d'autres voisins au
  lieu de les supprimer (7,7 → 7,8 ouvertures par minute, revue §7).
- **PR #52 (perte de port)** : la moitié des téléphones perdent 5 ou 10 dB.
  La portée d'une paire dépend des deux pertes : une paire poche + sac perd
  15 dB. La v1 est sensible à cette perte, car sa livraison repose sur une
  seule rencontre porteur-destination par copie, sans autre chemin.
  `[À CHIFFRER : baseline]` (écart v1 avec/sans le `--set`, s'il est mesuré).

### 2.6 Run de diagnostic demandé

Script hors dépôt : `/private/tmp/claude-501/-Users-nils-Desktop-IMT-simu/d688bae3-7d71-4a8b-8460-ef8911afc765/scratchpad/diag_spray_wait.py`.
C'est la v1 instrumentée : les hooks observent seulement et appellent le
parent, donc le comportement est celui de `spray_wait`. Il mesure :

- pour chaque message non livré : destination inactive dès la création ;
  jamais à portée d'un porteur (et destination partie ou non au TTL) ;
  à portée, mais jamais plus de 12 s de suite (moins que la mise en
  connexion) ; à portée assez longtemps, mais ratée (places, fading,
  air) ;
- le nombre moyen de copies des messages livrés et non livrés ;
- les liens ouverts par `select_links`, classés en : vers une destination,
  porteur en phase spray, porteur en attente seulement (ceux que H1
  supprime), et leur nombre par téléphone et par minute ; le nombre
  d'appels où une destination était à portée sans être candidate (places
  pleines ou rappel différé) ;
- les transmissions faites après la livraison et les copies-secondes gardées
  après la livraison (ce que H2 supprime).

Commande (VM, racine du dépôt, venv actif, ~30 min, < 1 Go) :

```bash
python /chemin/vers/diag_spray_wait.py --seed 1 --size small --duration 3600 \
    --adoption 0.25 --reply-probability 0.5 --followup-probability 0.3 \
    --gps-fix-failure 0.1 --random-charge --schedule --churn \
    --set 'ble.carry_loss_bins=((0.5,0.0),(0.35,5.0),(0.15,10.0))' \
    --out diag_spray_wait_s1.json
```

## 3. Hypothèses

Quatre idées, chacune un paramètre de `SprayAndWaitV2Routing.__init__`. La
valeur « désactivée » est celle de la v1. Pour le sweep, la v2 porte les
valeurs candidates (colonne « candidat ») ; après l'ablation, seules les
idées retenues restent dans le code.

| | Paramètre | Désactivé (v1) | Candidat | Cible |
|---|---|---|---|---|
| H1 | `useful_links_only: bool` | `False` | `True` | énergie, places de connexion, latence |
| H2 | `delivery_acks: bool` | `False` | `True` | copies livrées, énergie, overhead ; prérequis de H4 |
| H3 | `focus_min_gain_s: Optional[float]` | `None` | `60.0` (variante 300) | livraison, latence |
| H4 | `reinjection_s: Optional[float]` | `None` | `600.0` (variante 300) | livraison des destinations lointaines |

### H1 — Ne se connecter qu'à qui peut recevoir (`useful_links_only`)

- **Mécanisme** : surcharge de `select_links`. Si aucune copie du porteur n'a
  plus d'un jeton (toutes en attente), seuls les voisins qui sont la
  destination d'un de ses messages restent candidats ; sinon, comportement
  de base (destinations d'abord, puis les plus proches). Liste vide → aucun
  lien ouvert ce tick. La réinjection (H4) passe avant, dans `on_tick`, donc
  une source réinjectée redevient « en spray » avant `select_links`.
- **Effet attendu** : les ouvertures par téléphone et par minute tombent de
  ~8 à l'ordre de 1 à 2 ; énergie algo divisée par 2 à 4 ; places libérées
  chez les voisins, dont la destination, donc des rencontres moins souvent
  ratées (point 2 du §2.3) : livraison +0 à +2 points, latence en baisse.
  Effet attendu sur la livraison faible : voir le risque du §6.
- **Coût radio/énergie** : négatif (moins d'ouvertures, moins de résumés).
  Rien de nouveau à facturer.
- **RAM** : aucune.
- **Oracle** : aucun. Le filtre lit le buffer du porteur et l'identifiant des
  voisins, que le téléphone voit dans leurs annonces : exactement ce que
  `RoutingAlgorithm.select_links` lit déjà (« a phone recognizes them in
  their advertisements »). L'ordre par distance (proxy RSSI) est celui de la
  classe de base, inchangé.
- **Interaction** : avec H3, un porteur en attente ne compose plus vers des
  voisins quelconques, donc le focus ne joue que sur les liens ouverts par
  l'autre bout (voisin en spray, voisin qui porte un message pour lui). Le
  sweep mesure les deux ensemble et séparément.
- **Référence** : propre au projet (diagnostic de la revue de réalisme,
  §3.3 et §7).

### H2 — Acks de livraison (`delivery_acks`)

- **Mécanisme** : `self.uses_delivery_acks = delivery_acks` (attribut
  d'instance lu par le moteur). La destination émet un ack à la livraison ;
  le porteur qui livre l'apprend aussitôt ; les autres l'apprennent par
  connexion (`_exchange_metadata`) et suppriment leur copie
  (`BaseNode.learn_ack`). La source l'apprend de même et vide son `outbox`.
- **Effet attendu** : moins de copies vivantes après livraison, donc moins
  de pulvérisations inutiles (overhead en baisse) et, avec H1, moins de
  porteurs qui composent. Livraison : ~0 seul. Indispensable à H4 (seul un
  ack dit à la source d'arrêter).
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
  sienne de son buffer (seulement dans `on_forward`, donc seulement si la
  copie est arrivée). Les dates ne font qu'avancer : pas de ping-pong. La
  limite de 8 sauts du moteur borne le nombre de transferts (elle ne bloque
  jamais la livraison).
- **Effet attendu** : les copies en attente glissent vers la destination,
  surtout en mobilité de groupe où avoir croisé la destination veut dire
  être près de son groupe. Livraison +1 à +4 points, latence et part
  ≤ 10 min en hausse. `fresh_spray` a la même règle, mais ses mauvais
  résultats (72,4 %) viennent de sa réplication vers tout voisin ayant vu la
  destination (overhead 4 737, 5,6 millions d'évictions), pas du focus.
- **Coût radio/énergie** : une transmission par transfert (compte dans
  l'overhead : c'est le **risque principal** sur le garde-fou de +20 %,
  d'où la variante à 300 s) ; la table du contact est facturée une fois par
  connexion par `connection_table_bytes` =
  `per_destination_table_bytes(peer)` (8 o par destination que le pair
  porte), 0 quand H3 est désactivé.
- **RAM** : la table croît avec les paires qui se sont croisées : au plus
  N² entrées (N téléphones actifs). Réglage : 1 000 téléphones, ≤ 10⁶
  entrées, de l'ordre de 100 à 150 Mo par processus. Validation : 2 000
  téléphones, ≤ 4 × 10⁶ entrées, 400 à 600 Mo par processus. **À remesurer
  par l'orchestrateur avant le sweep et avant la validation.** CPU : une
  écriture de dict par paire voisine et par tick (~10⁵ par tick), quelques
  minutes par run.
- **Oracle** : aucun. « À portée » = annonce entendue, comme pour
  `fresh_spray`, `prophet` et `band_fanout` ; ce que `decide` lit du contact
  (sa date de rencontre avec la destination) est facturé par
  `connection_table_bytes` ; la date du porteur est sa propre mémoire. Le
  focus ne sert pas dans `select_links` (lire la table d'un voisin avant la
  connexion serait l'oracle signalé pour `band_fanout`).
- **Référence** : T. Spyropoulos, K. Psounis, C. S. Raghavendra, *Spray and
  Focus: Efficient Mobility-Assisted Routing for Heterogeneous and
  Correlated Mobility*, IEEE PerCom Workshops, 2007 (temporisateurs de
  dernière rencontre) ; H. Dubois-Ferrière, M. Grossglauser, M. Vetterli,
  *Age Matters: Efficient Route Discovery in Mobile Ad Hoc Networks Using
  Encounter Ages*, ACM MobiHoc, 2003 (FRESH).

### H4 — Réinjection par la source (`reinjection_s`)

- **Mécanisme** : dans `on_tick`, pour chaque nœud actif et chaque message
  dont il est la source, encore dans son buffer et encore dans son `outbox`
  (donc sans ack reçu), à l'âge `reinjection_s` et une seule fois : la copie
  de la source repasse à `max(jetons, initial_copies // 2)` (4 pour
  `L = 8`) et un drapeau `routing_state["reinjected"]` empêche une seconde
  réinjection. La source pulvérise de nouveau depuis l'endroit où elle se
  trouve. Exige `delivery_acks=True` (`ValueError` sinon : sans ack,
  l'`outbox` n'est jamais vidé et toutes les sources réinjecteraient).
- **Effet attendu** : une seconde vague de copies pour les messages qui
  n'ont pas abouti en 10 min, partie d'un autre endroit (la source a bougé).
  Livraison +1 à +3 points, surtout pour les destinations hors du groupe de
  la source. `tide` le fait (calendrier 180/360/1 200 s).
- **Coût radio/énergie** : jusqu'à 3 copies de plus par message réinjecté,
  donc de l'overhead ; un message livré dont la source n'a pas encore reçu
  l'ack est réinjecté pour rien. Risque sur le garde-fou d'overhead,
  d'où la variante à 300 s (plus tôt, plus de messages concernés) pour
  encadrer l'effet.
- **RAM** : aucune. CPU : un parcours des buffers par tick.
- **Oracle** : aucun ; la source lit son propre `outbox`, que seuls les acks
  du moteur vident.
- **Référence** : propre au projet (réinjection de `tide`,
  `docs/algorithmes/specs/TIDE.md`).

## 4. Idées écartées

- **Retoucher `initial_copies` (4/16/32, sweep du 22 nov.)** : la factory du
  registre passe `--spray-initial-copies` (8 par défaut) à `spray_wait_v2`
  comme à `spray_wait`, donc un autre défaut de constructeur serait ignoré
  par `main.py` et `compare_algorithms.py`. Seule la ligne
  `initial_copies=16` (toutes idées désactivées) est gardée dans le sweep,
  comme repère : elle dit ce que vaut « deux fois plus de copies » face à
  H3/H4. 4 ne peut que perdre en livraison ; 32 est à faire seulement si 16
  gagne.
- **Budget de copies selon la densité** : `dasfv` et `tide` le font ; `dasfv`
  livre moins que `spray_wait`.
- **Îlots (voisin qui voit la destination)** : demande la liste des voisins
  du contact, à facturer en plus ; H3 avec une rencontre de moins de 60 s en
  donne l'essentiel.
- **Choix d'éviction** : la v1 n'a aucune éviction (rapport de phase 1).
- **Bornes** : aucune dans les scénarios.

## 5. Critères de décision et méthode

- Métrique principale : `delivery_ratio`. Garde-fous : `overhead` et
  `avg_algo_energy_consumed_mah` ≤ +20 % par rapport à la v1 sur le même
  scénario.
- Une règle est retenue si le gain moyen dépasse **1 point** de livraison
  **et** que le gain est positif sur **chaque** graine de réglage (1 à 4).
  La graine 42 ne sert qu'à la validation finale.
- Rapporter aussi `delivered_within_120s_ratio` (≤ 2 min, parfait) et
  `delivered_within_600s_ratio` (≤ 10 min, acceptable).
- **Ablation** : un seul sweep `scripts/sweep_routing.py` sur `spray_wait_v2`
  (13 variantes × 4 graines) : toutes idées actives, toutes désactivées
  (= v1, garanti par le test d'équivalence), chaque idée seule, chaque idée
  retirée, deux valeurs alternatives (H3 à 300 s, H4 à 300 s) et le repère
  `initial_copies=16`. Le gain d'une idée est mesuré **par retrait**
  (toutes − toutes sauf elle, graine par graine) : c'est sa contribution à la
  combinaison qui deviendra le défaut. H2 est retenue soit comme prérequis
  d'une H4 retenue, soit sur son propre retrait quand H4 est rejetée.
- Une idée rejetée est **retirée du code** (paramètre, branches, tests), pas
  laissée désactivée. Les idées retenues deviennent les défauts de
  `SprayAndWaitV2Routing`, sans toucher `SprayAndWaitRouting`.
- Si l'ensemble retenu diffère de « toutes », un run de confirmation (v2
  finale contre v1, graines 1 à 4) vérifie la règle et les garde-fous.

## 6. Risques et points à trancher

- **H1 et H2 visent d'abord l'énergie.** Le critère est la livraison seule :
  si H1 divise l'énergie algo sans gagner 1 point, la règle la rejette.
  L'orchestrateur le signale alors à l'utilisateur avant le retrait, sans
  changer la règle.
- **Overhead de H3 et H4** : chaque transfert et chaque copie réinjectée est
  une transmission de plus ; la v1 est à ~9 transmissions par message livré,
  donc +20 % ne laisse que ~2 transmissions. Les variantes à 300 s
  encadrent ce coût ; si la combinaison retenue dépasse un garde-fou, on
  retire l'idée dont le retrait baisse le plus la métrique fautive, puis on
  confirme.
- **RAM de H3** à la validation (2 000 téléphones) : à remesurer.

## 7. Hors périmètre

`network.py`, `SimulationConfig` et ses défauts (la perte de port reste un
`--set`), les autres algorithmes, `SprayAndWaitRouting` et ses défauts, les
scripts de sweep.
