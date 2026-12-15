# Évolution des algorithmes de routage : v1, v2, v3

> **Statut** : document de raisonnement, écrit le 14 déc. 2026 sur la branche
> `feat/algos-v3`. La partie v1 → v2 est **validée** (simulations archivées).
> La partie v2 → v3 est **en cours d'implémentation** : aucun résultat de
> simulation n'existe encore, tous les gains v3 cités sont des
> **estimations tirées de petits runs de diagnostic**, pas des mesures.
>
> Ce document explique *pourquoi* on a changé les algorithmes, pas comment ils
> marchent. Pour le comment : une fiche `docs/algorithmes/<nom>.md` et une spec
> `docs/algorithmes/specs/<NOM>.md` par algorithme. Pour les chiffres complets
> de la v2 : `docs/resultats/2026-12-01-optimisation-v2.md` (« bilan v2 ») et
> `docs/resultats/2026-12-12-comparaison-medium.md` (« bilan medium »).

## 1. Résumé

- **v1 → v2 (30 nov. - 3 déc.)** : on a d'abord cherché plus de messages
  livrés. Cela a marché pour `dasfv` et `spray_wait` (les seuls sous 92 %).
  `gossip_a`, `tide` et `horizon` livrent déjà plus de 99 % : il n'y avait
  plus rien à gagner. Le 1er déc., le critère est devenu « latence OU
  énergie » (part livrée en 2 min au plus, ou énergie algo), et ces trois
  algos ont eu leur v2.
- **v2 → v3 (14 déc.)** : l'objectif est de livrer le plus de messages en
  2 min au plus (3 min au pire). Le bilan medium montre que même le meilleur
  algo n'y arrive que pour 36,4 % des messages (`gossip_a_v2`).
- **Fil conducteur de la v3** : les diagnostics des trois algos concordent.
  La latence ne se perd pas au dernier saut mais dans la propagation. Les
  copies restent près de la source, parce que `select_links` relie les
  voisins les plus proches (souvent du même groupe d'amis), et ensuite la
  copie avance à pied.
- **Remède commun de la v3** : choisir des relais plus loin, dans une bande de
  portée estimée au signal radio bruité, plutôt que les plus proches.
- **Garde-fous v3** : livraison au plus 0,2 point sous la v2 ; énergie algo et
  overhead au plus ×1,10 de la v2.
- **Statut** : la v3 est écrite mais jamais simulée. Une grande comparaison,
  lancée par l'utilisateur à la fin, tranchera.

```mermaid
flowchart LR
    V1["v1<br/>algos de base"] -->|"critère : livraison<br/>puis latence OU énergie"| V2["v2<br/>validée"]
    V2 -->|"critère : part livrée<br/>en 2 min au plus"| V3["v3<br/>en cours, non simulée"]
```

## 2. Méthode commune

La même méthode sert aux deux passages.

- **Une sous-classe par version.** `xxx_v2` hérite de `xxx`, `xxx_v3` de
  `xxx_v2`. La version d'avant reste intacte et sert de référence.
- **Une idée = un argument du constructeur**, dont la valeur « éteinte »
  redonne exactement la version d'avant. Un test vérifie que tout éteint donne
  le même rapport, un autre que chaque idée seule change le rapport.
- **Garde-fous.** Une idée ne doit pas dégrader les coûts : en v2, overhead et
  énergie algo au plus ×1,20 de la v1 (bilan v2, §3) ; en v3, au plus ×1,10
  de la v2, avec la livraison au plus 0,2 point plus basse.
- **Ablation par retrait** (v2, bilan v2 §3). On teste chaque idée seule, puis
  l'ensemble, puis l'ensemble moins chaque idée. Une idée reste si elle passe
  le critère quand on la retire de l'ensemble. Le plan v3 reprend ce schéma
  (variantes : tout éteint, chaque idée seule, toutes ensemble, chaque
  retrait).
- **Réglage et validation séparés.** On règle sur les graines 1 à 4, on
  valide sur 42 1 2 3 ; la graine 42 ne sert jamais au réglage (bilan v2 §2.2).
- **Règles anti-oracle.** `select_links` ne filtre que sur ce que le
  téléphone sait *avant* de se connecter : son buffer, les identifiants de ses
  voisins, le signal reçu, sa propre mémoire, ses amis. Ce que `decide` lit
  chez un contact doit être facturé (`connection_table_bytes`). La
  connaissance de livraison passe par les acks du moteur. Filtrer sur ce
  qu'un voisin « aurait fait » serait un oracle (bilan v2 §6 e).
- **Aucune idée n'ajoute de tirage aléatoire quand elle est éteinte.**
  C'est ce qui permet à « tout éteint » de reproduire la version d'avant.

## 3. v1 → v2

Chiffres : bilan v2 (`docs/resultats/2026-12-01-optimisation-v2.md`), sauf
mention. Validation = adoption 0,5, graines 42 1 2 3, site `small` ;
réglage = adoption 0,25, graines 1 2 3 4. IC95 = demi-largeur de l'intervalle
de confiance à 95 %.

### 3.1 Deux critères, deux vagues

- **Vague 1 (`dasfv`, `spray_wait`)** : critère « livraison » (+1 point de
  livraison en moyenne, positif sur chaque graine de réglage, overhead et
  énergie algo au plus ×1,20).
- **La porte.** Chaque plan commençait par une porte : continuer seulement si
  +1 point reste atteignable (bilan v2 §11). Trois algos s'y sont arrêtés :
  `gossip_a`, `tide` et `horizon` livrent déjà 99,58 %, 99,27 % et 99,19 % au
  réglage, donc le plafond de gain est de 0,42, 0,73 et 0,81 point en
  moyenne (bilan v2 §4.3).
- **Vague 2 (`gossip_a`, `tide`, `horizon`)** : le 1er déc., l'utilisateur
  change le critère (bilan v2 §6 c). Une idée est gardée si elle passe **L**
  (part livrée en 2 min au plus : plus de 2 points, positif sur chaque graine)
  **ou E** (énergie algo : moins de ×0,90, en baisse sur chaque graine).
  Livraison au plus 0,2 point sous la v1.
- **Règle `ALERTE LATENCE`** (décidée en relecture) : un ensemble retenu sur E
  seul est arrêté si sa part en 2 min recule de 2 points ou plus, ou si son
  p95 monte d'au moins ×1,20 ; l'utilisateur décide.

### 3.2 `dasfv` → `dasfv_v2` (critère : livraison)

**Problème constaté.** 91,79 % de livraison au réglage, 84,79 % en
validation, avec 27,5 % seulement en 2 min (design `dasfv` v2, diagnostic ;
bilan v2 §4.1-4.2). Le diagnostic de la v1 (graine 1) montre que les copies
errent autour de la destination :

- 88,6 % des livraisons font 9 sauts (1 553 sur 1 753) ;
- sur 80 619 relais « à 2 sauts », 67 996 (84,3 %) partent d'un porteur qui
  entendait déjà la destination : la copie repart avant que la connexion de
  12 s soit prête ;
- entre le premier instant où un porteur a la destination à portée et la
  livraison, il s'écoule 89 s en médiane, contre 12 s pour une connexion
  (source de ces trois points : design `dasfv_v2`, §Diagnostic).

**Hypothèses testées** (ablation de 8 variantes, 4 graines) :

| Idée | Rôle | Résultat seule | Décision |
|---|---|---|---|
| H1 `hold_when_destination_seen` | le porteur qui entend la destination garde sa copie | +4,38 pts, overhead ×0,54 | **retenue** |
| H2 `k_min` | plancher du budget de copies (4 ou 8, v1 : 2) | `k_min=4` : +1,51 pts, ×1,07 ; `k_min=8` : +5,84 pts mais overhead ×1,63 | `k_min=4` **retenue** ; 8 rejetée (overhead) |
| H3 réinjection d'un budget par la source sans ack | plus de copies tard | +6,28 pts mais overhead ×1,78 | **rejetée**, retirée du code |

H1 + H2 (k=4) donne +5,46 pts au réglage, overhead ×0,60. Chaque idée passe
le test de retrait (H1 : +3,96 ; H2 : +1,08, positif sur chaque graine).
H3 passe le garde-fou seulement combinée à H1 (H1 + H3 : +6,91 pts à ×1,09),
mais la règle « candidate seule d'abord » l'a écartée ; la question est
laissée à l'utilisateur (bilan v2 §6 a).

**Résultat** (validation) : 84,79 → **96,08 %**, +11,29 ± 1,83 points,
positif sur chaque graine ; overhead ×0,69 ; énergie algo ×1,00. En medium
(bilan medium §3) : +22,15 ± 1,24 points (66,46 → 88,60 %).

### 3.3 `spray_wait` → `spray_wait_v2` (critère : livraison)

**Problème constaté.** 91,39 % de livraison au réglage (90,31 % en
validation) et l'énergie algo la plus haute des cinq algos : 43,21 mAh par
téléphone, dont 99,8 % en connexions (design `spray_wait` v2, §2.2). Le
diagnostic de la v1 (graine 1) donne la cause :

- 350 188 liens ouverts par `select_links` ; **92,1 % par un porteur dont
  toutes les copies attendent** (une seule copie, plus rien à pulvériser),
  vers un voisin qui n'est pas la destination. Ces liens ne transportent
  rien : `decide` renvoie `IGNORE` (design `spray_wait` v2, §2.3) ;
- 102 des 160 messages perdus (64 %) avaient pourtant un porteur et la
  destination à portée plus de 13 s de suite.

**Hypothèses testées** (plan factoriel complet, 8 variantes) :

| Idée | Rôle | Résultat | Décision |
|---|---|---|---|
| H1 `useful_links_only` | un porteur dont toutes les copies attendent ne compose que vers ses destinations | +4,56 pts, overhead ×0,92, **énergie ×0,26** | **retenue** |
| H2 `delivery_acks` | acks de livraison du moteur | +0,09 pt seule ; retirée de H1+H2+H3 : −0,33 pt | **rejetée** (ne gagne pas en livraison) |
| H3 `focus_min_gain_s` | la dernière copie passe à un contact qui a vu la destination plus récemment | H1+H3 : +7,37 pts mais overhead ×5,60 | **rejetée** (garde-fou) |

Raisonnement du choix : H3 gagne en livraison mais le garde-fou d'overhead
(×1,20) est dépassé de très loin, même avec acks et 300 s (×2,06). H1 seule
passe contre la v1. H2 reste une réserve d'énergie : ajoutée à H1, elle donne
×0,68 d'énergie algo pour −0,15 point (bilan v2 §6 b).

**Résultat** (validation) : 90,31 → **95,79 %**, +5,48 ± 0,98 points ; énergie
algo 44,33 → 12,27 mAh par téléphone (×0,28) ; overhead ×0,93. En medium :
+10,40 ± 0,35 points, énergie ×0,29.

### 3.4 Les trois algos arrêtés à la porte

Leur diagnostic v1 (bilan v2 §5.3) explique pourquoi la livraison ne pouvait
plus monter, et où chercher autre chose :

- **`gossip_a`** : les messages perdus ont une destination partie (churn)
  avant l'expiration, et au moins la moitié avaient plus de 600 copies. La
  part rattrapable par le routage est proche de 0.
- **`tide`** : la plupart des non-livrés n'ont jamais eu un porteur à portée
  du destinataire. Gain rattrapable d'environ 0,05 point.
- **`horizon`** : les annonces prennent 30,6 % du temps d'antenne, 99 % des
  vecteurs sont tronqués, et le champ ignore la destination pour 64 % des
  porteurs à 2-5 sauts. La marge est sur la part livrée en 2 min (30,5 %), pas
  sur la livraison.

### 3.5 `gossip_a` → `gossip_a_v2` et `gossip_a_v2_eco`

**Problème constaté** (critère latence ou énergie) : 49,2 % livrés en 2 min,
overhead 486,14 et énergie algo 39,45 mAh au réglage (bilan v2 §4.3).
Le design v2 situait alors les pertes de latence **au dernier saut** : une
destination qui tient déjà ses 6 liens, ou des places prises par des relais.

**Idées testées** (6 variantes, 4 graines ; bilan v2 §5.4) :

| Idée | Rôle | Résultat | Décision |
|---|---|---|---|
| B4 `reserved_dst_slots` = 1 | garder 1 place de lien pour les destinations des **messages propres** du porteur | ≤ 2 min +5,57 pts (positif sur chaque graine), énergie ×0,92, overhead ×0,84 | **retenue** → `gossip_a_v2` (L) |
| B4 = 3 | plus de places gardées | énergie ×0,61, mais ≤ 2 min −2,61 pts | `ALERTE LATENCE` : l'utilisateur décide |
| B1 `link_choice="least_recent"` | les places restantes vont aux pairs sans lien récent | seule +1,20 pt ; avec B4 = 3 : +2,37 pts mais overhead ×1,22 et une graine négative | échoue au test de retrait **de justesse** |

La restriction de B4 aux messages propres vient d'une décision de relecture :
GOSSIP-A adresse anonymement, un relais ne sait pas à qui est une copie qu'il
porte (bilan v2 §5.4).

**Décision de l'utilisateur, 2 déc. : garder deux versions.** `gossip_a_v2`
(B4 = 1, latence) et `gossip_a_v2_eco` (B4 = 3 + B1, énergie ; B1 gardée
malgré l'échec de justesse).

**Résultat** (une seule graine, 42, scénario de réglage, pas d'IC) :
`gossip_a_v2` : part livrée en 2 min au plus 53,7 → 58,2 % (+4,44 pts), énergie ×0,92, livraison
inchangée ; `gossip_a_v2_eco` : énergie ×0,63, −1,05 pt en 2 min, −0,06 pt de
livraison. En medium (bilan medium §3) : `gossip_a_v2` +10,3 pts en 2 min
(36,4 %), `gossip_a_v2_eco` +3,9 pts et énergie ×0,63.

### 3.6 `tide` → `tide_v2`

**Problème constaté** : énergie algo 38,80 mAh et overhead 99,19 au réglage
(bilan v2 §4.3). La v1 livre 53,2 % en 2 min.

**Idées testées** (12 variantes + confirmation ; bilan v2 §5.5) :

| Idée | Rôle | Résultat | Décision |
|---|---|---|---|
| H2 `passive_dst_links_only` | un porteur dont toutes les copies ont 0 jeton ne compose que vers ses destinations | seule : ≤ 2 min −2,54 pts, énergie ×0,94 ; au seuil du retrait (×0,898) | **retenue**, pour l'énergie |
| H3 `reinjection_schedule_s=(60,120,600)` (v1 : 180, 360, 1200) | la source réinjecte des jetons plus tôt | retirée de l'ensemble : ≤ 2 min +2,32 pts | **retenue** |
| H5 `dial_link_cap=3` | plafonner les liens composés | énergie ×0,53 seule | **retenue** |
| H4 `max_syncs_per_minute=None` (v1 : 5) | plus de synchronisations par minute | +1,31 pt seule ; à 10/min +1,70 ; retrait +1,11 (une graine −0,70) | **rejetée** (ne passe pas L par retrait) |

L'ensemble H2+H3+H5 donne +1,47 pt en 2 min, énergie ×0,49, overhead ×0,78,
retenu sur **E** au réglage.

**Résultat** (validation, 4 graines) : énergie algo 38,33 → 17,60 mAh
(×0,46), +3,82 ± 0,91 pts en 2 min, +0,30 pt de livraison, overhead ×0,64.
En medium : +2,3 pts en 2 min (de justesse, +2,1 à +2,5 selon la graine),
énergie ×0,53.

### 3.7 `horizon` → `horizon_v2`

**Problème constaté** : 30,5 % en 2 min au réglage (23,1 % en validation),
alors que la livraison dépasse 98 % ; les annonces occupent 30,6 % du temps
d'antenne (bilan v2 §4.3, §5.3).

**Idées testées** (8 variantes ; bilan v2 §5.6) :

| Idée | Rôle | Résultat | Décision |
|---|---|---|---|
| H6 `useful_links_only` | un porteur dont toutes les copies attendent ne compose que vers ses destinations et prochains sauts | ≤ 2 min +14,92 pts, énergie ×0,73, overhead ×0,83 | **retenue** (L et E) |
| H2 `announce_load_share=0.1` | annonces moins gourmandes en temps d'antenne | ≤ 2 min −4,33 pts, livraison −0,37 | **rejetée** (garde-fou livraison) |
| H3 `fair_truncation` | troncature équitable des vecteurs | ≤ 2 min −4,37 pts, livraison −0,23 | **rejetée** (garde-fou) |

**Résultat** (validation) : +10,16 ± 0,57 points en 2 min (23,1 → 33,3 %),
+0,48 pt de livraison, énergie ×0,87, overhead ×0,89. En medium : +4,4 pts en
2 min ; l'énergie baisse de 9,7 % (×0,903), à peine moins que les 10 % du
critère E.

### 3.8 Ce que v2 laisse en l'état (point de départ de la v3)

Bilan medium (graines 1 2 3, 10 000 festivaliers) : la meilleure part livrée
en 2 min est `gossip_a_v2` à 36,4 % ; les autres v2 vont de 15,4 %
(`dasfv_v2`) à 30,0 % (`gossip_a_v2_eco`). Aucun algo n'atteint l'objectif
NICE « parfait » pour plus d'un tiers des messages. Limite à garder en tête
(bilan v2 §7) : les gains de la v2 reposent sur la découverte parfaite des
voisins du simulateur et sur des coûts de connexion estimés ; ce sont des
bornes hautes.

## 4. v2 → v3

> **Tout ce qui suit est une estimation.** Les chiffres viennent de runs de
> diagnostic réduits (petit site, une ou deux graines, fenêtre de mesure
> raccourcie), faits le 14 déc. avec des sous-classes qui ne font qu'observer,
> et d'un prototype pour une seule idée de `tide`. Aucun n'est archivé ni
> confirmé. Les niveaux absolus de ces runs sont bien plus hauts qu'en medium ;
> seule la **forme** des décompositions est à retenir.

### 4.1 Objectif et diagnostic commun

- **Objectif** : le maximum de messages livrés en 2 min au plus (sous 3 min au
  pire). La métrique `delivered_within_180s_ratio` (≤ 3 min) a été ajoutée
  (commit `140f1e9`).
- **Constat commun** aux trois diagnostics : les copies restent près de la
  source. La cause est dans `select_links` (base) : après les destinations,
  il classe les voisins **les plus proches**. À 3 m² par personne, ce sont
  souvent des membres du même groupe d'amis (rayon 5 m, adoption tirée par
  groupes entiers), dont la mobilité est corrélée. Un saut éloigne la copie de
  1 à 5 m ; ensuite elle avance à pied, et la foule est surtout à l'arrêt
  (diagnostics `gossip_a`, `tide`, `spray_wait`).
- **Remède commun, `band_ranked`** (`routing/base.py`, commit `6d56728`) :
  destinations d'abord, puis voisins dont la part de portée **estimée au
  signal radio bruité** (RSSI avec ombrage tiré, pertes de foule et de port
  comme le moteur) tombe dans une bande, du plus loin au plus proche. Le
  choix de l'utilisateur : plus réaliste que la distance exacte ou que le GPS.
  Les diagnostics ont été faits avec la distance comme proxy du signal ;
  la v3 utilise l'estimation bruitée, donc leurs chiffres ne se transposent
  qu'en sens.
- **Pas d'oracle** : le classement lit seulement l'identifiant et le signal
  du voisin, ce que lit déjà le classement de base.
- **RNG propre à l'idée** (`random.Random(f"{seed}-band")`), tiré seulement
  quand l'idée est allumée, pour que l'idée éteinte ne décale aucun tirage.

### 4.2 `gossip_a_v3` et `gossip_a_v3_eco`

**Décomposition de la latence** (diagnostic gossip : 1 200 festivaliers sur
71 × 51 m, mêmes densité et options que medium, graines 1 et 2, 201 messages
par algo, tous livrés). Latence moyenne 61 s pour `gossip_a_v2`.

| Phase | `gossip_a_v2` | `gossip_a_v2_eco` |
|---|---|---|
| A, propagation jusqu'à un porteur à portée de la destination | 25,4 s (41 %) | 29,3 s (47 %) |
| B, à portée → lien ouvert | 17,1 s (28 %) | 12,8 s (21 %) |
| C, établissement du lien | 15,1 s (25 %) | 17,7 s (29 %) |
| D, lien prêt → livraison | 3,8 s (6 %) | 2,0 s (3 %) |

La phase A grandit avec la distance entre source et destination, d'environ
1,3 s par mètre au-delà de 20 m : le front des copies avance à moins de 1 m/s,
à peine plus vite qu'un piéton. Les phases B + C + D valent une trentaine à une
quarantaine de secondes quel que soit le site. En medium (205 × 146 m), le
diagnostic **extrapole** (estimation, pas une mesure) que A pèse environ 110 à
130 s sur les 171 s de latence de `gossip_a_v2`.

**Ce que ça change par rapport à la v2.** La v2 visait le dernier saut (B4
garde des places pour les destinations). Le diagnostic v3 dit l'inverse en
medium : c'est la **vitesse de propagation**, pas le dernier saut, qui décide
du 2 min. Le design v2 s'appuyait sur un site small à 1 000 téléphones, où le
dernier saut valait la moitié de la latence.

**Pourquoi la propagation est lente** (lecture du code, diagnostic) :

1. les liens vont aux voisins les plus proches, à 1,5 m (zone dense) à 5 m
   (fond) selon une estimation géométrique, alors que la portée est de 15 à
   30 m ;
2. le budget de sauts est fini (`message_ttl_hops` = 8) : à 1,5-5 m par saut,
   8 sauts couvrent 10 à 40 m ;
3. la probabilité de relais `p` tombe à son minimum après 2 sauts
   (`p = 4 / densité`, densité de 90 à 190 voisins).

**Idées retenues**

- **Liens longs (`band_fraction`, via `band_ranked`)** : viser 40 % de la
  portée pour `gossip_a_v3`, **30 %** pour `gossip_a_v3_eco`. Raisonnement :
  chaque saut avance de 0,4 R (6 à 12 m) au lieu de 1,5 à 5 m, donc les 8
  sauts couvrent 50 à 100 m, soit la largeur du medium ; le dernier saut n'est
  pas touché, les destinations passent toujours en tête. Pour eco, 30 % : l'énergie
  (28,3 mAh) a un plafond de 31,1 mAh à ×1,10 et le diagnostic demandait de
  surveiller ; décision de l'utilisateur du 14 déc. 2026, pas une
  reconstruction.
  - Les bandes sont des bandes de MARGE RSSI : « x % de la portée » n'est exact
    qu'en plein air ; en foule la perte de corps croît avec la distance, donc la
    bande 0,4 vise environ 0,56 de la portée réelle (chiffre de la relecture,
    supposé).
  - Gain estimé : −35 à −60 s de latence moyenne en medium, soit **+5 à +12
    points en 2 min** (extrapolé du petit site, incertain).
  - Coût estimé : énergie algo ×1,00 à ×1,08, overhead ×0,95 à ×1,05. Risque :
    à 0,4 R la marge de signal est d'environ 7 dB, la perte monte (environ
    18 %), et les liens longs sortent plus vite de portée.
  - Valeur éteinte : `band_fraction=None`.
- **Probabilité de relais inclinée vers les copies jeunes** : `p` ×4 pour les
  copies de moins de 90 s, ×0,5 après 300 s. Raisonnement : seules les copies
  de moins de 2 min comptent pour l'objectif ; au-delà de `K_FLOOD`, `p = 0,05`
  freine le front. Cette idée déplace des copies des vieux messages vers les
  jeunes sans en ajouter : elle est neutre en copies par construction.
  - Gain estimé : **+1 à +4 points** en 2 min, plus fort combinée à la
    première. Énergie ≈ ×1,00 ; overhead à garder sous ×1,10 par le ×0,5.
  - Risque : des copies jeunes en plus évincent des copies vieilles dans des
    tampons pleins.
  - Valeur éteinte : facteurs à 1,0.
  - Ce n'est pas l'idée « relever `c`, `k_flood`, `k_sup` partout », écartée
    en v2 parce que la propagation n'était pas alors le goulot.

**Idées écartées**

- **Réserve de liens entrants** (`inbound_reserve`) : se déclarer « occupé » à
  6 − 1 liens pour garder une place aux appels ciblés. Gain estimé de 0 à +2
  points, **signe incertain** : sous adressage anonyme, la place ne sert qu'aux
  sources (environ 15 % des messages), alors que les relais (77 % des liens de
  livraison de `gossip_a_v2`) trouveraient la destination occupée un lien plus
  tôt. Il faudrait aussi facturer un bit « occupé » et tenir un miroir du
  nombre de liens, fragile. Écartée par l'utilisateur.
- **Tirage par étiquette d'époque (« pull »)** : les porteurs annonceraient un
  Bloom des étiquettes de leurs copies jeunes, pour appeler la destination en
  priorité. Il faudrait une étiquette par époque au lieu de par message, ce qui
  affaiblit la non-associabilité de GOSSIP-A (deux messages d'une même paire
  deviennent reliables dans une époque), pour un coût estimé de +3 à +5 %
  d'énergie algo (v2) et +5 à +9 % (eco). Écartée : question de vie privée.

**Coût attendu face aux garde-fous.** Les deux idées retenues restent dans
l'ordre de ×1,00 à ×1,08 d'énergie ; pour eco, la marge est la plus étroite.

### 4.3 `tide_v3`

**Décomposition de la latence** (diagnostic tide : site `small`, adoption
0,25, graine 1, run raccourci, 217 messages ; les **proportions** comptent,
pas les niveaux).

- Sortie de la source : première copie hors de la source en 10 s (médiane),
  38 s (p90) : le coût d'une ouverture de lien.
- **Recherche** (création → un porteur à portée du destinataire) : tout le
  retard. Médiane de 25 s pour les livrés en 2 min au plus, 126 s pour les
  livrés entre 2 et 3 min, 234 s entre 3 et 10 min.
- Dernier saut : médiane de 12 s dans tous les groupes, soit la mise en
  connexion du moteur ; les créneaux saturés pèsent au plus 8 % des ticks.
- Le réseau est connexe : le destinataire est dans la composante de la source
  pour 100 % des messages en retard, à 3 sauts en médiane. Mais, pour un
  message en retard, 6 à 8 copies à 60 s ont un étalement de 20 à 30 m
  (médiane) autour de la source, alors que la destination est à 58-69 m.
- Cause dans le code : `select_links` donne un spray aux 1 à 3 voisins les
  plus proches (1 à 3 m, souvent le même groupe) ; les copies à 1 jeton sont
  bloquées sur un plateau d'utilité nulle ; la réinjection de la v2 (60 s et
  120 s) repart de la source vers ses plus proches voisins, donc ajoute des
  chercheurs au même endroit.

**Idées retenues**

- **Bande de spray** (`spray_band = (0.3, 0.45)`, via `band_ranked`) : pour un
  porteur qui a une copie en spray, voisins dans 0,3 à 0,45 de la portée, les
  plus loin d'abord. Les règles v2 (porteurs passifs, `dial_link_cap`) sont
  conservées. Raisonnement : chaque saut éloigne la copie de 0,3 à 0,45 portée
  au lieu de 1 à 3 m, ce qui attaque directement la phase de recherche. Défaut ramené de (0.4, 0.7) à (0.3, 0.45) par décision de l'utilisateur le 15 déc. 2026, après la relecture : « le plus loin d'abord » dans 0,4–0,7 choisit des liens au bord de la portée (~2,8 dB de marge avec la radio de la CLI, pertes et renvois élevés, liens qui sortent de portée pendant les 12 s de mise en connexion ; calcul, non simulé). (0.4, 0.7) reste une variante à tester.
  - **Prototype (une graine, run court, distance exacte comme proxy du
    signal ; sens seulement)** : ≤ 2 min 78,8 → 84,3 % (+5,5 points) ; ≤ 3 min
    88,0 → 94,5 % ; livraison 96,8 → 98,6 % ; overhead ×0,94 ; énergie algo
    ×0,86 ; étalement des porteurs à 60 s de 30 m à 50 m. La baisse d'énergie
    vient vraisemblablement de liens plus courts qui se ferment.
  - Coût attendu : énergie ×0,9 à ×1,05, overhead ≤ ×1,0.
  - Risque : en medium la portée en foule dense est courte (environ 15 m), la
    bande y fait 6 à 10 m et des liens peuvent casser pendant les 12 s de mise
    en place.
  - Valeur éteinte : `spray_band=None`.
- **Budget ×1,5 si la source n'a pas vu la destination depuis 5 min**
  (`far_dst_factor=1.5`, `near_window_s=300`) : les messages livrés vite ont un
  destinataire proche, à qui des jetons en plus ne servent à rien ; ceux en
  retard manquent de chercheurs dispersés. Seule, cette idée ajoute surtout des
  copies près de la source ; elle n'a de sens qu'avec la bande. La source lit
  sa propre table de rencontres : pas d'oracle.
  - Coût estimé : overhead +5 à +10 %, **au bord du garde-fou** ; énergie
    ×1,00 à ×1,03. D'où 1,5 plutôt que 2.
  - Valeur éteinte : `far_dst_factor=1.0`.
  - Ce n'est pas une idée rejetée en v2 : la v2 n'avait écarté « retoucher
    `l_max` / `ρ_ref` » que parce que cela touchait tous les messages, y
    compris ceux livrés vite.
- **Option éteinte par défaut : `max_syncs_per_minute=10`** (la H4 rejetée en
  v2). Raisonnement : la H4 avait échoué sous le critère L de la vague 2
  (plus de 2 points et positive sur chaque graine par retrait). L'objectif v3
  est différent (maximiser la part en 2 min sous ×1,10). Seule, à 10 par
  minute, elle donnait +1,70 point avec overhead ×1,03 et énergie ×1,00
  (bilan v2 §4.4.1). Gain attendu : +0,5 à +1,5 point, bruité (une graine
  négative en v2). Elle n'est retenue que si son retrait de l'ensemble coûte
  quelques dixièmes de point sur chaque graine.

**Idées écartées** (diagnostic tide)

- Réinjection plus tôt (30 s) : à 30 s les voisins de la source ont déjà leur
  copie ; c'est l'étalement qui manque, pas le nombre.
- `dial_link_cap` = 2 ou réserve de créneaux pour le destinataire : la
  saturation des créneaux ne pèse que sur 8 % au plus des ticks du dernier
  saut.
- Indice de position du destinataire (TIDE-G/G2) : aucun écart mesuré contre
  `tide` (bilan du 30 nov.), et les fix GPS sont à facturer.
- Marche au hasard des copies à 1 jeton : trop cher en overhead pour la marge
  de ×1,10.
- Corriger l'oracle des îlots (vue à 2 sauts, hérité de la v1) : hors
  objectif.

**Garde-fous en medium** : ≤ 25,2 mAh d'énergie algo et ≤ 176,6 d'overhead,
soit ×1,10 des 22,91 mAh et 160,5 de `tide_v2` (bilan medium §2).

### 4.4 `spray_wait_v3`

**Décomposition de la latence** (diagnostic spray : site `small`, adoption
0,25, graine 1, mesure de 900 s, 177 messages ; seule la **forme** est à
retenir : 58,2 % livrés en 2 min, bien au-dessus du medium à 23,4 %).

| Étape | Mesure |
|---|---|
| Création → première copie envoyée | médiane 12 s |
| Fin du spray | médiane 26 s, p90 40 s (trois générations de 12 s) |
| Création → premier porteur à portée de la destination | médiane 59 s, moyenne 148 s ; jamais pour 4,5 % |
| Rencontre → livraison | médiane 12 s (la mise en connexion), p90 86 s |

Décomposition des 41,8 points perdus en 2 min :

- **34,5 points : aucune copie n'est à portée de la destination avant 2 min.**
  Par tranche de distance initiale : 74 % livrés en 2 min sous 30 m, 44 % entre
  50 et 80 m (41 % des messages). Les copies restent collées à la source, car
  `select_links` les donne aux plus proches, souvent du groupe de la source.
- **7,3 points : une copie était à portée avant 108 s mais la livraison
  arrive après 2 min** (places pleines, fading, rappel différé : causes non
  séparées).

**Gaspillage de connexions** (là où est l'énergie) : 17 883 liens ouverts par
des porteurs en spray, dont au plus 10 009 peuvent servir (borne : Σ ⌈log₂ n⌉
par message) ; donc au moins 7 874 ouvertures (44 %) ne peuvent rien porter,
soit environ 21 % de l'énergie algo. Cette réserve finance les autres idées.
La marge du garde-fou en medium est de +1,46 mAh et +0,96 transmission
(×1,10 des 14,57 mAh et 9,6 d'overhead).

**Idées retenues**

- **Bande à 0,3 pour le spray** (via `band_ranked`) : les copies en spray
  vont à des voisins vers 30 % de la portée. Raisonnement : aujourd'hui chaque
  génération déplace la copie de 1 à 3 m ; à 0,3 R (10 à 15 m en foule), trois
  générations portent les copies à 30-45 m de la source, là où se trouvent les
  destinations (distance médiane de 48 m). 0,3 plutôt que 0,4 à cause de la
  perte de signal faible : à 0,3 R la marge est de 9,4 dB, soit environ +0,3
  tentative par message (×1,03 d'overhead) ; à 0,4 R elle tombe à 7,2 dB et
  l'overhead monte à ×1,15, hors garde-fou. Gain estimé : +1 à +3 points en
  2 min. Le risque principal est l'overhead : le lire avant la latence au
  premier sweep.
- **N'ouvrir que les liens utiles** (`needed_dials`, marge de +1) : un porteur
  en spray plafonne ses liens vers des non-destinations au nombre de copies
  qu'il peut encore donner (Σ ⌈log₂ copies⌉ + marge de 1, moins les liens
  tenus), et ne rappelle pas un voisin qu'il sait avoir déjà la copie (sa
  propre mémoire des transferts). Même décompte que `dial_link_cap` de
  `tide_v2`, retenu en v2. Les destinations ne sont jamais plafonnées.
  Raisonnement : les ouvertures inutiles occupent des places chez les voisins,
  destination comprise, pendant 42 s ; les libérer raccourcit la queue
  rencontre → livraison. Gain estimé : +0,5 à +2 points ; **énergie estimée
  en baisse de 8 à 15 %**, ce qui paie le reste. Risque : un lien jugé
  nécessaire échoue ; la marge de 1 l'amortit.
- **Pas de jetons aux amis** (`skip_friends`) : en spray, les amis du porteur
  qui ne sont pas la destination sont exclus (la livraison à un ami
  destinataire passe avant `decide`, non touchée). Raisonnement : une copie
  chez un compagnon à moins de 5 m suit la source et double sa couverture au
  lieu de l'étendre. Coût nul (énergie et overhead ×1,00). Gain estimé : +0,5 à
  +2 points. Risque faible : les amis « extérieurs » (au plus 2 par personne)
  seraient aussi exclus. La liste d'amis est celle du téléphone.
- **Option éteinte par défaut : « porteurs en mouvement d'abord »**
  (`mover_first_s = 30`, 1 octet facturé par connexion). Une copie en spray
  depuis moins de 30 s ne passe qu'à un contact en mouvement (bit lu après la
  connexion et facturé en `connection_table_bytes`, jamais utilisé pour
  filtrer `select_links`). Raisonnement : la foule est surtout à l'arrêt, 8
  copies sur des gens arrêtés couvrent à peu près le disque de la source, alors
  qu'un porteur qui marche en balaie environ 1,6 fois son disque radio en
  100 s. C'est l'idée la plus forte **en principe** (+2 à +5 points estimés) et
  aussi la plus risquée : dans une zone dense à l'arrêt, le spray prend 30 s
  de retard, et le porteur qui marche peut s'éloigner de la destination. Énergie
  estimée +3 à +8 %, à compenser par `needed_dials`. D'où l'option éteinte.

**Idées écartées** (diagnostic spray)

- **Acks moteur (H2 de la v2)** : ne raccourcissent rien (une copie compose
  quand même une fois pour apprendre l'ack). Réserve d'énergie seulement
  (×0,69 d'énergie, ×0,77 d'overhead contre H1 en v2) si le total dépasse
  ×1,10.
- **Spray par la source seule / partage plat** : le spray finirait en 12 s au
  lieu de 26-40 s, mais les copies resteraient dans un seul rayon radio, alors
  que 36 % des livraisons viennent de copies de 2e ou 3e génération. Signe du
  gain incertain.
- **Plus de copies, réinjection, focus (H3)** : déjà rejetés en v2, et
  l'overhead ×1,10 ne laisse même pas une transmission de marge (H3 faisait
  ×5,6).

### 4.5 Ce que la v3 ne touche pas

- `dasfv` et `horizon` n'ont pas de v3 : les trois diagnostics v3 portent sur
  `gossip_a`, `tide` et `spray_wait`.
- Le moteur, la config et le scénario ne changent pas ; les v3 sont des
  sous-classes des v2, les v2 restent intactes.
- Les limites de la v2 s'appliquent aussi : découverte parfaite des voisins du
  simulateur, coûts de connexion estimés, scénarios réduits (bilan v2 §7).

### 4.6 Comment la v3 sera jugée

- **Réglage** : balayage par `scripts/sweep_routing.py`, tout éteint (doit
  redonner la v2), chaque idée seule, toutes ensemble, chaque retrait.
- **Garde-fous** : livraison ≥ v2 − 0,2 point ; énergie algo et overhead ≤
  ×1,10 de la v2. Ordre de lecture conseillé par les diagnostics : l'overhead
  de la bande de `spray_wait_v3`, puis l'énergie de ses idées sans
  `needed_dials`.
- **Validation** : la grande comparaison lancée par l'utilisateur à la fin.
  Tant qu'elle n'a pas eu lieu, aucun gain v3 n'est acquis.

## 5. Tableau récapitulatif

| Algo | v1 → v2 | v2 → v3 | Statut |
|---|---|---|---|
| `dasfv` | `dasfv_v2` : garde la copie quand la destination est entendue (H1) et plancher de copies `k_min=4` (H2) ; critère livraison. 84,79 → 96,08 % en validation (+11,29 ± 1,83 pts), overhead ×0,69 | pas de v3 | v2 validée (small et medium) |
| `spray_wait` | `spray_wait_v2` : ne composer que vers les destinations quand toutes les copies attendent (H1) ; critère livraison. 90,31 → 95,79 % (+5,48 ± 0,98 pts), énergie algo ×0,28 | `spray_wait_v3` : bande à 0,3, liens utiles seulement (+1 de marge), pas de jetons aux amis ; option éteinte « porteurs en mouvement d'abord » (30 s, 1 octet) | v2 validée ; v3 en implémentation, gains estimés, non simulée |
| `gossip_a` | `gossip_a_v2` : 1 place de lien gardée aux destinations des messages propres (B4=1) ; `gossip_a_v2_eco` : B4=3 + B1. Critère latence ou énergie. Validation sur une seule graine : +4,44 pts en 2 min (v2), énergie ×0,63 (eco) | `gossip_a_v3` : liens longs à 40 % de la portée, `p` ×4 sous 90 s et ×0,5 après 300 s ; `gossip_a_v3_eco` : liens longs à 30 % | v2 validée (1 graine, +medium) ; v3 en implémentation, non simulée |
| `tide` | `tide_v2` : liens passifs vers destinations seules (H2), réinjection à 60/120/600 s (H3), plafond de liens composés (H5) ; H4 rejetée. Énergie algo ×0,46, +3,82 ± 0,91 pts en 2 min | `tide_v3` : bande de spray 0,4-0,7, budget ×1,5 si destination non vue depuis 5 min ; option éteinte `max_syncs_per_minute=10` (H4) | v2 validée ; v3 en implémentation, prototype de la bande +5,5 pts (1 graine, run court), non simulée en vrai |
| `horizon` | `horizon_v2` : `useful_links_only` (H6) ; H2 et H3 rejetées. +10,16 ± 0,57 pts en 2 min, énergie ×0,87 | pas de v3 | v2 validée (small et medium) |
