# Comparaison v1/v2 en medium (12 déc. 2026)

> **Statut** : bilan du lancement medium (VM, 3-11 déc. 2026). Les six v2 de
> `docs/resultats/2026-12-01-optimisation-v2.md` sont confrontées à leur v1
> sur un site 2,5 fois plus grand que celui où elles ont été réglées, avec
> les graines 1 2 3. Les 33 runs ont abouti, aucun n'a échoué.
>
> **À retenir** : toutes les v2 gardent leur avantage en medium, et la
> plupart l'élargissent. Les quatre v2 du critère « latence OU énergie »
> passent encore L ou E sur chaque graine, et `dasfv_v2` / `spray_wait_v2`
> gagnent plus de livraison qu'en small (+22,2 et +10,4 points). En medium,
> `horizon` et `dasfv` v1 perdent beaucoup de livraison (82 % et 66 %) ;
> `gossip_a`, lui, livre encore 99 %.
>
> **Vérification** : les tableaux sont calculés depuis le CSV et le `.json`
> de l'archive par un script gardé hors du dépôt, dans le scratchpad de la
> session qui a écrit ce bilan. Ses moyennes et IC95 retombent sur ceux du
> `_resume.csv`. Les durées des runs viennent du journal du lancement sur la
> VM (`~/logs/medium_v1_v2.log`), qui n'est pas archivé.

## 1. Environnement

| | |
|---|---|
| Archive | `archives/2026-12-03_16-49-41_comparaison_medium.csv`, avec `_resume.csv` et `.json` (commitée en `8e7a4aa`) |
| Commit du code | `ff3de52` (`feat/algos-v2`, `git.dirty` = False, `status` vide) |
| Machine | VM, 12 cœurs, 47 Go, 10 workers. Lancé le 3 déc. à 16 h 49, fini le 11 déc. vers 23 h 26 (198 h 36 min) |
| Runs | 33, soit 11 algos (5 v1, 6 v2) × graines 1 2 3, sans bornes |

Commande :

```
python scripts/compare_algorithms.py --size medium --seeds 1 2 3 --duration 3600 \
    --algorithms gossip_a gossip_a_v2 gossip_a_v2_eco horizon horizon_v2 tide tide_v2 \
                 dasfv dasfv_v2 spray_wait spray_wait_v2 \
    --adoption 0.5 --reply-probability 0.5 --followup-probability 0.3 --gps-fix-failure 0.1 \
    --random-charge --schedule --churn \
    --set 'ble.carry_loss_bins=((0.5,0.0),(0.35,5.0),(0.15,10.0))' --workers 10
```

C'est le scénario de validation de l'optimisation v2 (adoption 0,5, même
bruit et mêmes options), sauf la taille du site :

| Champ | Small (validation v2) | Medium (ce lancement) |
|---|---|---|
| Festivaliers (`num_festivaliers`) | 4 000 | 10 000 |
| Site | 130 × 93 m | 205 × 146 m |
| Mobilité | `group` | `group` |
| Échauffement / mesure / prolongation | 2 700 / 3 600 / 1 800 s | idem |
| Graines | 42 1 2 3 | 1 2 3 |

À graine égale, tous les algos voient les mêmes messages : 13 522, 13 874 et
13 462 messages spontanés créés (graines 1, 2, 3).

## 2. Résultats par algorithme

Moyenne ± demi-largeur de l'IC à 95 % (Student, n = 3, t = 4,303).
Livraison et parts en %, latence et p95 en s, énergie algo en mAh par
téléphone (`avg_algo_energy_consumed_mah`).

| Algo | Livraison | ≤ 2 min | ≤ 10 min | Latence | p95 | Overhead | Énergie algo |
|---|---|---|---|---|---|---|---|
| `gossip_a` | 99,04 ± 0,05 | 26,2 ± 1,7 | 97,5 ± 0,6 | 215 ± 11 | 476 ± 36 | 464,1 ± 6,9 | 44,64 ± 0,27 |
| `gossip_a_v2` | 99,30 ± 0,04 | 36,4 ± 2,1 | 98,8 ± 0,2 | 171 ± 7 | 381 ± 17 | 326,3 ± 13,6 | 40,92 ± 0,31 |
| `gossip_a_v2_eco` | 99,06 ± 0,05 | 30,0 ± 1,7 | 96,6 ± 1,0 | 208 ± 13 | 495 ± 43 | 317,6 ± 19,2 | 28,33 ± 0,24 |
| `horizon` | 82,13 ± 0,36 | 11,8 ± 1,1 | 71,4 ± 0,6 | 344 ± 5 | 902 ± 19 | 495,8 ± 9,7 | 47,54 ± 0,43 |
| `horizon_v2` | 87,93 ± 0,75 | 16,2 ± 0,4 | 79,6 ± 1,5 | 302 ± 5 | 794 ± 43 | 452,1 ± 13,7 | 42,93 ± 0,36 |
| `tide` | 97,93 ± 0,42 | 26,0 ± 1,2 | 86,1 ± 0,7 | 308 ± 9 | 851 ± 20 | 216,7 ± 9,9 | 42,97 ± 0,29 |
| `tide_v2` | 98,23 ± 0,29 | 28,3 ± 1,5 | 89,9 ± 0,9 | 270 ± 13 | 745 ± 27 | 160,5 ± 5,3 | 22,91 ± 0,14 |
| `dasfv` | 66,46 ± 1,33 | 9,8 ± 0,4 | 40,4 ± 1,2 | 578 ± 19 | 1518 ± 6 | 38,8 ± 1,5 | 48,13 ± 0,21 |
| `dasfv_v2` | 88,60 ± 1,16 | 15,4 ± 0,6 | 63,5 ± 0,3 | 466 ± 6 | 1312 ± 52 | 29,3 ± 0,3 | 48,26 ± 0,18 |
| `spray_wait` | 82,30 ± 0,52 | 12,0 ± 0,5 | 50,2 ± 0,7 | 572 ± 4 | 1499 ± 11 | 10,7 ± 0,1 | 49,43 ± 0,20 |
| `spray_wait_v2` | 92,70 ± 0,77 | 23,4 ± 1,5 | 70,0 ± 1,3 | 415 ± 17 | 1299 ± 32 | 9,6 ± 0,1 | 14,57 ± 0,09 |

- Seuls `gossip_a` et ses v2 livrent plus de 99 %. `tide` suit à 98 % ;
  tous les autres v1 descendent sous 83 %.
- Aucun algo n'atteint l'objectif NICE « parfait » (≤ 2 min) pour plus d'un
  tiers des messages : le meilleur est `gossip_a_v2` (36,4 %).
- `gossip_a_v2` livre le plus de messages en 10 min ou moins (98,8 %), au
  coût d'un overhead 2 fois plus élevé que `tide_v2` (326 contre 161).
- `tide_v2` et `spray_wait_v2` consomment le moins d'énergie (22,9 et
  14,6 mAh par téléphone), soit 2 à 3 fois moins que le reste.

## 3. v2 contre v1

Écart apparié v2 − v1 graine par graine, moyenne ± IC95 (points pour la
livraison et les parts, s pour les latences, unités du CSV pour le reste).
Entre parenthèses : ≤ 2 min graine par graine (1 / 2 / 3), puis rapport des
moyennes v2 / v1.

| v2 | Livraison | ≤ 2 min (graines 1 / 2 / 3) | ≤ 10 min | Latence | p95 | Overhead | Énergie algo |
|---|---|---|---|---|---|---|---|
| `dasfv_v2` | +22,15 ± 1,24 | +5,5 ± 0,3 (+5,6 / +5,6 / +5,4) | +23,1 ± 1,4 | −112 ± 24 | −206 ± 52 (×0,86) | −9,5 ± 1,2 (×0,76) | +0,13 ± 0,04 (×1,00) |
| `spray_wait_v2` | +10,40 ± 0,35 | +11,4 ± 1,6 (+12,1 / +11,3 / +10,9) | +19,8 ± 1,2 | −157 ± 15 | −200 ± 21 (×0,87) | −1,1 ± 0,0 (×0,90) | −34,86 ± 0,29 (×0,29) |
| `tide_v2` | +0,30 ± 0,63 | +2,3 ± 0,4 (+2,5 / +2,1 / +2,3) | +3,8 ± 1,1 | −39 ± 3 | −106 ± 18 (×0,88) | −56,2 ± 4,6 (×0,74) | −20,06 ± 0,17 (×0,53) |
| `horizon_v2` | +5,80 ± 0,40 | +4,4 ± 1,5 (+4,2 / +3,9 / +5,1) | +8,2 ± 1,1 | −41 ± 4 | −108 ± 25 (×0,88) | −43,7 ± 5,2 (×0,91) | −4,61 ± 0,25 (×0,90) |
| `gossip_a_v2` | +0,26 ± 0,09 | +10,3 ± 0,5 (+10,5 / +10,1 / +10,2) | +1,3 ± 0,6 | −44 ± 7 | −95 ± 30 (×0,80) | −137,8 ± 17,8 (×0,70) | −3,72 ± 0,05 (×0,92) |
| `gossip_a_v2_eco` | +0,01 ± 0,08 | +3,9 ± 0,2 (+3,9 / +3,8 / +3,9) | −1,0 ± 0,6 | −7 ± 4 | +20 ± 16 (×1,04) | −146,5 ± 24,5 (×0,68) | −16,31 ± 0,10 (×0,63) |

Relu avec les critères de l'optimisation v2 (§3 de son bilan) :

- **Vague 1, critère livraison** : `dasfv_v2` (+22,15 points) et
  `spray_wait_v2` (+10,40) gagnent sur chaque graine, deux fois plus qu'en
  small (+11,29 et +5,48). Garde-fous tenus : overhead ×0,76 et ×0,90,
  énergie ×1,00 et ×0,29.
- **Vague 2, critère L (≤ 2 min, plus de 2 points sur chaque graine) ou E
  (énergie < ×0,90, en baisse sur chaque graine)** :
  - `tide_v2` passe L, de justesse (+2,1 à +2,5 points ; +3,82 en small), et
    E (×0,53).
  - `horizon_v2` passe L (+4,4). E échoue de peu : l'énergie baisse de
    9,7 % (×0,903), à peine moins que les 10 % requis. En small, elle
    passait L et E. Son gain en ≤ 2 min est moitié moindre qu'en small
    (+10,16), mais il gagne en plus 5,8 points de livraison.
  - `gossip_a_v2` passe L (+10,3, contre +4,44 sur l'unique graine du
    small) ; énergie ×0,92, pas E, comme en small.
  - `gossip_a_v2_eco` passe E (×0,63) et, en medium, L aussi (+3,9 points
    sur chaque graine). En small, il reculait de 1,05 point en ≤ 2 min,
    d'où l'`ALERTE LATENCE`. En medium, la règle ne joue pas : ≤ 2 min en
    hausse, p95 ×1,04 (seuil ×1,20). Il livre en revanche 1 point de moins
    en 10 min ou moins.
- Garde-fou de livraison (au plus 0,2 point sous la v1) : tenu par les six.

## 4. Ce qui change entre small et medium

Livraison des v1 et v2 validées, en small (validation v2, adoption 0,5,
graines 42 1 2 3) puis en medium (graines 1 2 3) :

| Algo | v1 small | v1 medium | v2 small | v2 medium |
|---|---|---|---|---|
| `tide` | 98,90 | 97,93 | 99,20 | 98,23 |
| `horizon` | 98,48 | 82,13 | 98,96 | 87,93 |
| `dasfv` | 84,79 | 66,46 | 96,08 | 88,60 |
| `spray_wait` | 90,31 | 82,30 | 95,79 | 92,70 |

`gossip_a` n'a pas de baseline de validation en small à l'adoption 0,5
(§6 d du bilan v2). Il n'est donc pas dans ce tableau.

- La densité est la même (environ 3 m² par personne), mais le site est plus
  grand : les messages ont plus de distance à parcourir. `horizon` souffre
  le plus (−16 points en v1). Hypothèse non vérifiée : ses vecteurs de
  distance, bornés à `horizon_hops` sauts, couvrent une plus petite part du
  site. `dasfv` et
  `spray_wait`, à budget de copies fixe, perdent 8 à 18 points.
- Les v2 amortissent cette perte : leur écart avec la v1 grandit en medium
  pour `horizon`, `dasfv` et `spray_wait`.
- `tide` et `gossip_a` tiennent : moins d'un point perdu pour `tide`, 99 %
  pour `gossip_a`.

## 5. Coût de calcul

Durée de chaque run (h, graines 1 / 2 / 3), sur 10 workers en parallèle :

| Algo | v1 | v2 |
|---|---|---|
| `gossip_a` | 173,3 / 176,8 / 172,5 | 162,0 / 165,3 / 161,3 (`_v2`) ; 102,8 / 107,9 / 106,8 (`_v2_eco`) |
| `horizon` | 16,7 / 16,3 / 16,5 | 16,8 / 16,5 / 16,4 |
| `tide` | 5,3 / 5,3 / 5,0 | 5,5 / 5,5 / 5,4 |
| `dasfv` | 5,6 / 5,4 / 5,3 | 5,7 / 5,2 / 5,5 |
| `spray_wait` | 4,0 / 3,8 / 4,1 | 3,9 / 3,8 / 4,1 |

- La famille `gossip_a` prend 88 % du temps de calcul : 1 329 h sur
  1 516 h. C'est elle qui fixe la durée du lancement (198 h).
- Pic de mémoire de tout le lancement : 39,9 Go (journal systemd de la
  VM). Le lancement est antérieur à la PR #54 : un worker gardait la
  mémoire de son plus gros run. Ce chiffre ne dit donc pas combien prend un
  run seul.

## 6. Limites

- Trois graines seulement : t = 4,303, les IC sont larges. Le sens des
  écarts v2 − v1 en ≤ 2 min et en énergie algo (critères L et E) est
  pourtant le même sur chaque graine, pour les six v2. Seule la livraison
  de `gossip_a_v2_eco` change de signe (−0,02 point à la graine 3, écart
  négligeable).
- Un seul scénario (adoption 0,5, mobilité `group`). Les réglages des v2
  ont été choisis en small : medium les valide hors de leur scénario de
  réglage, il ne les ré-optimise pas.
- La comparaison small / medium du §4 met côte à côte des graines
  différentes (42 1 2 3 contre 1 2 3).
