# Résultats des tests de routage archivés (état au 30 nov. 2026)

> **Statut** : bilan écrit le 30 nov. 2026 sur la branche `feat/algos-v2`
> (commit `8659198`), sans lancer aucune simulation : tout vient des
> archives de `archives/`, de leurs `.json` et des logs des sweeps du
> 22 nov.
>
> **À retenir** : tous les résultats chiffrés ci-dessous viennent de runs
> faits au commit `57bb86b` (21 oct. 2026), **avant la PR #51** (`471d99d`,
> 19 nov. 2026). Ils simulent l'ancienne radio (portée fixe de 30 m, aléa
> tiré à chaque appel, reconnexion immédiate) et ne sont **pas comparables**
> aux runs à venir (§5). Les sweeps du 22 nov., eux, tournaient avec la
> nouvelle radio, mais n'ont produit aucun résultat (§3).
>
> **Vérification** : chaque nombre du document est recalculé par
> `rapport_check.py` (gardé hors du dépôt, dans le scratchpad de la session
> qui a écrit ce bilan) depuis les CSV, les `.json` et les logs ; les
> tableaux chiffrés sont recopiés tels quels de sa sortie, et
> `rapport_check.py --verify` contrôle que chaque nombre du texte en sort.

## 1. Environnement de test

### Archives utilisées

| Archive | Commit | Avant PR #51 | dirty | `status` | `diff` | Machine | Graines (CLI) | Algos (CLI) | Lignes CSV |
|---|---|---|---|---|---|---|---|---|---|
| `2026-10-21_20-02-59_comparaison_small` | `57bb86b` | oui | oui | 22 non suivis dont son `.json` | vide | VM | 1 2 3 4 5 | toutes | 12 |
| `2026-10-22_19-27-31_comparaison_small` | `57bb86b` | oui | oui | 24 non suivis dont son `.json` | vide | VM | 1 2 3 4 5 | toutes | 12 |
| `2026-10-23_22-31-01_comparaison_small` | `57bb86b` | oui | oui | 26 non suivis dont son `.json` | vide | VM | 1 2 3 4 5 | toutes | 12 |
| `2026-10-24_12-20-39_comparaison_small` | `57bb86b` | oui | oui | 28 non suivis dont son `.json` | vide | VM | 1 2 3 4 5 | toutes | 51 |
| `2026-10-28_19-38-57_comparaison_small` | `57bb86b` | oui | oui | 31 non suivis dont son `.json` | vide | VM | 4 5 | toutes | 30 |
| `2026-11-03_19-04-21_comparaison_small` | `57bb86b` | oui | oui | 34 non suivis dont son `.json` | vide | VM | 1 2 3 4 5 | gossip_a | 5 |
| `2026-11-22_21-30-58_comparaison_small` | `57bb86b` | oui | oui | 38 non suivis dont son `.json` | vide | VM | 3 5 | bitchat, horizon | aucun CSV |
| `2026-11-24_09-49-58_comparaison_small` | `57bb86b` | oui | oui | 40 non suivis dont son `.json` | vide | VM | 3 5 | bitchat, horizon | 4 |
| `2026-11-22_14-23-59_sweep_dasfv` | `9410e8f` | non | oui | 1 non suivis | vide | Mac (`simu-sweep`) | 1 2 3 | dasfv | aucun CSV |
| `2026-11-22_14-24-01_sweep_tide` | `9410e8f` | non | oui | 1 non suivis | vide | Mac (`simu-sweep`) | 1 2 3 | tide | aucun CSV |
| `2026-11-22_14-24-03_sweep_spray_wait` | `9410e8f` | non | oui | 1 non suivis | vide | Mac (`simu-sweep`) | 1 2 3 | spray_wait | aucun CSV |

La fusion `2026-10-28_fusion_comparaison_small.csv` (et son `_resume.csv`)
n'a pas de `.json` : c'est un assemblage fait à la main de lignes des
archives ci-dessus (provenance au §2.1).

**Commit.** Les huit comparaisons sont au commit `57bb86b` (merge de la
PR #50, 21 oct. 2026), ancêtre de `471d99d` : elles simulent l'ancien
moteur. Leur config résolue le confirme : `ble.body_loss_db`,
`ble.shadowing_coherence_s`, `ble.reconnect_backoff_s` et
`ble.carry_loss_bins` n'y figurent pas (clés inexistantes à ce commit), ce
qui est le critère de `docs/radio/mesures.md` §8. Les sweeps du 22 nov.
sont au commit `9410e8f`, qui contient la PR #51 mais pas la PR #52
(`37c0884`) : nouvelle radio, sans perte de port.

**Machine.**

- Les huit comparaisons viennent de la même copie de travail : la liste
  `status` de chaque `.json` contient celle du précédent, et la dernière
  contient `run_bh.log` et `run_bh2.log` à la racine (avec `run_s45.log`,
  `run_gossip.log`, `compare_2026-10-08_10-33.log`, `index.html`,
  `profile.prof`). Aucun de ces fichiers n'existe dans le dépôt du Mac, et
  `archive_dir` vaut `archives` (relatif) : c'est la VM. La VM servait donc
  déjà depuis au moins le 21 oct.
- Les trois sweeps ont tourné sur le Mac : `archive_dir` absolu
  (`/Users/nils/Desktop/IMT/simu/archives`), lancés depuis le worktree
  `/Users/nils/Desktop/IMT/simu-sweep` (branche `feat/sweep-routing`), dont le
  seul fichier non suivi est `sweep-logs/`.

### Scénario commun des comparaisons

Les `.json` des huit comparaisons ont la même `SimulationConfig` résolue, à
la graine de départ près (`random_seed`, qui vaut la première graine de la
liste).

- **Site** : `small`, 130 × 93 m = 12 090 m², 4 000 festivaliers (3,02 m²
  par personne), adoption complète.
- **Mobilité** : `group` (groupes d'amis menés par `PoiMobility`, points
  d'intérêt de la zone dense), programme des scènes (`--schedule`), churn
  (arrivées et départs étalés).
- **Trafic** : 0 à 4 messages/h par personne, 1 000 à 3 800 o, TTL
  1 800 s et 8 sauts, réponses 0,5, relances 0,3, messages de rendez-vous
  manqué (défaut), échec de fix GPS 0,1, bruit GPS 5 m.
- **Énergie** : charge de départ aléatoire (`--random-charge`), batterie
  4 500 mAh.
- **Temps** : durée mesurée 12 600 s, warm-up 2 700 s, cooldown 1 800 s
  (le TTL), soit 17 100 s simulées.
- **Graines** : 1 à 5.
- **Balises** : aucune (`beacons.count` = 0 ; `--beacon-count 6` est ignoré
  sans `--with-beacons`).
- **Radio** : ancienne radio par défaut. Le téléphone porte à 30,3 m
  (−10 dBm, exposant 2,7, aléa σ = 4 dB tiré à chaque appel), la balise à
  59,9 m (sans objet ici). Débit 31 000 o/s par radio, 6 liens simultanés,
  connexion prête en 12 s, fermée après 30 s sans échange, tampon de
  100 messages.

## 2. Résultats

### 2.1 Provenance du tableau principal

`2026-10-28_fusion_comparaison_small.csv` compte 85 lignes : 17 algorithmes
× 5 graines, sans balises. Chaque ligne a été retrouvée, identique colonne
par colonne, dans une archive au même commit et à la même config :

- 12 lignes de `2026-10-21_20-02-59` (les CSV du 22 et du 23 oct. contiennent
  exactement les mêmes 12 lignes : trois lancements interrompus qui avaient
  fini les mêmes 12 runs, le moteur étant déterministe ; on les retrouve aussi toutes dans
  celui du 24 oct.) ;
- 39 lignes de `2026-10-24_12-20-39`, qui n'a écrit que 51 des 85 runs prévus
  (interrompu) ;
- 25 lignes de `2026-10-28_19-38-57` (graines 4 et 5, 30 lignes sur 34 :
  il manque `gossip_a` sur les deux graines et `bitchat` et `horizon`
  graine 5 ; les 5 autres doublaient des lignes déjà prises au 24 oct.) ;
- 5 lignes de `2026-11-03_19-04-21` : `gossip_a` graines 1 à 5. `gossip_a`
  était au registre à `57bb86b` mais n'apparaît dans aucun CSV d'octobre ;
  il a été relancé seul ;
- 4 lignes de `2026-11-24_09-49-58` : `bitchat` et `horizon` graines 3 et 5.

Le commit `c822ca7` (19 nov.) avait créé la fusion avec 76 lignes (sans
`gossip_a`, `bitchat` et `horizon` sur 3 graines) ; `ac3c319` (30 nov.) y a
ajouté les 9 autres et recalculé le `_resume.csv`. Le recalcul de ce script
retrouve le `_resume.csv` à l'identique (écart relatif maximal 0,0e+00).

**`2026-11-22_21-30-58` n'a aucun CSV**, ni sur disque ni dans l'historique
git (`git log --all -- 'archives/*21-30-58*'` ne montre que l'ajout de son
`.json` par `ac3c319`). `compare_algorithms.py` n'écrit le CSV qu'à la
première ligne terminée : ce lancement (`bitchat` et `horizon`, graines 3
et 5, 3 workers) n'a fini aucun run. Il a été relancé le 24 nov. avec
4 workers (`run_bh2.log` apparaît alors dans `status`) : ce sont les 4
lignes de `2026-11-24_09-49-58`. Aucune de ses lignes n'a donc fini dans un
autre fichier.

### 2.2 Tableau principal (fusion du 28 oct., 5 graines)

Moyenne ± demi-largeur de l'IC à 95 % (Student, 4 degrés de liberté, comme
les `_resume.csv`). Énergies : somme sur les 4 000 téléphones, en Ah.
Overhead : transmissions en plus par message livré. Octets : tout ce qui
passe sur l'air par message livré (données, renvois compris, résumés,
accusés, tables, diffusions de contrôle).

| Rang | Algorithme | Livraison (%) | Latence moy. (s) | Latence p95 (s) | Sauts | Overhead | Octets / msg livré (ko) | Énergie totale (Ah) | Mesh (Ah) | Algo (Ah) |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | `gossip_a` | 98,8 ± 0,1 | 120 ± 3 | 295 ± 8 | 3,25 ± 0,01 | 440,3 ± 16,8 | 1 483 ± 46 | 1 010 ± 9 | 438 ± 4 | 222,2 ± 1,7 |
| 2 | `tide_g` | 95,2 ± 0,2 | 330 ± 11 | 1 030 ± 34 | 6,62 ± 0,03 | 1 707,3 ± 27,3 | 5 419 ± 90 | 1 198 ± 20 | 627 ± 15 | 410,8 ± 13,4 |
| 3 | `tide_g2` | 95,2 ± 0,3 | 329 ± 11 | 1 025 ± 30 | 6,60 ± 0,03 | 1 685,4 ± 30,8 | 5 416 ± 101 | 1 194 ± 20 | 623 ± 15 | 406,7 ± 12,8 |
| 4 | `tide` | 95,1 ± 0,4 | 334 ± 11 | 1 040 ± 32 | 6,57 ± 0,08 | 1 706,1 ± 36,0 | 5 433 ± 80 | 1 137 ± 20 | 565 ± 15 | 349,5 ± 12,9 |
| 5 | `spray_wait` | 92,7 ± 0,5 | 365 ± 6 | 1 152 ± 17 | 2,35 ± 0,01 | 8,8 ± 0,0 | 35 ± 0 | 1 028 ± 9 | 456 ± 4 | 240,3 ± 2,1 |
| 6 | `horizon` | 91,8 ± 0,5 | 449 ± 7 | 1 062 ± 28 | 3,69 ± 0,02 | 474,2 ± 7,7 | 1 384 ± 25 | 1 008 ± 9 | 437 ± 4 | 220,9 ± 1,7 |
| 7 | `dasfv` | 88,6 ± 0,3 | 337 ± 4 | 1 181 ± 22 | 8,65 ± 0,04 | 18,8 ± 0,1 | 54 ± 0 | 1 000 ± 9 | 428 ± 4 | 211,8 ± 2,9 |
| 8 | `band_fanout` | 88,3 ± 0,8 | 410 ± 13 | 1 233 ± 35 | 4,42 ± 0,01 | 2 401,4 ± 45,2 | 7 073 ± 73 | 1 174 ± 20 | 603 ± 15 | 386,9 ± 13,3 |
| 9 | `bubble_f` | 83,3 ± 0,8 | 438 ± 12 | 1 369 ± 23 | 1,68 ± 0,01 | 3,2 ± 0,1 | 39 ± 1 | 972 ± 10 | 401 ± 5 | 184,7 ± 3,6 |
| 10 | `eco_sf` | 79,4 ± 1,0 | 429 ± 7 | 1 381 ± 12 | 1,79 ± 0,01 | 2,0 ± 0,0 | 39 ± 1 | 985 ± 10 | 413 ± 5 | 197,0 ± 3,8 |
| 11 | `fresh_spray` | 72,4 ± 0,9 | 643 ± 15 | 1 602 ± 17 | 5,70 ± 0,09 | 4 737,2 ± 164,3 | 12 198 ± 392 | 1 191 ± 20 | 620 ± 15 | 403,8 ± 13,5 |
| 12 | `geo_spray_focus` | 59,3 ± 1,1 | 756 ± 13 | 1 688 ± 9 | 4,25 ± 0,04 | 8 105,4 ± 411,6 | 18 065 ± 823 | 1 287 ± 18 | 717 ± 13 | 501,2 ± 11,0 |
| 13 | `bitchat` | 56,3 ± 0,8 | 700 ± 7 | 1 604 ± 6 | 2,82 ± 0,03 | 4 949,2 ± 150,6 | 9 113 ± 303 | 986 ± 10 | 414 ± 5 | 198,2 ± 2,6 |
| 14 | `prophet` | 42,8 ± 0,3 | 581 ± 14 | 1 357 ± 38 | 6,02 ± 0,07 | 12 421,7 ± 436,9 | 26 542 ± 863 | 1 196 ± 18 | 625 ± 13 | 409,0 ± 11,3 |
| 15 | `epidemic` | 39,7 ± 0,4 | 681 ± 21 | 1 465 ± 39 | 7,08 ± 0,01 | 17 181,2 ± 468,2 | 30 509 ± 806 | 1 221 ± 17 | 650 ± 12 | 434,0 ± 10,4 |
| 15 | `beacon_priority` | 39,7 ± 0,4 | 681 ± 21 | 1 465 ± 39 | 7,08 ± 0,01 | 17 181,2 ± 468,2 | 30 509 ± 806 | 1 221 ± 17 | 650 ± 12 | 434,0 ± 10,4 |
| 17 | `managed_flood` | 33,9 ± 0,3 | 27 ± 0 | 71 ± 0 | 4,13 ± 0,08 | 186,2 ± 4,1 | 417 ± 9 | 821 ± 7 | 249 ± 2 | 33,1 ± 0,2 |

Colonnes complémentaires :

| Algorithme | Messages créés | Livraison des réponses (%) | Octets retransmis (Go) | Évictions de tampon | Pertes de diffusion |
|---|---|---|---|---|---|
| `gossip_a` | 14 732 ± 417 | 98,9 ± 0,2 | 18,2 ± 1,2 | 2 412 ± 1 799 | 0 ± 0 |
| `tide_g` | 14 700 ± 434 | 97,3 ± 0,2 | 76,2 ± 1,5 | 624 ± 985 | 0 ± 0 |
| `tide_g2` | 14 700 ± 435 | 97,4 ± 0,2 | 75,2 ± 1,7 | 361 ± 465 | 0 ± 0 |
| `tide` | 14 702 ± 428 | 96,9 ± 0,3 | 75,7 ± 1,4 | 171 ± 208 | 0 ± 0 |
| `spray_wait` | 14 726 ± 417 | 96,0 ± 0,4 | 0,1 ± 0,0 | 0 ± 0 | 0 ± 0 |
| `horizon` | 14 727 ± 411 | 93,1 ± 0,3 | 11,6 ± 0,2 | 1 780 069 ± 89 318 | 215 048 899 ± 2 568 141 |
| `dasfv` | 14 732 ± 421 | 92,6 ± 0,3 | 0,1 ± 0,0 | 0 ± 0 | 0 ± 0 |
| `band_fanout` | 14 709 ± 430 | 93,2 ± 0,4 | 95,9 ± 1,9 | 3 104 851 ± 140 592 | 0 ± 0 |
| `bubble_f` | 14 733 ± 421 | 93,2 ± 0,3 | 0,0 ± 0,0 | 0 ± 0 | 0 ± 0 |
| `eco_sf` | 14 740 ± 415 | 92,0 ± 0,4 | 0,0 ± 0,0 | 0 ± 0 | 159 789 497 ± 3 217 491 |
| `fresh_spray` | 14 724 ± 419 | 82,4 ± 0,9 | 130,5 ± 4,0 | 5 616 168 ± 215 407 | 0 ± 0 |
| `geo_spray_focus` | 14 692 ± 417 | 72,8 ± 1,4 | 151,8 ± 1,0 | 11 892 977 ± 349 079 | 0 ± 0 |
| `bitchat` | 14 731 ± 415 | 76,2 ± 0,6 | 81,9 ± 2,1 | 0 ± 0 | 3 118 598 ± 49 724 |
| `prophet` | 14 702 ± 437 | 53,9 ± 1,5 | 145,8 ± 1,4 | 19 192 458 ± 143 288 | 0 ± 0 |
| `epidemic` | 14 706 ± 416 | 56,4 ± 1,2 | 165,5 ± 1,4 | 21 068 145 ± 252 960 | 0 ± 0 |
| `beacon_priority` | 14 706 ± 416 | 56,4 ± 1,2 | 165,5 ± 1,4 | 21 068 145 ± 252 960 | 0 ± 0 |
| `managed_flood` | 14 746 ± 411 | 46,3 ± 1,3 | 0,0 ± 0,0 | 0 ± 0 | 912 546 224 ± 8 523 141 |

**Colonnes absentes de ces archives** (le CSV de `57bb86b` a 19 colonnes) :
l'énergie des connexions (`total_connection_energy_consumed_mah`), les
moyennes par téléphone (`avg_energy_consumed_mah`, `avg_mesh_…`,
`avg_algo_…`), le nombre de téléphones morts (`dead_node_count`) et le
nombre de messages livrés (seulement le ratio). Les valeurs « par
téléphone » plus bas sont le total divisé par 4 000 (adoption complète).
`backhaul_transmissions` vaut 0 partout (pas de balises).

**Lecture générale.**

- La charge offerte est la même pour tous (14 700 messages environ par
  graine) : l'écart vient du routage.
- `epidemic` et `beacon_priority` sont identiques graine par graine : sans
  balise, `beacon_priority` n'a rien à prioriser et se réduit à
  l'épidémique.
- Le front de Pareto livraison/énergie algo (aucun autre algo ne fait mieux
  sur les deux axes) compte, de l'énergie la plus basse à la plus haute :
  `managed_flood`, `bubble_f`, `dasfv`, `horizon`, `gossip_a`. `tide`
  et `spray_wait` sont dominés par `gossip_a`.
- L'énergie algo ne suit pas les octets : `spray_wait` met 42,9 fois moins
  d'octets sur l'air par message livré que `gossip_a`, et dépense pourtant
  plus d'énergie algo. D'après `CLAUDE.md`, les connexions font 85 à 99 %
  de l'énergie algo ; leur colonne manque ici, donc ce point n'est pas
  vérifiable avec ces archives.

### 2.3 Classement par livraison

1. `gossip_a` 98,8 % ; 2. `tide_g` 95,2 % ; 3. `tide_g2` 95,2 % ;
4. `tide` 95,1 % ; 5. `spray_wait` 92,7 % ; 6. `horizon` 91,8 % ;
7. `dasfv` 88,6 % ; 8. `band_fanout` 88,3 % ; 9. `bubble_f` 83,3 % ;
10. `eco_sf` 79,4 % ; 11. `fresh_spray` 72,4 % ; 12. `geo_spray_focus`
59,3 % ; 13. `bitchat` 56,3 % ; 14. `prophet` 42,8 % ; 15. ex aequo
`epidemic` et `beacon_priority` 39,7 % ; 17. `managed_flood` 33,9 %.

Écarts appariés (même graine, différence de livraison en points, ± IC95) :
`gossip_a` − `tide` = 3,7 ± 0,3 ; `tide` − `tide_g` = -0,1 ± 0,2 (pas
d'écart : les trois TIDE sont à égalité) ; `tide` − `spray_wait` = 2,4 ±
0,3 ; `spray_wait` − `horizon` = 0,9 ± 0,8 (à peine significatif) ;
`horizon` − `dasfv` = 3,3 ± 0,4 ; `dasfv` − `band_fanout` = 0,3 ± 0,5 (pas
d'écart).

### 2.4 Algorithmes ciblés

**`gossip_a`** : rang 1/17, livraison 98,8 ± 0,1 % (98,6 à 98,9 selon la
graine).

- Forces :
  - il domine partout ailleurs : 3,7 ± 0,3 points de plus que `tide` et
    6,1 ± 0,4 de plus que `spray_wait` ;
  - c'est le plus rapide des algorithmes à bonne livraison (latence
    moyenne 120 s, p95 de 295 s, le seul avec `managed_flood` dont le p95 reste
    sous 600 s sur toutes les graines) ;
  - les réponses passent à 98,9 % ;
  - son énergie algo est de 55,6 mAh par téléphone, 4,5 ± 0,2 mAh de moins
    que `spray_wait`. Il est sur le front de Pareto.
- Faiblesses :
  - l'air : 440,3 transmissions en plus et 1 483 ko par message livré,
    42,9 fois les octets de `spray_wait`, et 18,2 Go retransmis ;
  - les évictions de tampon sont très variables d'une graine à l'autre
    (2 412 ± 1 799) ;
  - à `57bb86b`, sa purge PURGE_SYNC est facturée 2 000 o par connexion.
    Ses lignes viennent toutes du run séparé du 3 nov. (même commit, même
    config).
- Compromis : meilleur sur la livraison, la latence et l'énergie algo à la
  fois ; le prix est la charge radio. Avec l'ancienne radio, celle-ci ne
  coûte presque rien en énergie, car l'aléa est indépendant à chaque appel
  et il n'y a pas de backoff de reconnexion.

**`tide`** : rang 4/17, livraison 95,1 ± 0,4 % (94,9 à 95,5).

- Forces : à égalité avec `tide_g` et `tide_g2` (écart -0,1 ± 0,2 point) :
  le guidage géographique n'apporte rien dans ce scénario. Il fait 2,4 ±
  0,3 points de plus que `spray_wait`, avec une latence moyenne un peu plus
  basse (334 s, 0,92 fois celle de `spray_wait`). Réponses 96,9 %.
- Faiblesses :
  - dominé par `gossip_a` sur toutes les colonnes : 3,7 points de moins,
    1,6 fois son énergie algo (87,4 mAh par téléphone, +31,8 ± 2,9 mAh
    apparié), 3,9 fois son overhead (1 706,1) et 3,7 fois ses octets
    (5 433 ko par message livré, 157,2 fois `spray_wait`) ;
  - p95 de 1 040 s ;
  - 6,57 sauts en moyenne.
- Compromis : face à `spray_wait`, 2,4 points de livraison pour 27,3 ± 2,7
  mAh d'énergie algo en plus par téléphone. L'énergie algo pèse 30,8 % de
  sa consommation totale, contre 22,0 % pour `gossip_a`.

**`spray_wait`** : rang 5/17, livraison 92,7 ± 0,5 % (92,4 à 93,3).

- Forces : de loin le plus sobre sur l'air parmi les bons livreurs
  (overhead 8,8, 35 ko par message livré, 0,1 Go retransmis, aucune
  éviction, aucune perte de diffusion) ; 2,35 sauts ; réponses 96,0 %.
- Faiblesses :
  - lent : latence moyenne 365 s, 3,0 fois celle de `gossip_a`, et p95 de
    1 152 s ;
  - son énergie algo (60,1 mAh par téléphone) dépasse celles de
    `gossip_a`, `horizon` et `dasfv` (7,1 ± 0,5 mAh de plus que `dasfv`).
    Il sort donc du front de Pareto malgré ses octets minimes.
- Compromis : peu d'octets, mais pas moins d'énergie. Son avance sur
  `horizon` (0,9 ± 0,8 point) est à la limite de la significativité.

**`horizon`** : rang 6/17, livraison 91,8 ± 0,5 % (91,4 à 92,3).

- Forces : sur le front de Pareto, avec l'énergie algo la plus basse des
  algorithmes à plus de 90 % (55,2 mAh par téléphone, 0,3 ± 0,1 mAh de
  moins que `gossip_a`) ; p95 de 1 062 s, mieux que `spray_wait`.
- Faiblesses :
  - latence moyenne la plus haute des sept premiers (449 s) ;
  - 474,2 transmissions en plus et 1 384 ko par message livré (40,0 fois
    `spray_wait`) ;
  - 1 780 069 évictions de tampon ;
  - 215 048 899 réceptions de vecteurs perdues, soit 15 901 par message
    livré : les annonces de distance saturent les canaux d'advertising ;
  - réponses 93,1 %.
- Provenance : ses graines 3 et 5 viennent du run du 24 nov. (91,9 ±
  5,2 % sur ces deux graines, contre 91,8 ± 0,8 % sur les graines 1, 2 et 4
  d'octobre ; même commit, même config).
- Compromis : 6,9 ± 0,4 points de moins que `gossip_a` (apparié), pour la
  même énergie et autant d'octets.

**`dasfv`** : rang 7/17, livraison 88,6 ± 0,3 % (88,2 à 88,9).

- Forces : l'énergie algo la plus basse des cinq (53,0 mAh par téléphone,
  2,3 ± 0,6 mAh de moins que `horizon`) ; peu d'air (overhead 18,8, 54 ko
  par message livré, 1,56 fois `spray_wait`) ; latence moyenne de 337 s,
  proche de celle des TIDE ; sur le front de Pareto.
- Faiblesses :
  - 3,3 ± 0,4 points sous `horizon` ; à égalité avec `band_fanout`
    (0,3 ± 0,5) ;
  - p95 de 1 181 s ;
  - 8,65 sauts en moyenne, le plus haut des 17. La limite de 8 sauts
    (`message_ttl_hops`) ne bloque pas le saut final vers la destination
    (`network._wanted`), donc une livraison fait au plus 9 sauts, et au
    moins 65 % des livraisons de `dasfv` arrivent à 9 sauts. Ses copies
    errent jusqu'à la limite : la piste de réglage est là (`k_min`, `delta`,
    voir le sweep prévu au §3).
- Compromis : 7,1 ± 0,5 mAh de moins par téléphone que `spray_wait`, pour
  4,1 ± 0,4 points de livraison en moins (apparié).

### 2.5 Latence et objectifs NICE (≤ 2 min, ≤ 10 min)

**Pas mesurable avec ces archives** : le CSV ne donne que la latence
moyenne et le p95 des messages livrés, pas la part livrée sous un seuil. On
peut seulement en tirer une borne inférieure de la part des messages créés
livrée en ≤ 10 min, par run, puis moyennée : livraison × max(0,95 si
p95 ≤ 600 s ; 1 − latence moyenne / 600, inégalité de Markov).

| Algorithme | p95 ≤ 120 s sur les 5 graines | p95 ≤ 600 s sur les 5 graines | Borne ≤ 10 min (%) |
|---|---|---|---|
| `gossip_a` | non | oui | 93,8 |
| `tide_g` | non | non | 42,8 |
| `tide_g2` | non | non | 43,1 |
| `tide` | non | non | 42,1 |
| `spray_wait` | non | non | 36,4 |
| `horizon` | non | non | 23,2 |
| `dasfv` | non | non | 38,9 |
| `band_fanout` | non | non | 27,9 |
| `bubble_f` | non | non | 22,5 |
| `eco_sf` | non | non | 22,7 |
| `fresh_spray` | non | non | 0,0 |
| `geo_spray_focus` | non | non | 0,0 |
| `bitchat` | non | non | 0,0 |
| `prophet` | non | non | 1,3 |
| `epidemic` | non | non | 0,0 |
| `beacon_priority` | non | non | 0,0 |
| `managed_flood` | oui | oui | 32,4 |

Seul `gossip_a` garantit, d'après ces chiffres, une part élevée livrée en
10 min (au moins 93,8 % des messages créés). Les bornes des autres sont lâches (une borne à 0 ne dit
pas que rien n'arrive en 10 min). `managed_flood` livre 95 % de ce qu'il
livre en moins de 2 min, mais ne livre que 33,9 %. Pour mesurer les
objectifs, il faut ajouter au rapport la part livrée sous 120 s et 600 s.

### 2.6 Archives complémentaires

- `2026-11-03_19-04-21` (`gossip_a` seul, graines 1 à 5) : ce sont les
  lignes de la fusion, donc les mêmes chiffres (98,8 ± 0,1 %, 120 ± 3 s,
  222,2 ± 1,7 Ah d'énergie algo) ; son `_resume.csv` est retrouvé à
  l'identique.
- `2026-11-22_21-30-58` : aucun CSV (§2.1).
- `2026-11-24_09-49-58` (`bitchat` et `horizon`, graines 3 et 5, IC à
  1 degré de liberté, donc large) : `bitchat` 55,9 ± 3,9 % (latence 698 ±
  101 s, énergie algo 196,6 ± 24,3 Ah), `horizon` 91,9 ± 5,2 % (448 ± 50 s,
  219,9 ± 15,4 Ah). Cohérent avec leurs graines 1, 2 et 4 d'octobre
  (`bitchat` 56,6 ± 1,6 %, `horizon` 91,8 ± 0,8 %) ; `_resume.csv` retrouvé
  à l'identique.

## 3. Sweeps interrompus du 22 nov.

`archives/2026-11-22_14-23-59_sweep_dasfv.json`,
`archives/2026-11-22_14-24-01_sweep_tide.json` et
`archives/2026-11-22_14-24-03_sweep_spray_wait.json` sont des **JSON
orphelins**. Le script (`scripts/sweep_routing.py` au commit `9410e8f`)
réserve le nom de l'archive au lancement (`archive_stem` crée le `.json`),
avant le premier résultat, et n'écrit le CSV qu'à la première ligne
terminée. Aucun run n'a fini (« 0/12 terminés »), donc aucun CSV n'existe.

**Où.** Sur le Mac, dans le worktree `/Users/nils/Desktop/IMT/simu-sweep`
(branche `feat/sweep-routing`, commit `9410e8f`, `dirty` à cause du seul
dossier non suivi `sweep-logs/`, `diff` vide), archives écrites dans
`/Users/nils/Desktop/IMT/simu/archives`.

**Ce qui était prévu** (champ `cli` des `.json`) : 4 variantes × 3 graines
(1, 2, 3) = 12 runs par sweep.

- `dasfv` : défauts, `k_min=4`, `k_min=8`, `delta=0.2` ; 3 workers.
- `tide` : défauts, `reinjection_schedule_s=(90.0, 180.0, 600.0)`,
  `max_syncs_per_minute=10`, `max_syncs_per_minute=None` ; 3 workers.
- `spray_wait` : défauts, `initial_copies=4`, `initial_copies=16`,
  `initial_copies=32` ; 2 workers.

Soit 3 sweeps en même temps et 8 simulations simultanées. Scénario : site
`small`, 4 000 festivaliers, 12 600 s, mobilité `group`, réponses 0,5,
relances 0,3, échec GPS 0,1, charge aléatoire, programme, churn, sans
balises. La radio est la nouvelle, celle de la PR #51 par les défauts des
commandes : 50,1 m en plein air (−19,4 dBm, exposant 1,8), perte de corps
0,8 dB, aléa corrélé sur 20 s, backoff de reconnexion 300 s. Pas de perte
de port (PR #52 absente).

**Où ils se sont arrêtés.** Les logs
(`/Users/nils/Desktop/IMT/simu-sweep/sweep-logs/{dasfv,tide,spray_wait}.log`,
barres de progression réécrites avec `\r`) ont été modifiés pour la
dernière fois le 23 nov. 2026 à 08:29:33 (`tide`) et 08:29:34 (`dasfv`,
`spray_wait`). Leur dernière ligne :

- `dasfv` : 0/12 terminés après 14h36m37s ; `defaults` graines 1, 2 et 3 à
  27 % ;
- `tide` : 0/12 terminés après 14h36m35s ; `defaults` graines 1, 2 et 3 à
  29 % ;
- `spray_wait` : 0/12 terminés après 14h36m33s ; `defaults` graine 1 à 74 %
  et graine 2 à 77 %.

Le pourcentage est le temps simulé sur le temps total `total_s`. Celui-ci
vaut warm-up 2 700 s + durée 12 600 s + cooldown 1 800 s = 17 100 s
simulées par run. Le warm-up (mobilité seule, 15,8 % du total) passe en
moins d'une minute ; tout le coût est dans la partie réseau.

**Cause probable** : les trois logs s'arrêtent à une seconde d'écart, sans
erreur (aucun `Traceback`, `Error` ni `Killed`) ni ligne finale. Les processus ont été tués ensemble par une mise
en veille, la fermeture du terminal ou un redémarrage.

**Ordre de grandeur du coût (estimation grossière, pas une mesure).**

- `spray_wait` : environ 0,10 h par point de pourcentage sur les 10
  derniers points, d'où à peu près 17 h par run (2 en parallèle).
- `dasfv` et `tide` ralentissent à mesure que la simulation avance :
  - `dasfv` a mis 3,8 h pour passer de 26 % à 27 %, `tide` 3,4 h pour
    passer de 28 % à 29 %. Les tampons se remplissent sans doute ;
  - au dernier rythme observé, il restait environ 280 h (`dasfv`) et 240 h
    (`tide`) par run, soit 295 h et 254 h au total ;
  - même l'extrapolation linéaire, qui sous-estime (le warm-up compte pour
    rien), donne 54 h et 50 h.
- Ces durées concernent 8 simulations simultanées sur le Mac : un run seul
  irait plus vite, mais pas d'un ordre de grandeur.

**Conséquences.** Aucun résultat exploitable : les réglages de `dasfv`,
`tide` et `spray_wait` restent à mesurer. Ce scénario est très coûteux, d'où
le passage à la VM de 48 Go, sous `tmux` (qui survit à la fermeture du
terminal), une simulation à la fois à cause du OOM killer. Les trois JSON
sont gardés dans `archives/` comme trace des lancements.

## 4. Runs `dirty`

Toutes les archives de ce bilan sont `dirty`, et **aucune n'a de vraie
modification de code** : chaque liste `status` ne contient que des fichiers
non suivis (`??`) et chaque `diff` est vide. Chaque run est donc
reproductible à partir de son seul commit et de sa config.

- **Les huit comparaisons (VM, `57bb86b`)** : de 22 à 40 fichiers non suivis,
  à savoir les archives `archives/` pas encore commitées (dont le `.json`
  du run lui-même), les logs de lancement à la racine (`run_s45.log`,
  `run_gossip.log`, `run_bh.log`, `run_bh2.log`,
  `compare_2026-10-08_10-33.log`), `index.html` et `profile.prof`. Le seul
  `.json` réservé par `archive_stem` avant la lecture de l'état git
  suffisait à marquer tout run archivé dans le dépôt comme `dirty`. C'est
  le bug corrigé aujourd'hui par `8659198` (« leave archives/ out of the
  git dirty state ») ; les autres fichiers non suivis n'influent pas sur
  la simulation.
- **Les trois sweeps (Mac, `9410e8f`)** : seul `sweep-logs/` est non suivi
  (les logs que la commande redirigeait dans le worktree ; leur `.json` est
  écrit dans un autre dépôt). Pas de modification de code non plus.

## 5. Ce qui a changé depuis

**PR #51** (`471d99d`, 19 nov. 2026) : nouvelle radio par défaut dans
toutes les commandes (`docs/radio/mesures.md` §8).

- Portée qui dépend de la foule : 50 m en plein air, environ 30 m à 3 m² par
  personne, environ 15 m en zone dense (`ble.body_loss_db` = 0,8 par les
  commandes).
- Aléa radio partagé par paire et par tick (les deux sens et tous les
  échanges d'un lien voient le même), corrélé dans le temps sur environ
  20 s (`ble.shadowing_coherence_s`), au lieu d'un tirage indépendant à
  chaque appel.
- Accusé de livraison facturé : temps d'antenne des deux radios, renvois,
  charge du canal.
- Enregistrements de livraison (`delivered_ids`) qui expirent au lieu
  d'un ensemble qui grossit pendant tout le run et repart sur chaque
  connexion.
- Voisin rappelé seulement 5 min après une fermeture pour inactivité
  (`ble.reconnect_backoff_s`), au lieu de toutes les 42 s.
- Adoption partielle possible, tirée par groupes d'amis (`--adoption`),
  complète par défaut.

Les mêmes graines ne rejouent plus les mêmes trajectoires. Livraison,
latence, overhead et énergie changent, l'énergie algo plus que le reste.

**PR #52** (`37c0884`, 19 nov. 2026) : perte de port main/poche/sac, tirée
une fois par téléphone, **désactivée par défaut** (un seul compartiment à
0 dB). La mission l'active pour ses futurs scénarios avec
`--set 'ble.carry_loss_bins=((0.5,0.0),(0.35,5.0),(0.15,10.0))'` : la moitié
des téléphones perdent 5 ou 10 dB (3,25 dB en moyenne), et leur portée se
réduit d'autant.

**Conclusion.** Les chiffres de ce bilan (ancienne radio, sans perte de
port) ne sont pas comparables aux runs à venir (nouvelle radio, perte de
port activée), même à graine égale. Ils donnent un ordre de classement
indicatif (`gossip_a` en tête, les trois TIDE ensemble, puis `spray_wait`,
`horizon`, `dasfv`), pas une référence. Les runs à venir sur la VM
serviront de nouvelle référence ; ils devront ajouter au rapport l'énergie
des connexions (déjà dans le CSV actuel) et la part livrée en ≤ 2 min et
≤ 10 min (pas encore mesurée).
