# Optimisation v2 des algorithmes de routage (1er déc. 2026)

> **Statut** : bilan de la mission `feat/algos-v2` (30 nov. - 3 déc. 2026).
> **Cinq algos ont une v2 validée, en six classes** : `dasfv_v2` et
> `spray_wait_v2` (vague 1, 1er déc.), `gossip_a_v2`, `gossip_a_v2_eco`,
> `tide_v2` et `horizon_v2` (vague 2, 2-3 déc.). Réglage, ablations et
> validation faits ; restent les points à trancher du §6. Démarche et tests :
> §11 et §12.
>
> **Vérification** : `python scripts/check_optimisation_v2.py` recalcule
> chaque nombre de ce document depuis les CSV et `.json` des archives
> listées au §2 (aucune simulation, quelques secondes).
> Les chiffres d'infrastructure (mémoire, coupures réseau, rythme des
> mesures du 30 nov.) viennent des relevés de l'orchestrateur sur la VM et
> ne sont pas archivés.

## 1. Résumé

- **Cinq algos ont une v2 validée, en six classes**. Chacune est une
  sous-classe de la v1, qui reste intacte. Vague 1 (critère : livraison) :
  `dasfv_v2` et `spray_wait_v2`.
  - `dasfv_v2` : 84,79 → **96,08 %** de livraison en validation, +11,29 ±
    1,83 points, positif sur chaque graine. L'overhead baisse (×0,69) et
    l'énergie algo ne bouge pas (×1,00).
  - `spray_wait_v2` : 90,31 → **95,79 %**, +5,48 ± 0,98 points, positif sur
    chaque graine. L'overhead baisse un peu (×0,93) et l'énergie algo est
    divisée par 3,6 (44,33 → 12,27 mAh/tél.).
- **Vague 2 (critère : latence OU énergie, §3)** : `gossip_a`, `tide` et
  `horizon` avaient d'abord été arrêtés à la porte. Ils livrent déjà 99,58 %,
  99,27 % et 99,19 % au réglage : le gain de +1 point de livraison est
  **arithmétiquement impossible** (plafond sous 1 point sur chaque graine, au
  plus 0,56, 0,75 et 0,92). Le 1er déc., l'utilisateur a changé le critère.
  Chiffre clé de la validation, une ligne par algo (§4.4) :
  - `gossip_a_v2` (latence) : part livrée en ≤ 2 min 53,7 → 58,2 % (+4,44
    points), livraison inchangée (99,57 %), énergie algo ×0,92. Une seule
    graine (42, scénario de réglage).
  - `gossip_a_v2_eco` (énergie) : énergie algo 39,83 → 25,26 mAh/tél. (×0,63),
    pour −1,05 point en ≤ 2 min et −0,06 point de livraison. Une seule graine
    (42, scénario de réglage). L'utilisateur a choisi le 2 déc. de garder
    les deux versions.
  - `tide_v2` : énergie algo 38,33 → 17,60 mAh/tél. (×0,46), +3,82 ± 0,91
    points en ≤ 2 min, +0,30 point de livraison, overhead ×0,64.
  - `horizon_v2` : +10,16 ± 0,57 points en ≤ 2 min (23,1 → 33,3 %), +0,48
    point de livraison, énergie algo ×0,87, overhead ×0,89.
- **Limite principale** : les gains des v2 reposent sur la découverte
  parfaite des voisins dans le simulateur (vague 1 : H1 de chaque v2 ;
  vague 2 : H6 d'`horizon`, H2 de `tide`, B4 de `gossip_a`), et l'énergie
  de connexion sur des coûts estimés. Ce sont des bornes hautes (§7).

## 2. Scénarios

### 2.1 Pourquoi pas le scénario des sweeps du 22 nov.

Le scénario des sweeps du 22 nov. (4 000 téléphones, 12 600 s mesurées,
17 100 s simulées avec warm-up et cooldown) est hors budget. Sur le Mac,
ces sweeps ont été tués après 14 h 36 sans aucun run fini
(`docs/resultats/2026-11-30-resultats-tests.md`). Sur la VM, les mesures du
30 nov. donnaient un rythme de 0,16 à 0,5 s simulée par seconde, qui baisse
au fil du run, soit environ 400 h CPU pour les 60 runs prévus.

D'où deux réductions :

1. **Durée mesurée ramenée à 3 600 s**, avec un warm-up de 2 700 s et un
   cooldown de 1 800 s (le TTL), soit 8 100 s simulées.
2. **Population réduite par l'adoption**, pas par la foule. Les 4 000
   festivaliers du preset `small` restent sur le site : ils marchent et
   comptent dans la densité, donc dans la portée radio. Seule une partie
   d'entre eux a l'application.
   - Réglage : adoption 0,25, soit environ 1 000 téléphones.
   - Validation : adoption 0,5, soit environ 2 000 téléphones.

La perte de port est activée par
`--set 'ble.carry_loss_bins=((0.5,0.0),(0.35,5.0),(0.15,10.0))'`, avec les
valeurs estimées de `docs/radio/mesures.md`. Les défauts du code ne
changent pas.

### 2.2 Commande commune

```
--size small --duration 3600 --reply-probability 0.5 --followup-probability 0.3 \
    --gps-fix-failure 0.1 --random-charge --schedule --churn \
    --set 'ble.carry_loss_bins=((0.5,0.0),(0.35,5.0),(0.15,10.0))' \
    --adoption 0.25 (réglage) | --adoption 0.5 (validation)
```

Mobilité `group`, radio de foule du CLI, sans balises.

- **Graines** : 1 2 3 4 au réglage ; 42 1 2 3 en validation. La graine 42
  n'a jamais servi à régler.
- **Appariement** : à graine égale, la v1 et la v2 voient les mêmes
  messages. Il y a 1 918 / 1 789 / 1 731 / 1 719 messages spontanés au
  réglage, et 3 715 / 3 963 / 3 987 / 3 670 en validation. Le script vérifie
  que `messages_created` est identique entre v1 et v2 pour chaque graine de
  validation.
- **Machine** : VM, 12 cœurs, 47 Go, Python 3.13.

### 2.3 Archives

Toutes ont `git.dirty` = False et la même config de scénario (lue dans le
`.json`).

| Rôle | Archive | Commit | Adoption | Workers |
|---|---|---|---|---|
| Baseline v1, réglage (5 algos) | `archives/2026-11-30_12-08-26_comparaison_small.csv` | `f3dafcc` | 0,25 | 7 |
| Baseline v1, validation (`tide`, `spray_wait`, `horizon`, `dasfv`) | `archives/2026-11-30_17-59-16_comparaison_small.csv` | `89df970` | 0,5 | 11 |
| Ablation `dasfv_v2` (9 variantes × 4 graines) | `archives/2026-12-01_12-11-10_sweep_dasfv_v2.csv` | `943dc28` | 0,25 | 12 |
| Ablation `spray_wait_v2` (9 variantes × 4 graines) | `archives/2026-12-01_13-50-43_sweep_spray_wait_v2.csv` | `efd46c4` | 0,25 | 12 |
| Validation `dasfv_v2` (variante `defaults`) | `archives/2026-12-01_15-17-15_sweep_dasfv_v2.csv` | `6853678` | 0,5 | 4 |
| Validation `spray_wait_v2` | `archives/2026-12-01_16-30-50_comparaison_small.csv` | `8810b61` | 0,5 | 4 |
| Ablation `horizon_v2` (8 variantes × 4 graines) | `archives/2026-12-02_14-29-42_sweep_horizon_v2.csv` | `e699957` | 0,25 | 12 |
| Ablation `tide_v2` (12 variantes × 4 graines) | `archives/2026-12-02_18-24-59_sweep_tide_v2.csv` | `5d14c7c` | 0,25 | 12 |
| Confirmation `tide_v2` (3 variantes × 4 graines) | `archives/2026-12-02_22-24-02_sweep_tide_v2.csv` | `5d14c7c` | 0,25 | 12 |
| Ablation `gossip_a_v2` (6 variantes × 4 graines) | `archives/2026-12-02_20-26-50_sweep_gossip_a_v2.csv` | `ad66306` | 0,25 | 12 |
| Validation `gossip_a_v2`, `gossip_a_v2_eco` (+ `gossip_a` v1, graine 42 seule) | `archives/2026-12-02_22-56-29_comparaison_small.csv` | `4e88ec4` | 0,25 | 3 |
| Validation `horizon_v2` | `archives/2026-12-02_23-50-32_comparaison_small.csv` | `679e296` | 0,5 | 4 |
| Validation `tide_v2` | `archives/2026-12-03_09-04-24_comparaison_small.csv` | `37bc327` | 0,5 | 4 |

**Contrôle de déterminisme** : dans chaque sweep, la variante qui remet
toutes les idées à leur valeur v1 redonne la baseline de réglage, colonne
par colonne et graine par graine. C'est vrai pour `dasfv` comme pour
`spray_wait`.

## 3. Critères

Vague 1 (`dasfv`, `spray_wait`) : ce sont ceux de l'utilisateur, inchangés
pendant la vague. Vague 2 : critère différent, plus bas.

- **Métrique principale** : `delivery_ratio`, sur les messages spontanés.
- **Garde-fous** : `overhead` et énergie algo
  (`avg_algo_energy_consumed_mah`) à au plus +20 % de la v1 sur le même
  scénario. Les rapports sont des rapports de moyennes sur les 4 graines.
- **Règle d'ablation** : une règle est retenue si son gain moyen dépasse
  **1 point** de livraison **et** que le gain est **positif sur chaque
  graine** de réglage.
- **Validation** : moyenne ± demi-largeur de l'IC à 95 % (Student, n = 4,
  t = 3,182), et écart apparié v2 − v1 graine par graine. La décision est
  prise au réglage. Une validation négative aurait été rapportée « non
  confirmée », sans retoucher le code.
- **Rapportés aussi** : les objectifs NICE de latence. Ce sont les parts des
  messages **créés** livrés en 2 min au plus (parfait) et en 10 min au plus
  (acceptable).

### Vague 2 (`gossip_a`, `tide`, `horizon`)

Critère « latence OU énergie », tranché par l'utilisateur le 1er déc. 2026.
Une idée est gardée si elle passe **L** ou **E** :

- **L** : part livrée en ≤ 2 min en hausse de plus de 2 points en moyenne,
  positive sur chaque graine de réglage ;
- **E** : énergie algo en baisse de plus de 10 % (rapport de moyennes
  < ×0,90), en baisse sur chaque graine.

Garde-fous communs : livraison pas plus de 0,2 point sous la v1 en moyenne ;
overhead et énergie algo ≤ ×1,20. Un ensemble d'idées se juge **par retrait** :
chaque idée doit passer L ou E quand on la retire de l'ensemble.

Validation : `tide` et `horizon` sur le scénario de validation (adoption
0,5, graines 42 1 2 3), critère complet graine par graine ; `gossip_a` sur
le scénario de réglage avec la graine 42 seule (une graine : sens du gain
seulement, pas d'IC).

**Règle `ALERTE LATENCE`** (décidée par l'orchestrateur pendant les
relectures) : si un ensemble n'est retenu que sur **E** et que, contre la v1,
sa part en ≤ 2 min recule de 2 points ou plus, ou que son p95 monte d'au
moins ×1,20, le script de verdict s'arrête et l'utilisateur décide. Elle a
joué pour `gossip_a` (§5.4).

## 4. Résultats v1 / v2

Unités : livraison et parts en %, latence moyenne en s, overhead en
transmissions en plus par message livré, énergie algo en mAh par
téléphone. Moyenne ± IC95.

### 4.1 Validation (adoption 0,5, graines 42 1 2 3)

| Algo | Version | Livraison | ≤ 2 min | ≤ 10 min | Latence | Overhead | Énergie algo |
|---|---|---|---|---|---|---|---|
| `dasfv` | v1 | 84,79 ± 2,27 | 20,9 ± 1,8 | 63,2 ± 3,2 | 428 ± 23 | 32,40 ± 0,82 | 41,73 ± 0,56 |
| `dasfv` | **v2** | **96,08 ± 0,53** | 29,6 ± 2,1 | 82,1 ± 1,3 | 316 ± 13 | 22,26 ± 0,97 | 41,61 ± 0,68 |
| `spray_wait` | v1 | 90,31 ± 1,30 | 19,9 ± 1,2 | 63,3 ± 1,1 | 469 ± 11 | 9,95 ± 0,06 | 44,33 ± 0,33 |
| `spray_wait` | **v2** | **95,79 ± 0,53** | 36,5 ± 1,5 | 79,0 ± 1,7 | 323 ± 15 | 9,28 ± 0,07 | 12,27 ± 0,58 |

Écart apparié v2 − v1, en points pour les parts et en unités pour le
reste. Graines dans l'ordre 42 / 1 / 2 / 3 :

| Algo | Livraison | Par graine | ≤ 2 min | ≤ 10 min | Latence | Overhead | Énergie algo |
|---|---|---|---|---|---|---|---|
| `dasfv` | **+11,29 ± 1,83** | **+10,26** / +11,88 / +12,62 / +10,41 | +8,76 ± 1,45 | +18,93 ± 2,18 | −112 ± 20 | −10,14 (×0,69) | −0,13 (×1,00) |
| `spray_wait` | **+5,48 ± 0,98** | **+5,38** / +5,15 / +6,37 / +5,01 | +16,57 ± 0,60 | +15,75 ± 1,79 | −147 ± 14 | −0,67 (×0,93) | −32,07 (×0,28) |

- La graine 42, jamais vue au réglage, donne +10,26 et +5,38 points : le
  même ordre que les autres.
- Le gain de `dasfv_v2` est plus grand qu'au réglage (+5,46). La v1 perd
  7 points quand l'adoption double (91,79 → 84,79 %), alors que la v2 tient
  (97,25 → 96,08 %).
- Les deux garde-fous tiennent largement : aucune métrique de coût
  n'augmente.

### 4.2 Réglage (adoption 0,25, graines 1 2 3 4)

Les lignes v2 sont celles de l'ablation qui ont la même combinaison que les
défauts finaux. `dasfv_v2` correspond à la ligne H1 + H2 (k=4), et
`spray_wait_v2` à la ligne H1. Il n'y a pas eu de run de confirmation : le
code final n'a tourné qu'en validation.

| Algo | Version | Livraison | Écart par graine (1 / 2 / 3 / 4) | ≤ 2 min | ≤ 10 min | Latence | Overhead | Énergie algo |
|---|---|---|---|---|---|---|---|---|
| `dasfv` | v1 | 91,79 ± 1,49 | | 27,5 ± 3,2 | 74,1 ± 2,5 | 361 ± 19 | 41,16 ± 1,43 | 41,13 ± 0,56 |
| `dasfv` | **v2** | **97,25 ± 1,12** | +6,00 / +5,25 / +5,83 / +4,77 (moy. +5,46 ± 0,89) | 34,3 ± 2,7 | 85,9 ± 3,0 | 285 ± 30 | 24,57 ± 1,05 (×0,60) | 40,46 ± 0,42 (×0,98) |
| `spray_wait` | v1 | 91,39 ± 1,13 | | 21,6 ± 1,3 | 67,1 ± 2,2 | 433 ± 19 | 10,10 ± 0,11 | 43,21 ± 0,87 |
| `spray_wait` | **v2** | **95,95 ± 0,65** | +4,74 / +4,97 / +3,93 / +4,60 (moy. +4,56 ± 0,72) | 37,2 ± 2,3 | 80,4 ± 2,8 | 307 ± 22 | 9,32 ± 0,05 (×0,92) | 11,20 ± 0,58 (×0,26) |

### 4.3 Les trois algos arrêtés à la porte (v1 seule)

Le plafond vaut `100 − livraison` : c'est le gain maximal possible.

| Algo | Scénario | Livraison | Par graine | Plafond moy. (min) | ≤ 2 min | ≤ 10 min | Latence | Overhead | Énergie algo |
|---|---|---|---|---|---|---|---|---|---|
| `gossip_a` | réglage | 99,58 ± 0,19 | 99,64 / 99,44 / 99,54 / 99,71 | **0,42 (0,29)** | 49,2 ± 2,6 | 99,3 ± 0,1 | 143 ± 6 | 486,14 ± 24,77 | 39,45 ± 0,69 |
| `tide` | réglage | 99,27 ± 0,03 | 99,27 / 99,27 / 99,25 / 99,30 | **0,73 (0,70)** | 53,2 ± 2,6 | 95,9 ± 1,2 | 166 ± 16 | 99,19 ± 0,92 | 38,80 ± 0,71 |
| `horizon` | réglage | 99,19 ± 0,19 | 99,17 / 99,16 / 99,08 / 99,36 | **0,81 (0,64)** | 30,5 ± 1,8 | 97,4 ± 0,4 | 198 ± 10 | 184,72 ± 8,69 | 43,01 ± 0,94 |
| `tide` | validation | 98,90 ± 0,52 | 99,11 / 98,97 / 98,42 / 99,10 (42 / 1 / 2 / 3) | 1,10 (0,89) | 45,1 ± 2,2 | 93,1 ± 1,3 | 207 ± 14 | 152,81 ± 2,76 | 38,33 ± 0,38 |
| `horizon` | validation | 98,48 ± 0,55 | 98,82 / 98,11 / 98,27 / 98,72 (42 / 1 / 2 / 3) | 1,52 (1,18) | 23,1 ± 2,2 | 94,3 ± 1,4 | 243 ± 14 | 329,07 ± 17,43 | 42,32 ± 0,38 |

- En validation, le plafond de `tide` et `horizon` dépasse un peu 1 point
  (1,10 et 1,52 en moyenne). La décision se prend au réglage, où il reste
  sous 1 point sur chaque graine. Et la part rattrapable par le routage est
  bien plus petite que le plafond (§5.3).
- `gossip_a` n'a pas de baseline de validation à l'adoption 0,5 (§6 d) : la vague 2 le compare à la graine 42 du scénario de réglage (§4.4).

### 4.4 Vague 2 (`gossip_a`, `tide`, `horizon`)

Mêmes unités qu'au §4. Livraison et parts en %, latence et p95 en s,
overhead en transmissions en plus par message livré, énergie algo en mAh par
téléphone. Moyenne ± IC95 sur les graines 1 2 3 4 (réglage) ou 42 1 2 3
(validation). Entre parenthèses : rapport à la v1 (moyennes) et écart de la
part ≤ 2 min par graine. Dans chaque sweep, la variante v1 redonne la baseline
de réglage colonne par colonne et graine par graine.

#### 4.4.1 Réglage (ablation, adoption 0,25, graines 1 2 3 4)

**`gossip_a`** : `archives/2026-12-02_20-26-50_sweep_gossip_a_v2.csv`, 6
variantes. B4 = `reserved_dst_slots` (v1 : 0), B1 = `link_choice="least_recent"`
(v1 : `"nearest"`).

| Variante | Livraison | ≤ 2 min | Écart ≤ 2 min (par graine) | ≤ 10 min | Latence | p95 | Overhead | Énergie algo | Décision |
|---|---|---|---|---|---|---|---|---|---|
| v1 | 99,58 ± 0,19 | 49,2 ± 2,6 | — | 99,3 ± 0,1 | 143 ± 6 | 347 ± 21 | 486,14 ± 24,77 | 39,45 ± 0,69 |  |
| B4=1 (gossip_a_v2) | 99,68 ± 0,11 | 54,8 ± 2,4 | +5,57 (+5,16 / +3,86 / +7,22 / +6,05) | 99,4 ± 0,3 | 130 ± 8 | 325 ± 17 | 408,44 ± 14,87 (×0,84) | 36,20 ± 0,62 (×0,92) | passe L : `gossip_a_v2` |
| B4=3 | 99,67 ± 0,24 | 46,6 ± 3,0 | −2,61 (−3,86 / −4,30 / −1,21 / −1,05) | 99,1 ± 0,3 | 153 ± 8 | 376 ± 8 | 292,32 ± 8,50 (×0,60) | 24,19 ± 0,44 (×0,61) | passe E, ALERTE LATENCE |
| B1 | 99,71 ± 0,23 | 50,4 ± 2,0 | +1,20 (+1,15 / +0,34 / +2,31 / +0,99) | 99,4 ± 0,2 | 141 ± 6 | 341 ± 23 | 514,45 ± 20,61 (×1,06) | 39,84 ± 0,83 (×1,01) | aucun gain |
| B4=1 + B1 | 99,72 ± 0,31 | 55,4 ± 3,1 | +6,17 (+5,27 / +4,53 / +7,16 / +7,74) | 99,6 ± 0,4 | 127 ± 7 | 316 ± 6 | 470,58 ± 22,50 (×0,97) | 36,96 ± 0,81 (×0,94) | B1 ajoutée à B4=1 : +0,60 point, échec |
| B4=3 + B1 (gossip_a_v2_eco) | 99,58 ± 0,28 | 49,0 ± 1,1 | −0,24 (−0,68 / −0,73 / +1,62 / −1,16) | 99,1 ± 0,3 | 147 ± 5 | 362 ± 18 | 355,71 ± 18,90 (×0,73) | 25,14 ± 0,55 (×0,64) | passe E : `gossip_a_v2_eco` |

**`tide`** : `archives/2026-12-02_18-24-59_sweep_tide_v2.csv` (12 variantes) et
confirmation `archives/2026-12-02_22-24-02_sweep_tide_v2.csv` (3 variantes, 12
runs). H2 = `passive_dst_links_only`, H3 = `reinjection_schedule_s=(60,120,600)`
(v1 : 180, 360, 1200), H4 = `max_syncs_per_minute=None` (v1 : 5, ou 10 en
variante), H5 = `dial_link_cap=3` (v1 : aucun). Dans les CSV, la ligne
`defaults` est H2+H3+H4+H5 ; l'ensemble retenu H2+H3+H5 est la variante
`max_syncs_per_minute=5`.

| Variante | Livraison | ≤ 2 min | Écart ≤ 2 min (par graine) | ≤ 10 min | Latence | p95 | Overhead | Énergie algo | Décision |
|---|---|---|---|---|---|---|---|---|---|
| v1 | 99,27 ± 0,03 | 53,2 ± 2,6 | — | 95,9 ± 1,2 | 166 ± 16 | 525 ± 53 | 99,19 ± 0,92 | 38,80 ± 0,71 |  |
| H2 seule | 99,32 ± 0,24 | 50,7 ± 2,6 | −2,54 (−2,50 / −2,52 / −2,60 / −2,56) | 95,4 ± 1,0 | 176 ± 14 | 548 ± 37 | 92,51 ± 2,80 (×0,93) | 36,54 ± 0,60 (×0,94) | aucun critère |
| H3 seule | 99,27 ± 0,18 | 54,2 ± 0,7 | +0,97 (−0,57 / +1,84 / +2,02 / +0,58) | 96,4 ± 1,2 | 155 ± 7 | 473 ± 59 | 108,81 ± 1,41 (×1,10) | 38,91 ± 0,72 (×1,00) | aucun critère |
| H4 seule | 99,33 ± 0,26 | 54,6 ± 2,6 | +1,31 (+1,20 / +0,84 / +2,20 / +0,99) | 96,1 ± 1,6 | 162 ± 17 | 518 ± 68 | 102,09 ± 2,24 (×1,03) | 38,81 ± 0,66 (×1,00) | aucun critère |
| H5 seule | 99,13 ± 0,27 | 53,2 ± 3,3 | −0,00 (−0,57 / −1,57 / +2,08 / +0,06) | 96,0 ± 1,5 | 165 ± 20 | 515 ± 55 | 72,44 ± 2,53 (×0,73) | 20,49 ± 0,40 (×0,53) | passe E |
| H4 (10/min) seule | 99,27 ± 0,14 | 55,0 ± 1,1 | +1,70 (+0,36 / +2,40 / +3,12 / +0,93) | 95,7 ± 1,9 | 162 ± 15 | 530 ± 82 | 101,78 ± 1,43 (×1,03) | 38,82 ± 0,68 (×1,00) | aucun critère |
| H2+H3+H4+H5 | 99,42 ± 0,26 | 55,8 ± 4,2 | +2,58 (+4,17 / +1,45 / +3,47 / +1,22) | 97,1 ± 1,0 | 148 ± 17 | 448 ± 79 | 80,80 ± 2,55 (×0,81) | 18,77 ± 0,26 (×0,48) | H4 rejetée par retrait |
| **H2+H3+H5 (retenue)** | 99,41 ± 0,40 | 54,7 ± 3,4 | +1,47 (+1,36 / +0,00 / +2,60 / +1,92) | 97,0 ± 1,0 | 150 ± 19 | 445 ± 86 | 77,75 ± 3,11 (×0,78) | 18,83 ± 0,19 (×0,49) | **retenue (E)** |
| H3+H5 (sans H2) | 99,40 ± 0,28 | 54,7 ± 2,0 | +1,44 (+0,73 / +1,23 / +2,95 / +0,87) | 97,1 ± 0,8 | 150 ± 15 | 433 ± 56 | 82,22 ± 1,32 (×0,83) | 20,97 ± 0,14 (×0,54) |  |
| H2+H5 (sans H3) | 99,37 ± 0,15 | 52,4 ± 3,7 | −0,86 (−0,26 / −2,35 / −0,23 / −0,58) | 96,1 ± 1,7 | 167 ± 24 | 505 ± 84 | 67,71 ± 2,63 (×0,68) | 17,97 ± 0,33 (×0,46) |  |
| H2+H3 (sans H5) | 99,38 ± 0,30 | 52,6 ± 2,5 | −0,67 (−1,15 / −1,06 / −0,23 / −0,23) | 96,4 ± 1,8 | 158 ± 16 | 482 ± 90 | 103,79 ± 3,15 (×1,05) | 37,35 ± 0,69 (×0,96) |  |
| H3+H4+H5 (sans H2) | 99,46 ± 0,23 | 55,9 ± 2,3 | +2,64 (+2,09 / +2,24 / +3,52 / +2,73) | 97,0 ± 1,0 | 148 ± 16 | 439 ± 53 | 84,82 ± 1,95 (×0,86) | 20,97 ± 0,23 (×0,54) |  |
| H2+H4+H5 (sans H3) | 99,25 ± 0,20 | 52,9 ± 3,9 | −0,35 (−1,04 / −2,29 / +0,64 / +1,28) | 95,7 ± 1,6 | 169 ± 26 | 525 ± 84 | 70,19 ± 2,82 (×0,71) | 18,04 ± 0,29 (×0,46) |  |
| H2+H3+H5 + H4 à 10 | 99,49 ± 0,32 | 56,9 ± 2,8 | +3,69 (+3,28 / +2,74 / +5,43 / +3,32) | 97,3 ± 1,3 | 142 ± 21 | 434 ± 89 | 80,72 ± 2,34 (×0,81) | 18,84 ± 0,32 (×0,49) |  |
| H2+H3+H4 (sans H5) | 99,48 ± 0,19 | 55,5 ± 3,3 | +2,27 (+1,36 / +0,89 / +3,18 / +3,66) | 96,8 ± 1,3 | 149 ± 16 | 461 ± 83 | 106,71 ± 3,27 (×1,08) | 37,34 ± 0,52 (×0,96) |  |

**`horizon`** : `archives/2026-12-02_14-29-42_sweep_horizon_v2.csv`, 8
variantes. H6 = `useful_links_only`, H2 = `announce_load_share=0.1`,
H3 = `fair_truncation`. La ligne `defaults` du CSV est la v1.

| Variante | Livraison | ≤ 2 min | Écart ≤ 2 min (par graine) | ≤ 10 min | Latence | p95 | Overhead | Énergie algo | Décision |
|---|---|---|---|---|---|---|---|---|---|
| v1 | 99,19 ± 0,19 | 30,5 ± 1,8 | — | 97,4 ± 0,4 | 198 ± 10 | 442 ± 36 | 184,72 ± 8,69 | 43,01 ± 0,94 |  |
| **H6 `useful_links_only`** | 99,33 ± 0,36 | 45,4 ± 3,8 | +14,92 (+11,84 / +17,27 / +13,69 / +16,87) | 98,8 ± 0,6 | 149 ± 5 | 324 ± 7 | 154,13 ± 9,34 (×0,83) | 31,24 ± 1,07 (×0,73) | **retenue (L+E)** |
| H2 `announce_load_share` | 98,82 ± 0,23 | 26,2 ± 2,4 | −4,33 (−4,22 / −4,36 / −5,03 / −3,72) | 95,6 ± 0,7 | 225 ± 8 | 518 ± 25 | 168,24 ± 8,68 (×0,91) | 42,28 ± 0,88 (×0,98) | rejetée (garde-fou livraison) |
| H3 `fair_truncation` | 98,97 ± 0,43 | 26,1 ± 0,8 | −4,37 (−5,06 / −3,91 / −3,76 / −4,77) | 97,2 ± 1,1 | 208 ± 11 | 450 ± 29 | 181,80 ± 8,62 (×0,98) | 42,83 ± 0,84 (×1,00) | rejetée (garde-fou livraison) |
| H6 + H3 | 99,27 ± 0,29 | 38,3 ± 3,3 | +7,73 (+4,85 / +8,11 / +7,80 / +10,18) | 98,6 ± 0,7 | 163 ± 8 | 346 ± 24 | 152,86 ± 13,64 (×0,83) | 31,48 ± 1,13 (×0,73) | H3 non retenue |
| H6 + H2 | 99,19 ± 0,73 | 41,5 ± 3,9 | +11,02 (+7,77 / +11,85 / +10,57 / +13,90) | 98,1 ± 0,7 | 165 ± 11 | 382 ± 17 | 138,02 ± 17,01 (×0,75) | 30,03 ± 1,24 (×0,70) | H2 non retenue |
| H2 + H3 | 98,44 ± 0,19 | 22,5 ± 2,8 | −8,01 (−8,29 / −7,04 / −9,47 / −7,21) | 94,4 ± 1,0 | 245 ± 14 | 565 ± 43 | 165,15 ± 14,01 (×0,89) | 42,18 ± 0,89 (×0,98) | rejetées |
| H6 + H2 + H3 | 99,05 ± 0,43 | 35,2 ± 3,4 | +4,69 (+1,77 / +5,37 / +4,39 / +7,21) | 97,6 ± 0,8 | 189 ± 12 | 445 ± 37 | 140,31 ± 11,13 (×0,76) | 32,73 ± 1,17 (×0,76) | H2 et H3 non retenues |

#### 4.4.2 Validation, v1 → v2

`tide` et `horizon` : adoption 0,5, graines 42 1 2 3
(`archives/2026-12-03_09-04-24_comparaison_small.csv` et
`archives/2026-12-02_23-50-32_comparaison_small.csv`). `gossip_a_v2` et
`gossip_a_v2_eco` : **une seule graine** (42), scénario de réglage (adoption
0,25), `archives/2026-12-02_22-56-29_comparaison_small.csv` : pas d'IC. À graine
égale la v1 et la v2 voient les mêmes messages (le script le vérifie).

| Algo | Version | Livraison | ≤ 2 min | ≤ 10 min | Latence | p95 | Overhead | Énergie algo |
|---|---|---|---|---|---|---|---|---|
| gossip_a | v1 | 99,57 | 53,7 | 99,4 | 134 | 333 | 496,42 | 39,83 |
| **gossip_a_v2** | **v2** | **99,57** | 58,2 | 99,3 | 125 | 329 | 403,27 | 36,49 |
| gossip_a | v1 | 99,57 | 53,7 | 99,4 | 134 | 333 | 496,42 | 39,83 |
| **gossip_a_v2_eco** | **v2** | **99,51** | 52,7 | 99,1 | 140 | 355 | 359,16 | 25,26 |
| tide | v1 | 98,90 ± 0,52 | 45,1 ± 2,2 | 93,1 ± 1,3 | 207 ± 14 | 643 ± 49 | 152,81 ± 2,76 | 38,33 ± 0,38 |
| **tide_v2** | **v2** | **99,20 ± 0,32** | 48,9 ± 2,3 | 95,6 ± 1,3 | 175 ± 16 | 524 ± 70 | 97,32 ± 5,07 | 17,60 ± 0,46 |
| horizon | v1 | 98,48 ± 0,55 | 23,1 ± 2,2 | 94,3 ± 1,4 | 243 ± 14 | 570 ± 39 | 329,07 ± 17,43 | 42,32 ± 0,38 |
| **horizon_v2** | **v2** | **98,96 ± 0,37** | 33,3 ± 2,1 | 97,3 ± 0,8 | 190 ± 6 | 423 ± 15 | 291,81 ± 12,39 | 36,69 ± 0,43 |

Écart apparié v2 − v1 (points pour les parts, unités pour le reste ; entre
parenthèses : rapport v2 / v1 ; ≤ 2 min par graine dans l'ordre 42 / 1 / 2 / 3) :

| Algo | Livraison | ≤ 2 min | ≤ 10 min | Latence | p95 | Overhead | Énergie algo |
|---|---|---|---|---|---|---|---|
| `gossip_a_v2` | +0,00 | +4,44 (+4,44) | −0,12 | −9,11 | −4,39 (×0,99) | −93,15 (×0,81) | −3,35 (×0,92) |
| `gossip_a_v2_eco` | −0,06 | −1,05 (−1,05) | −0,37 | +6,21 | +21,48 (×1,06) | −137,26 (×0,72) | −14,57 (×0,63) |
| `tide_v2` | +0,30 ± 0,21 | +3,82 ± 0,91 (+3,36 / +4,64 / +3,54 / +3,73) | +2,50 ± 0,47 | −31,68 ± 4,03 | −119,18 ± 29,48 (×0,81) | −55,49 ± 3,61 (×0,64) | −20,72 ± 0,37 (×0,46) |
| `horizon_v2` | +0,48 ± 0,34 | +10,16 ± 0,57 (+10,34 / +10,37 / +10,31 / +9,62) | +3,04 ± 1,05 | −52,63 ± 8,61 | −146,88 ± 33,64 (×0,74) | −37,26 ± 11,44 (×0,89) | −5,63 ± 0,44 (×0,87) |

- `tide_v2` et `horizon_v2` : le critère complet est confirmé graine par graine
  (L et E, garde-fous tenus). La graine 42, jamais vue au réglage, donne
  +3,36 points en ≤ 2 min pour `tide_v2` (énergie algo ×0,45) et +10,34 pour
  `horizon_v2`.
- `gossip_a_v2` passe L (énergie ×0,92, en baisse mais au-dessus du seuil ×0,90 : pas E) ; `gossip_a_v2_eco` passe E
  (×0,63) avec −1,05 point en ≤ 2 min, sans `ALERTE LATENCE` contre la v1
  (seuils : −2 points, p95 ×1,20 ; p95 ×1,06).
- Aucun garde-fou n'est touché : aucun overhead ni énergie algo au-dessus de
  la v1.

#### 4.4.3 Graphiques (validation ; gossip : graine 42, scénario de réglage)

Barres grises : v1. Barres bleues : v2. Les six v2 y figurent (les deux de la
vague 1 incluses) ; la v1 de `gossip_a` est commune à ses deux v2.

```mermaid
---
config:
  themeVariables:
    xyChart:
      plotColorPalette: "#8a94a6, #2a6fbb"
---
xychart-beta
    title "Part des messages livrés en 2 min au plus (%), v1 contre v2"
    x-axis ["dasfv v1", "dasfv_v2", "spray_wait v1", "spray_wait_v2", "gossip_a v1", "gossip_a_v2", "gossip_a_v2_eco", "tide v1", "tide_v2", "horizon v1", "horizon_v2"]
    y-axis "Livrés en 2 min au plus (% des messages créés)" 0 --> 60
    bar [20.9, 0, 19.9, 0, 53.7, 0, 0, 45.1, 0, 23.1, 0]
    bar [0, 29.6, 0, 36.5, 0, 58.2, 52.7, 0, 48.9, 0, 33.3]
```

```mermaid
---
config:
  themeVariables:
    xyChart:
      plotColorPalette: "#8a94a6, #2a6fbb"
---
xychart-beta
    title "Énergie algo par téléphone (mAh), v1 contre v2"
    x-axis ["dasfv v1", "dasfv_v2", "spray_wait v1", "spray_wait_v2", "gossip_a v1", "gossip_a_v2", "gossip_a_v2_eco", "tide v1", "tide_v2", "horizon v1", "horizon_v2"]
    y-axis "Énergie algo (mAh par téléphone)" 0 --> 50
    bar [41.7, 0, 44.3, 0, 39.8, 0, 0, 38.3, 0, 42.3, 0]
    bar [0, 41.6, 0, 12.3, 0, 36.5, 25.3, 0, 17.6, 0, 36.7]
```

Valeurs : celles des tables du §4.1 et du §4.4.2, arrondies au dixième
(`scripts/check_optimisation_v2.py` les recalcule).

## 5. Règles retenues et rejetées

### 5.1 `dasfv_v2`

Ablation `archives/2026-12-01_12-11-10_sweep_dasfv_v2.csv`, graines 1 à 4.
Écart en points contre la v1 (91,79 %).

- **H1** `hold_when_destination_seen` : le porteur qui entend la
  destination garde sa copie.
- **H2** `k_min` : plancher du budget de copies (4 ou 8, contre 2 en v1).
- **H3** : réinjection d'un budget par la source sans ack.

| Variante | Livraison | Écart moyen | Par graine | Overhead | Énergie algo | ≤ 2 min | ≤ 10 min | Sauts | Décision |
|---|---|---|---|---|---|---|---|---|---|
| H1 seule | 96,17 ± 1,85 | +4,38 | +5,42 / +3,69 / +4,22 / +4,19 | ×0,54 | ×0,97 | 32,2 | 83,5 | 4,66 | candidate |
| H2 `k_min=4` seule | 93,30 ± 2,31 | +1,51 | +1,82 / +1,01 / +0,98 / +2,21 | ×1,07 | ×1,00 | 27,7 | 75,9 | 8,52 | candidate |
| H2 `k_min=8` seule | 97,63 ± 0,94 | +5,84 | +6,73 / +5,98 / +5,66 / +5,00 | **×1,63** | ×1,01 | 35,8 | 86,4 | 8,48 | rejetée (overhead) |
| H3 seule | 98,07 ± 0,65 | +6,28 | +6,83 / +7,27 / +5,83 / +5,18 | **×1,78** | ×1,01 | 28,7 | 86,7 | 7,14 | rejetée (overhead) |
| **H1 + H2 (k=4)** | **97,25 ± 1,12** | **+5,46** | +6,00 / +5,25 / +5,83 / +4,77 | ×0,60 | ×0,98 | 34,3 | 85,9 | 4,73 | **retenue** |
| H1 + H3 | 98,70 ± 0,28 | +6,91 | +7,46 / +7,83 / +6,99 / +5,35 | ×1,09 | ×1,02 | 31,8 | 91,3 | 4,00 | H3 non candidate |
| H2 + H3 | 98,55 ± 0,11 | +6,76 | +7,19 / +7,49 / +6,99 / +5,35 | ×1,93 | ×1,01 | 29,2 | 88,4 | 7,26 | H3 non candidate |
| H1 + H2 + H3 | 98,91 ± 0,25 | +7,12 | +7,66 / +7,71 / +7,22 / +5,88 | ×1,19 | ×1,02 | 33,6 | 92,5 | 4,13 | H3 non candidate |

Interactions dans C = {H1, H2 k=4} : chaque idée reste si C bat « C moins
elle » de plus d'1 point en moyenne et sur chaque graine.

- Pour H1 (C contre H2 seule) : +3,96 (+4,17 / +4,25 / +4,85 / +2,56).
- Pour H2 (C contre H1 seule) : +1,08 (+0,57 / +1,57 / +1,62 / +0,58).

Les deux restent. **Défauts de `dasfv_v2`** :
`hold_when_destination_seen=True` et `k_min=4`. H3 est retirée du code.

### 5.2 `spray_wait_v2`

Ablation `archives/2026-12-01_13-50-43_sweep_spray_wait_v2.csv`, graines
1 à 4. Le plan est factoriel complet ; une idée se juge **par retrait**.

- **H1** `useful_links_only` : un porteur dont toutes les copies attendent
  ne compose que vers ses destinations.
- **H2** `delivery_acks` : acks de livraison du moteur.
- **H3** `focus_min_gain_s` : la dernière copie passe à un contact qui a vu
  la destination plus récemment (60 s ; 300 s en variante).

| Variante | Livraison | Écart contre v1 | Par graine | Overhead | Énergie algo | ≤ 2 min | ≤ 10 min |
|---|---|---|---|---|---|---|---|
| **H1** | **95,95 ± 0,65** | **+4,56** | +4,74 / +4,97 / +3,93 / +4,60 | ×0,92 | ×0,26 | 37,2 | 80,4 |
| H2 | 91,49 ± 1,28 | +0,09 | +0,83 / −0,06 / −0,58 / +0,17 | ×0,94 | ×0,99 | 22,2 | 67,4 |
| H3 | 96,27 ± 0,88 | +4,88 | +4,85 / +4,81 / +4,10 / +5,76 | ×6,28 | ×0,98 | 32,8 | 82,8 |
| H1 + H2 | 95,80 ± 1,31 | +4,41 | +5,06 / +4,25 / +3,99 / +4,36 | ×0,71 | ×0,18 | 36,7 | 79,1 |
| H1 + H3 | 98,76 ± 0,43 | +7,37 | +6,93 / +7,83 / +6,64 / +8,09 | ×5,60 | ×0,34 | 51,9 | 92,5 |
| H2 + H3 | 97,17 ± 0,47 | +5,78 | +5,74 / +6,20 / +5,20 / +5,99 | ×4,34 | ×0,96 | 34,5 | 85,0 |
| H1 + H2 + H3 | 98,43 ± 0,65 | +7,04 | +6,47 / +7,71 / +6,76 / +7,21 | ×2,89 | ×0,19 | 47,2 | 91,1 |
| H1 + H2 + H3 (300 s) | 98,14 ± 0,93 | +6,75 | +6,41 / +6,71 / +6,07 / +7,80 | ×2,06 | ×0,18 | 44,0 | 89,9 |

Décision, par retraits successifs :

1. **H2 rejetée.** Retirée de H1 + H2 + H3, elle fait −0,33 point
   (−0,47 / −0,11 / +0,12 / −0,87).
2. **Dans H1 + H3**, les deux idées passent la règle par retrait :
   - H1 : +2,49 (+2,09 / +3,02 / +2,54 / +2,33) ;
   - H3 : +2,81 (+2,19 / +2,85 / +2,72 / +3,49).
3. **H3 rejetée sur le garde-fou.** H1 + H3 fait +7,37 points contre la v1,
   mais avec un overhead ×5,60, bien au-delà de ×1,20. Retirer H3 est ce
   qui baisse le plus l'overhead : même à 300 s et avec les acks, il reste
   à ×2,06.
4. **H1 seule passe contre la v1** : +4,56, positif sur chaque graine,
   overhead ×0,92, énergie algo ×0,26.

**Défaut de `spray_wait_v2`** : `useful_links_only=True`. H2 et H3 sont
retirées du code.

### 5.3 Ce que disent les diagnostics des algos arrêtés à la porte

- **`gossip_a`** (spec `docs/superpowers/specs/2026-11-30-gossip_a-v2-design.md`) :
  tous les messages perdus ont une destination partie (churn) avant
  l'expiration. La moitié au moins avaient plus de 600 copies : la part
  rattrapable par le routage est probablement proche de 0.
- **`tide`** (spec `…/2026-11-30-tide-v2-design.md`) : la plupart des
  non-livrés n'ont jamais eu un porteur à portée du destinataire à un
  relevé. Le gain qu'un routage peut aller chercher est d'environ
  0,05 point.
- **`horizon`** (spec `…/2026-11-30-horizon-v2-design.md`) : les annonces
  prennent 30,6 % du temps d'antenne. 99 % des vecteurs sont tronqués, et le
  champ ignore la destination pour 64 % des porteurs à 2-5 sauts.
  Sa marge est sur la part ≤ 2 min (30,5 %), pas sur la livraison.

### 5.4 `gossip_a_v2` et `gossip_a_v2_eco`

Ablation `archives/2026-12-02_20-26-50_sweep_gossip_a_v2.csv`, graines 1 à 4
(tableau du §4.4.1). Écart en points contre la v1 (≤ 2 min : 49,2 %).

- **B4** `reserved_dst_slots` : au plus `max_links - B4` liens vers des
  non-destinataires, donc des places gardées pour les destinations. Elles
  ne le sont que pour les **messages propres** du
  porteur : GOSSIP-A adresse anonymement, un relais ne sait pas à qui est
  une copie qu'il porte (décision de l'orchestrateur en relecture). Sans
  plafond de liens, aucune réserve n'est faite.
  - B4 = 1 : ≤ 2 min +5,57 points (+5,16 / +3,86 / +7,22 / +6,05), passe
    L ; overhead ×0,84, énergie algo ×0,92, livraison +0,10.
  - B4 = 3 : énergie algo ×0,61 (baisse sur 4 graines sur 4), passe E, mais
    ≤ 2 min −2,61 points : **`ALERTE LATENCE`**, arrêt, l'utilisateur décide.
- **B1** `link_choice="least_recent"` : les places restantes vont d'abord
  aux pairs sans lien récent (tri par ancienneté du dernier lien, puis
  distance). Seule : +1,20 point en ≤ 2 min, énergie ×1,01 : aucun gain.
  Ajoutée à B4 = 1 : +0,60 point, overhead ×1,15 : aucun gain.
  Ajoutée à B4 = 3 : ≤ 2 min +2,37 points (+3,18 / +3,58 / +2,83 / −0,12),
  mais overhead ×1,22 et une graine négative : **B1 échoue au test de
  retrait** (de justesse).
- **Décision de l'utilisateur, le 2 déc. : garder deux versions.**
  - `gossip_a_v2` : B4 = 1 (latence). Défauts `reserved_dst_slots=1`,
    `link_choice="nearest"`.
  - `gossip_a_v2_eco` : B4 = 3 + B1 (énergie), B1 gardée malgré l'échec de
    justesse. Contre la v1 : ≤ 2 min −0,24 point, énergie ×0,64, overhead
    ×0,73, p95 ×1,04. Contre `gossip_a_v2` : ≤ 2 min −5,81 points, énergie
    ×0,69.
- Validation : voir le §4.4.2 (graine 42 seule).

### 5.5 `tide_v2`

Ablation `archives/2026-12-02_18-24-59_sweep_tide_v2.csv` et confirmation
`archives/2026-12-02_22-24-02_sweep_tide_v2.csv` (tableau du §4.4.1). Seule,
aucune idée ne passe L ; H5 passe E.

- **H2** `passive_dst_links_only` : retenue, mais pour l'énergie. Seule :
  ≤ 2 min −2,54 points, énergie ×0,94. Retirée de H2+H3+H5 : énergie
  ×0,898 en moyenne ; par graine (1 / 2 / 3 / 4) : ×0,899 / ×0,905 / ×0,894 /
  ×0,893, soit −9,5 % pour la graine 2. Baisse sur chaque graine : la règle
  est respectée, mais H2 est au seuil, passe E de justesse.
- **H3** `reinjection_schedule_s=(60,120,600)` : retenue. Seule : +0,97 point
  (−0,57 sur une graine). Retirée de H2+H3+H5 : ≤ 2 min +2,32 points (+1,62 /
  +2,35 / +2,83 / +2,50), passe L, énergie ×1,05.
- **H5** `dial_link_cap=3` : retenue. Seule : énergie ×0,53, livraison −0,14.
  Retirée de H2+H3+H5 : ≤ 2 min +2,14 points, énergie ×0,50, passe L et E.
- **H4** `max_syncs_per_minute=None` : **rejetée**. Seule : +1,31 point ; à
  10 par minute : +1,70 ; retirée de H2+H3+H4+H5 : +1,11 (−0,70 sur une
  graine). Elle ne passe pas L par retrait.
- **Ensemble retenu H2+H3+H5** : ≤ 2 min +1,47 point, énergie ×0,49 (baisse
  sur 4 graines sur 4), overhead ×0,78, livraison +0,14 : retenu sur
  **E** au réglage. Le sweep de confirmation (12 runs : l'ensemble moins H2,
  moins H3, moins H5) donne les trois retraits ci-dessus. Validation : L et E
  (§4.4.2).

### 5.6 `horizon_v2`

Ablation `archives/2026-12-02_14-29-42_sweep_horizon_v2.csv` (tableau du
§4.4.1). Contre la v1 (≤ 2 min : 30,5 %).

- **H6** `useful_links_only` : **retenue**, seule. ≤ 2 min +14,92 points
  (+11,84 / +17,27 / +13,69 / +16,87), énergie ×0,73, overhead ×0,83,
  livraison +0,14 : passe L et E. Retirée de H6+H2+H3 : +12,69 points.
- **H2** `announce_load_share=0.1` : **rejetée**. Seule : ≤ 2 min −4,33
  points, livraison −0,37 (garde-fou de livraison, −0,2 point).
- **H3** `fair_truncation` : **rejetée**. Seule : ≤ 2 min −4,37 points,
  livraison −0,23 (garde-fou).
- Retraits dans H6+H2+H3 : H2 apporte −3,05 points, H3 −6,34 : aucune ne
  passe L ni E.
- **H1 et H5** : retirées en relecture, avant tout code.
- Défaut de `horizon_v2` : `useful_links_only=True`.

## 6. Points à trancher par l'utilisateur

a. **`dasfv` : H3 avec H1.**
   - H3 dépasse le garde-fou seule (overhead ×1,78). Elle le passe dès
     qu'elle est combinée à H1, qui supprime la plupart des relais :
     - H1 + H3 : +6,91 points à ×1,09 ;
     - H1 + H2 + H3 : +7,12 points à ×1,19.
   - La règle « candidate seule d'abord » du plan l'a écartée. La
     reprendre (+1,44 et +1,65 point au-dessus de la v2 actuelle, au réglage)
     demande de changer la méthode, puis un sweep de confirmation et une
     validation.

b. **`spray_wait` : H2 et H3.**
   - **H2 (acks)** ne gagne pas en livraison, mais elle baisse l'énergie
     algo. Ajoutée à H1, elle donne ×0,68, soit −32 % (11,20 → 7,58 mAh/tél.),
     et overhead ×0,77, pour −0,15 point (+0,31 / −0,73 / +0,06 / −0,23).
     C'est le cas que le spec demandait de signaler (baisse d'énergie de
     plus de 20 % sur une idée rejetée).
   - **H3 (focus)** ajoute environ +2,8 points (H1 + H3 : 98,76 %), mais
     l'overhead passe à ×5,6.
   - À garder si l'énergie ou la livraison comptent plus que l'overhead
     en transmissions.

c. **[Traité] Autre critère pour `gossip_a`, `tide` et `horizon`.** Avec le critère
   actuel, rien n'est possible. Les specs listent déjà des candidats si le
   critère change :
   - **part ≤ 2 min** :
     - `tide` H4 (`max_syncs_per_minute`) ;
     - `horizon` H3 (`fair_truncation`) ;
     - `gossip_a`, dont les pertes de latence se font au dernier saut ;
   - **énergie algo à livraison égale** : `tide` H2 ;
   - **part ≤ 10 min** : `tide` H3.

   **Tranché le 1er déc. 2026** : critère « latence OU énergie » pour ces
   trois algos. Une idée est gardée si elle gagne plus de 2 points de part
   livrée en ≤ 2 min, positif sur chaque graine de réglage, OU si elle
   baisse l'énergie algo de plus de 10 % en moyenne et baisse sur chaque graine.
   Garde-fous communs :
   - livraison pas plus de 0,2 point sous la v1 en moyenne ;
   - overhead et énergie algo ≤ ×1,20.

   Validation : `tide` et `horizon` sur le scénario de validation ;
   `gossip_a` sur le scénario de réglage avec la graine 42.
   Résultats : §4.4 et §5.4 à §5.6.

d. **[Traité] Pas de baseline de validation pour `gossip_a`.** Un run à l'adoption
   0,5 dépasse 10 h. Celui de la graine 1 n'avait pas fini après 7 h 36, à
   6 500 s simulées sur 8 100. La cause probable est la synchronisation des
   jetons de purge (spec `gossip_a` §3.5). C'est sans effet sur la décision,
   prise au réglage. À lancer seulement si un nouveau critère le demande.
   **Traité** : `gossip_a` a été validé au réglage, à la graine 42, par choix
   de l'utilisateur (§4.4.2). **Le scénario adoption 0,5 reste non fait pour
   `gossip_a`.**

e. **Liens composés à l'aveugle vers des voisins qui auraient servi.**
   - H6 d'`horizon` (`useful_links_only`) abandonne aussi les liens vers les
     voisins qui auraient servi (`met_dst`, focus) : seules les destinations
     visibles sont composées. H2 de `tide` abandonne de même les liens vers
     des îlots. Les pertes éventuelles de livraison sont dans les chiffres
     du §4.4 (livraison +0,48 et +0,30 point en validation).
   - Gardé tel quel : filtrer sur ce que ces voisins « auraient fait »
     serait un oracle, le porteur ne le sait pas.

## 7. Limites

1. **Les gains des deux v2 reposent sur la découverte parfaite du
   simulateur.**
   - Chaque téléphone connaît à chaque seconde tous ses voisins à portée, et
     reconnaît le destinataire parmi eux sans délai ni coût. C'est la
     limite n° 2 de `docs/revue/2026-11-12-realisme.md`, « non traitée » au
     §7 de cette revue.
   - Les deux règles retenues s'appuient précisément là-dessus :
     - H1 de `dasfv_v2` garde la copie dès que le porteur « entend » la
       destination ;
     - H1 de `spray_wait_v2` ne compose que vers les destinations visibles.
   - Un vrai téléphone découvre ses voisins avec retard et en rate.
     **+11,3 et +5,5 points sont donc des bornes hautes**, à confirmer avec
     un modèle de découverte (scan BLE intermittent, annonces perdues).
2. **L'énergie algo est dominée par les connexions**, dont les coûts sont
   estimés (`docs/energie/consommation.md`).
   - La division par 3,6 de `spray_wait_v2` vient de liens qui ne s'ouvrent
     plus ; elle hérite de cette estimation.
3. **Les gains de la vague 2 reposent aussi sur la découverte parfaite
   des voisins** : H6 d'`horizon`, H2 de `tide` et B4 de `gossip_a`
   choisissent leurs liens d'après des voisins connus à la seconde et sans
   coût. Là aussi, ce sont des bornes hautes. L'énergie de connexion, qui
   domine l'énergie algo des trois (§4.4), repose sur des coûts estimés
   (`docs/energie/consommation.md`) ; les divisions d'énergie (`tide_v2`
   ×0,46, `gossip_a_v2_eco` ×0,63) en héritent. La validation de
   `gossip_a` tient sur une graine.
4. **La perte de port est estimée** : aucune mesure de banc derrière les
   bins (0 / 5 / 10 dB).
5. **Le scénario est réduit** : 3 600 s mesurées au lieu de 12 600 s, un
   seul site (`small`), 1 000 puis 2 000 téléphones.
6. **L'adoption est tirée par groupe d'amis entier**, à une seule valeur
   par scénario (0,25 puis 0,5) : pas de matrice d'adoption.
7. **Aucune validation contre des traces réelles** : mobilité, trafic et
   radio restent des modèles.

## 8. Incidents

- **Aucun OOM.** Pics mémoire des lancements, lus dans `journalctl --user`
  (la VM n'expose pas `dmesg`) : de 0,5 à 9,7 Go.
  - 9,7 Go pour la baseline de validation à 11 workers ;
  - 2,5 Go pour le sweep `dasfv_v2` ;
  - 1,5 Go pour le sweep `spray_wait_v2`.
- **Deux coupures réseau de la VM le 30 nov.**, sans reboot : vers
  12 h 40-15 h 05, puis vers 15 h 40-17 h 58. Les runs sous `tmux` ont
  survécu.
- **Pas de `rsync` sur la VM** : la synchro s'est faite par `git push`
  (remote `vm`).
- **Bug d'archivage corrigé** (`8659198`) : toute archive était marquée
  `dirty`, à cause des fichiers d'`archives/` eux-mêmes.
- **Colonnes ajoutées** (`f3dafcc`) : parts livrées en ≤ 2 min et ≤ 10 min,
  énergie algo par téléphone.
- **Limite d'API** : elle a interrompu des agents. Ils ont été repris sans
  perte.

Vague 2 :

- **Limite d'API de 5 h** atteinte vers 13 h le 2 déc. : trois agents
  relancés après la levée, sans perte.
- **Deux revues de code** (plugin `code-review`) ont trouvé des points
  importants, corrigés avant validation :
  - `horizon` : les bornes étaient exclues du filtre (corrigé), doc corrigée ;
  - `gossip_a` : pas de réserve de places sans plafond de liens ; fiche
    `gossip_a_v2_eco.md` ajoutée.
- **`tide`** : la revue n'a donné que de la doc et le script de verdict.
- **Aucun OOM** pendant la vague 2 (pics en §9).

## 9. Temps de calcul VM

Les sweeps ont une colonne `wall_s` par run : ces durées sont **mesurées**.
Les comparaisons n'en ont pas : leurs durées sont des **estimations** de
l'orchestrateur. Le temps écoulé des sweeps est borné par l'écart entre
les horodatages des archives, les lancements s'étant enchaînés.

| Lancement | Runs | Temps écoulé | Somme des runs | Source |
|---|---|---|---|---|
| Mesures de rythme (30 nov.) | — | non chiffré | — | orchestrateur |
| Baseline v1 réglage | 20 | ~3 h | — | estimation |
| Diagnostics (`gossip_a`, `tide`, `horizon`, `spray_wait`, `dasfv`) | — | ~1 h 30 | — | estimation |
| Baseline v1 validation (sans `gossip_a`) | 16 | ~5 h 40 | — | estimation |
| Sweep `dasfv_v2` | 36 | ≤ 1 h 40 (12 h 11 → 13 h 50) | 18,97 h (run moy. 32 min, max 37 min) | `wall_s` |
| Sweep `spray_wait_v2` | 36 | ≤ 1 h 27 (13 h 50 → 15 h 17) | 14,87 h (run moy. 25 min, max 27 min) | `wall_s` |
| Validation `dasfv_v2` | 4 | ≈ 1 h 13 (run max 4 357 s) | 4,73 h | `wall_s` |
| Validation `spray_wait_v2` | 4 | ≈ 1 h 15 | — | estimation |

Vague 2 (lancements enchaînés un par un, chacun dans un
`systemd-run --scope -p MemoryMax=36G`, chacun dans son worktree VM). Temps
écoulé : écart entre les horodatages des archives. Somme des runs : `wall_s`
(sweeps seulement).

| Lancement | Runs | Temps écoulé | Somme des runs | Pic mémoire |
|---|---|---|---|---|
| Ablation `horizon` | 32 | 3 h 55 (14 h 29 → 18 h 24) | 43,2 h | 8,1 Go |
| Ablation `tide` | 48 | 2 h 02 (18 h 24 → 20 h 26) | 23,8 h | 2,9 Go |
| Ablation `gossip_a` | 24 | 1 h 58 (20 h 26 → 22 h 24) | 22,2 h | 4,4 Go |
| Confirmation `tide` | 12 | 0 h 32 (22 h 24 → 22 h 56) | 6,2 h | 2,6 Go |
| Validation `gossip_a` | 3 | 0 h 54 (22 h 56 → 23 h 50) | — | 1 Go |
| Validation `horizon` | 4 | 4 h 13 (23 h 50 → 04 h 03) | — | 5,7 Go |
| Validation `tide` | 4 | 1 h 09 (09 h 04 → 10 h 13, 3 déc.) | — | 2,7 Go |

**Total vague 2** : **14 h 43 d'occupation de la VM** (du 2 déc. 14 h 29 au
3 déc. 04 h 03, plus la validation `tide`), soit 30 h 28 avec la vague 1.

**Total vague 1** : environ **15 h 45 d'occupation de la VM**, hors mesures du
30 nov. et hors le run `gossip_a` de validation abandonné. Les seuls temps
mesurés font 38,6 h de runs, dont l'essentiel en parallèle sur 12 cœurs.

## 10. Branches

- **`feat/algos-v2`**, poussée sur GitHub (`origin`). Elle contient tout :
  - specs et plans des 5 algos ;
  - baseline et archives ;
  - les merges de `feat/dasfv-v2` et `feat/spray_wait-v2`.
- **`feat/dasfv-v2` et `feat/spray_wait-v2`** : branches de travail de
  chaque v2, déjà fusionnées dans `feat/algos-v2`.
- **Vague 2** : `feat/gossip_a-v2`, `feat/tide-v2` et `feat/horizon-v2`,
  fusionnées dans `feat/algos-v2` (commits de merge `62b2fa0`, `69bbedf` et
  `7ba04c1`). 644 tests verts après la fusion. Les worktrees sont conservés.

## 11. Démarche

La mission s'est déroulée en six phases, enchaînées sans pause. Un
orchestrateur a confié chaque tâche à un agent séparé et lancé lui-même
toutes les simulations sur la VM : une seule à la fois, dans tmux, sous
`systemd-run --scope -p MemoryMax=36G`.

| Phase | Ce qui a été fait | Livrable |
|---|---|---|
| 0. Préparation | Branche `feat/algos-v2`. Reprise de `scripts/sweep_routing.py` (`9410e8f`). Mesure du rythme et du pic RAM de chaque algo sur la VM. Choix des scénarios de réglage et de validation (§2), perte de port activée par `--set`. | `5a67f3d` |
| 1. Bilan et baseline v1 | Bilan des tests existants. Ajout des parts livrées en ≤ 2 et ≤ 10 min au rapport (`f3dafcc`). Correction du drapeau `dirty` des archives (`8659198`). Baselines v1 : réglage (graines 1 à 4) et validation (42, 1, 2, 3 ; sans `gossip_a`, plus de 10 h par run). | `docs/resultats/2026-11-30-resultats-tests.md`, `docs/resultats/2026-11-30-baseline-v1.md` |
| 2. Conception | Pour chaque algo : un run de diagnostic de la v1 pour trouver où se perdent les messages, puis une spec de design (hypothèses H1, H2…, chacune chiffrée), puis un plan tâche par tâche. Chaque plan commence par une **porte** (Task 0) : continuer seulement si +1 point reste atteignable. | `docs/superpowers/specs/2026-11-30-*-v2-design.md`, `docs/superpowers/plans/2026-11-30-*-v2.md` |
| 3. Relecture | Un relecteur indépendant par plan, au plus deux tours, avec un verdict `APPROUVÉ` ou `À CORRIGER` (voir §12). | plans corrigés en place |
| 4. Implémentation et ablation | Pour `dasfv` et `spray_wait`, les deux seuls à passer la porte : sous-classe v2 dans un worktree séparé, une idée = un paramètre du constructeur. Puis un sweep d'ablation de 9 variantes × 4 graines (tout activé, chaque idée seule, chaque idée retirée). Les idées qui échouent au critère sont retirées du code. | `feat/dasfv-v2`, `feat/spray_wait-v2`, fusionnées |
| 5. Validation et bilan | Chaque v2 retenue est relancée sur le scénario de validation (adoption 0,5, graines 42, 1, 2, 3, dont 42 jamais vue au réglage). Un vérificateur indépendant contrôle le tout, puis ce bilan est rédigé. | ce document |

Les trois algos arrêtés à la porte (`gossip_a`, `tide`, `horizon`) ont
leur diagnostic, leur spec et leur plan. Leurs hypothèses étaient prêtes si
le critère changeait ; il a changé le 1er déc. (§6 c).

**Vague 2** (2-3 déc.), même méthode, avec le critère « latence OU énergie » :

1. **Plans révisés par trois agents** (un par algo), pour le nouveau
   critère.
2. **Relecture indépendante en deux tours** de chaque plan : c'est là que
   la règle `ALERTE LATENCE` et la restriction de B4 aux messages propres
   ont été décidées.
3. **Implémentation par des agents, dans un worktree par algo**
   (`feat/gossip_a-v2`, `feat/tide-v2`, `feat/horizon-v2`), une idée = un
   paramètre du constructeur.
4. **Choix du modèle par tâche**, à la demande de l'utilisateur : Opus pour la
   conception et les relectures, Sonnet pour l'implémentation et les docs,
   Haiku pour les mises à jour mécaniques.
5. **Ablations puis validations** sur la VM (§2, §4.4, §9), une à la fois.
6. **Revues de code** par le plugin `code-review` (§8).
7. **Fusion** dans `feat/algos-v2` avec le skill
   `finishing-a-development-branch` (§10).

## 12. Tests et vérifications

**Tests unitaires** (617 lignes ajoutées dans les 9 fichiers de `tests/` sur toute la branche, `git diff --stat main..HEAD -- tests/`) :

- `tests/test_routing_dasfv_v2.py` (5 tests) :
  - toutes les règles coupées redonnent `dasfv` ;
  - le registre construit `dasfv_v2` ;
  - le porteur qui entend la destination garde sa copie ;
  - la garde cesse quand la destination n'est plus à portée ;
  - plancher de 4 copies dans la foule.
- `tests/test_routing_spray_wait_v2.py` (8 tests) :
  - `useful_links_only=False` redonne la v1 au rapport près ;
  - les défauts activent les idées retenues et changent le run ;
  - le registre transmet `--spray-initial-copies` ;
  - une fois toutes les copies en attente, seules les destinations sont appelées ;
  - l'ordre de base est gardé pendant le spray ;
  - un message tout juste créé compte comme en spray ;
  - un buffer vide n'appelle personne.
- `tests/test_routing_gossip_a_v2.py` (15 fonctions de test, 17 cas avec le
  paramétrage), `tests/test_routing_tide_v2.py` (7 fonctions, 7 cas) et
  `tests/test_routing_horizon_v2.py` (8 fonctions, 10 cas) : vague 2. Chacun
  vérifie que toutes les idées coupées redonnent la v1, que le registre et
  `sweep_routing.py` construisent la classe, puis chaque idée dans sa
  condition d'effet (places réservées, liens vers les non-destinataires,
  réinjection dès 60 s, plafond de liens, liens inutiles d'un porteur en
  attente) et hors condition.
- `tests/test_archive.py` : les fichiers non suivis sous `archives/` ne
  marquent plus le run `dirty`.
- `tests/test_metrics.py` : parts livrées en ≤ 2 et ≤ 10 min.
- `tests/test_sweep_routing.py` : le script de sweep (variantes, archive).

Pendant la phase 4, chaque idée a eu son test avant d'être activée. Le
relecteur de code a vérifié que chaque test échoue bien quand on retire la
règle qu'il couvre. Le test de réinjection de `dasfv_v2`, par exemple,
passait aussi sans la règle et a été corrigé au tour 2. Les tests des idées
rejetées (H3 de `dasfv`, H2 et H3 de `spray_wait`) ont été retirés avec
leur code.

**Suite complète** : `pytest` (610 tests verts après la vague 1, 644 après
la fusion de la vague 2) et `ruff check .` (propre)
passent à chaque commit et sur la tête de branche.

**Non-régression v1** :

- `git diff 89df970 HEAD` est vide sur les fichiers des algos v1 et du
  moteur.
- La variante v1 de chaque sweep redonne la baseline v1 au dernier chiffre,
  graine par graine.

**Relectures** :

- Plans `dasfv` et `spray_wait` : `À CORRIGER` au tour 1 (12 et 9 points :
  méthode d'ablation, chiffres, RAM), puis `APPROUVÉ` au tour 2.
- Plans `gossip_a`, `tide` et `horizon` : la porte et l'arrêt ont été jugés
  justes dès le tour 1. Il ne restait que des retouches de texte, faites en
  place.

**Vérification finale** : un vérificateur indépendant a recalculé, depuis
les CSV et `.json` des archives, chaque chiffre de ce bilan, des fiches et
des specs. Il a aussi relu les décisions et relancé les tests. Il a trouvé
deux écarts mineurs dans la doc (47,3 % au lieu de 47,2 %, une section de
résultats manquante), corrigés en `f804e62`. Toutes les archives de la
mission sont `dirty: False`.
