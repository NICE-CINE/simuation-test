# Optimisation v2 des algorithmes de routage (1er déc. 2026)

> **Statut** : bilan de la mission `feat/algos-v2` (30 nov. - 1er déc. 2026).
> Réglage, ablations et validation faits ; restent les points à trancher
> du §6. Démarche et tests : §11 et §12.
>
> **Vérification** : `final_check.py` recalcule chaque nombre de ce document
> depuis les CSV et `.json` des archives listées au §2. Il est gardé hors du
> dépôt, dans le scratchpad de la session qui a écrit ce bilan
> (`/private/tmp/claude-501/-Users-nils-Desktop-IMT-simu/d688bae3-7d71-4a8b-8460-ef8911afc765/scratchpad/final_check.py`).
> Les chiffres d'infrastructure (mémoire, coupures réseau, rythme des
> mesures du 30 nov.) viennent des relevés de l'orchestrateur sur la VM et
> ne sont pas archivés.

## 1. Résumé

- **Deux v2 créées et validées** : `dasfv_v2` et `spray_wait_v2`. Chacune
  est une sous-classe de la v1, qui reste intacte.
  - `dasfv_v2` : 84,79 → **96,08 %** de livraison en validation, +11,29 ±
    1,83 points, positif sur chaque graine. L'overhead baisse (×0,69) et
    l'énergie algo ne bouge pas (×1,00).
  - `spray_wait_v2` : 90,31 → **95,79 %**, +5,48 ± 0,98 points, positif sur
    chaque graine. L'overhead baisse un peu (×0,93) et l'énergie algo est
    divisée par 3,6 (44,33 → 12,27 mAh/tél.).
- **Trois algos arrêtés à la porte** : `gossip_a`, `tide` et `horizon`. Ils
  livrent déjà 99,58 %, 99,27 % et 99,19 % au réglage. Le gain de +1 point
  exigé est donc **arithmétiquement impossible** : le plafond reste sous
  1 point sur chaque graine (au plus 0,56, 0,75 et 0,92). Aucun code n'a été
  écrit pour eux.
- **Limite principale** : les gains des deux v2 reposent sur la découverte
  parfaite des voisins dans le simulateur. Ce sont des bornes hautes (§7).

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

**Contrôle de déterminisme** : dans chaque sweep, la variante qui remet
toutes les idées à leur valeur v1 redonne la baseline de réglage, colonne
par colonne et graine par graine. C'est vrai pour `dasfv` comme pour
`spray_wait`.

## 3. Critères

Ce sont ceux de l'utilisateur. Ils n'ont pas changé pendant la mission.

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
- `gossip_a` n'a pas de baseline de validation (§6 d).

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

c. **Autre critère pour `gossip_a`, `tide` et `horizon`.** Avec le critère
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
   baisse l'énergie algo de plus de 10 %, en baisse sur chaque graine.
   Garde-fous communs :
   - livraison pas plus de 0,2 point sous la v1 en moyenne ;
   - overhead et énergie algo ≤ ×1,20.

   Validation : `tide` et `horizon` sur le scénario de validation ;
   `gossip_a` sur le scénario de réglage avec la graine 42.

d. **Pas de baseline de validation pour `gossip_a`.** Un run à l'adoption
   0,5 dépasse 10 h. Celui de la graine 1 n'avait pas fini après 7 h 36, à
   6 500 s simulées sur 8 100. La cause probable est la synchronisation des
   jetons de purge (spec `gossip_a` §3.5). C'est sans effet sur la décision,
   prise au réglage. À lancer seulement si un nouveau critère le demande.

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
3. **La perte de port est estimée** : aucune mesure de banc derrière les
   bins (0 / 5 / 10 dB).
4. **Le scénario est réduit** : 3 600 s mesurées au lieu de 12 600 s, un
   seul site (`small`), 1 000 puis 2 000 téléphones.
5. **L'adoption est tirée par groupe d'amis entier**, à une seule valeur
   par scénario (0,25 puis 0,5) : pas de matrice d'adoption.
6. **Aucune validation contre des traces réelles** : mobilité, trafic et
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

**Total** : environ **15 h 45 d'occupation de la VM**, hors mesures du
30 nov. et hors le run `gossip_a` de validation abandonné. Les seuls temps
mesurés font 38,6 h de runs, dont l'essentiel en parallèle sur 12 cœurs.

## 10. Branches

- **`feat/algos-v2`**, poussée sur GitHub (`origin`). Elle contient tout :
  - specs et plans des 5 algos ;
  - baseline et archives ;
  - les merges de `feat/dasfv-v2` et `feat/spray_wait-v2`.
- **`feat/dasfv-v2` et `feat/spray_wait-v2`** : branches de travail de
  chaque v2, déjà fusionnées dans `feat/algos-v2`.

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
leur diagnostic, leur spec et leur plan. Leurs hypothèses sont prêtes si le
critère change (§6).

## 12. Tests et vérifications

**Tests unitaires** (219 lignes de tests ajoutées sur la branche) :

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

**Suite complète** : `pytest` (610 tests verts) et `ruff check .` (propre)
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
