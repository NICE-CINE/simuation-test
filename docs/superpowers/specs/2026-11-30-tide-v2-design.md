# TIDE v2 (`tide_v2`) — design

> **Statut** : design écrit le 30 nov. 2026 sur `feat/algos-v2`, puis
> complété avec les chiffres de la baseline v1 et du run de diagnostic.
> **Résultat négatif : le plan s'arrête à sa porte d'entrée (Task 0), sans
> code.** Le critère « +1 point de livraison » est arithmétiquement
> impossible pour `tide` (§4). Les hypothèses (§2) restent décrites pour
> référence, au cas où l'utilisateur fixerait un autre critère. Plan :
> `docs/superpowers/plans/2026-11-30-tide-v2.md`.
>
> **Sources des chiffres**
> - Baseline v1 de réglage : `archives/2026-11-30_12-08-26_comparaison_small.csv`
>   (code `f3dafcc`, `dirty` False), analysée dans
>   `docs/resultats/2026-11-30-baseline-v1.md`. Moyenne ± IC95 sur les
>   graines 1 à 4.
> - Diagnostic : `diag_tide.py`, graines 1 et 2, sortie
>   `diag_tide_s1s2.json` (script et sortie gardés hors du dépôt, dans le
>   scratchpad de la session qui a écrit ce document). L'instrumentation ne
>   fait que lire : ses deux rapports sont identiques, champ par champ, aux
>   lignes `tide` graines 1 et 2 de la baseline. Chiffres notés « g1 / g2 ».

## Objectif

Une v2 de `tide` qui livre plus, sans toucher à `TideRouting` : `tide_g` et
`tide_g2` en héritent, donc aucun défaut de `TideRouting` ne change. La v2
serait une sous-classe `TideV2Routing` enregistrée sous le nom `tide_v2`,
dont le constructeur porterait les défauts v2. Chaque idée serait un
paramètre de constructeur, et la v2 avec toutes les idées désactivées rendrait
exactement le rapport de la v1.

## Critères (communs aux 5 algos de la mission, inchangés)

- Métrique principale : `delivery_ratio`. Garde-fous : `overhead` et
  `avg_algo_energy_consumed_mah` au plus +20 % par rapport à la v1 sur le
  même scénario.
- Une règle est retenue si le gain moyen dépasse **1 point** de livraison
  **et** que le gain est positif sur **chaque** graine de réglage (1 à 4).
- La graine 42 ne sert jamais au réglage, seulement à la validation.
- On rapporte aussi les objectifs NICE de latence :
  `delivered_within_120s_ratio` (≤ 2 min) et `delivered_within_600s_ratio`
  (≤ 10 min).

## Scénarios

- **Réglage** (graines 1 2 3 4) : `--size small --duration 3600
  --adoption 0.25 --reply-probability 0.5 --followup-probability 0.3
  --gps-fix-failure 0.1 --random-charge --schedule --churn --set
  'ble.carry_loss_bins=((0.5,0.0),(0.35,5.0),(0.15,10.0))'` : 4 000
  festivaliers dont 1 000 avec l'appli, mobilité `group`, warm-up 2 700 s,
  cooldown 1 800 s, radio de foule du CLI.
- **Validation** (graines 42 1 2 3) : le même avec `--adoption 0.5`
  (2 000 téléphones). Sur la graine 1, `tide` v1 y livre 98,97 % (1 h 25 par
  run, mesure de l'orchestrateur).
- La perte de port est activée par `--set` : le code garde son défaut (un
  seul compartiment à 0 dB). Toute comparaison avec un run sans ce `--set`
  est fausse.

## 1. Diagnostic

### 1.1 Baseline v1

| Métrique | `tide` v1 (graines 1-4) |
|---|---|
| Livraison | 99,3 ± 0,0 % (g1 99,27, g2 99,27, g3 99,25, g4 99,30) |
| Livrés en ≤ 2 min | 53,2 ± 2,6 % (le meilleur des 5 algos) |
| Livrés en ≤ 10 min | 95,9 ± 1,2 % |
| Latence moyenne / p95 | 166 ± 16 s / 525 ± 53 s |
| Sauts | 6,58 ± 0,07 |
| Overhead | 99,2 ± 0,9 |
| Énergie algo | 38,80 ± 0,71 mAh par téléphone (la plus basse des 5) |
| Part des connexions dans l'énergie algo | 98,8 ± 0,1 % |
| Évictions | 0 |
| Livraison des réponses | 99,5 ± 0,4 % |

### 1.2 Plafond de livraison

Le gain possible par graine vaut `100 − livraison` : 0,73, 0,73, 0,75 et
0,70 point. **Le critère (+1 point en moyenne, positif sur chaque graine)
est donc arithmétiquement hors d'atteinte**, quelle que soit l'idée. Le vrai
plafond est encore plus bas : la meilleure livraison observée, tous algos
confondus, est de 99,44 à 99,71 % selon la graine (baseline §3), soit 0,17
à 0,41 point au-dessus de `tide` (99,44 − 99,27 sur g2, 99,71 − 99,30 sur
g4).

### 1.3 Où se perdent les 0,7 % restants

Messages spontanés non livrés : 14 sur 1 918 (g1) et 13 sur 1 789 (g2).
Le diagnostic les classe ainsi, à partir de relevés toutes les 10 s
simulées :

| Cause | g1 | g2 |
|---|---|---|
| Destinataire jamais actif pendant le TTL | 0 | 0 |
| Message jamais sorti de la source | 0 | 0 |
| Copies sorties, mais aucun porteur à portée du destinataire à un relevé | 13 | 12 |
| Un porteur à portée du destinataire, sans livraison | 1 | 1 |

- **Le routage n'est presque jamais en cause.** Toutes les sources
  diffusent leur message. Un seul message par graine a eu un porteur à
  portée de son destinataire sans être livré (dernier saut raté : lien pas
  prêt, créneaux pleins). Les autres pertes viennent de destinataires que
  les copies n'ont jamais approchés : départ (churn) peu après la création,
  ou téléphone isolé. Le relevé « actif » ne voit pas un départ survenu
  entre la création et la fin du TTL, et les deux cas ne se distinguent pas
  ici.
- **La perte de port pèse un peu.** Taux de perte selon la perte de port du
  destinataire : 0,53 % / 0,56 % à 0 dB, 0,95 % / 0,83 % à 5 dB et
  0,84 % / 1,02 % à 10 dB. C'est 1,5 à 1,8 fois plus pour un téléphone en
  poche ou en sac, mais sur 2 à 7 messages par case.
- Les réponses suivent le même profil : 15 et 7 non livrées, presque
  toutes « aucun porteur à portée ».

Conclusion : il reste environ un message par graine (0,05 point) qu'un
meilleur routage pourrait récupérer.

### 1.4 Latence

| | g1 | g2 |
|---|---|---|
| Latence p50 / p90 / p99 (s) | 101 / 370 / 821 | 112 / 424 / 1 009 |
| Première copie hors de la source, p50 / p90 (s) | 6,8 / 13,7 | 6,5 / 13,0 |
| D'un porteur à portée à la livraison, p50 / p90 (s) | 14 / 46 | 13 / 42 |
| Porteurs par message livré, moyenne / p50 / p90 | 20,9 / 14 / 47 | 20,7 / 14 / 45 |

- La source diffuse vite (7 s en médiane), et le dernier saut coûte
  surtout l'ouverture de lien (`connection_setup_s` = 12 s, relevés à
  10 s près).
- Le reste, environ 80 s en médiane, est la **recherche** : le temps qu'une
  des ~14 copies passe à portée du destinataire. C'est là que se jouent la
  part ≤ 2 min (53 %) et la queue au-delà de 10 min (4,1 %).

### 1.5 Décisions et créneaux de liaison

| | g1 | g2 |
|---|---|---|
| Voisins par téléphone (moyenne) | 73,9 | 74,6 |
| Part des téléphones qui agissent comme relais | 67 % | 67 % |
| Transferts : îlot / focus / spray | 71 % / 20 % / 9 % | 72 % / 20 % / 9 % |
| Décisions refusées parce que le contact est un membre | 29 % | 29 % |
| Décisions refusées par le budget de synchronisation | 5,7 % | 4,9 % |
| Liens ouverts vers un relais | 53 % | 53 % |
| Liens ouverts vers un destinataire | 2,5 % | 2,3 % |
| Liens ouverts par un porteur dont toutes les copies sont passives | 24 % | 22 % |
| … dont vers un destinataire | 4,3 % | 4,5 % |

- **Mon estimation de la phase 2 était fausse.** J'attendais 230 voisins et
  6 à 15 % de relais. La réalité : 74 voisins et **67 % de téléphones
  relais**. L'élection donne `ρ_cible/ρ` ≈ 15/74 ≈ 20 % de relais, mais un
  relais garde son rôle tant qu'il porte des messages d'autres nœuds, et un
  membre qui ne voit aucun relais pendant 30 s relaie lui-même. Les plus
  proches voisins comptent donc déjà une majorité de relais.
- En foule, TIDE livre surtout **par îlots** (71 % des transferts). Les
  jetons initiaux sont faibles (`16 √(10/74)` ≈ 6).
- **Les copies passives occupent bien des créneaux** : 22 à 24 % des
  ouvertures de lien viennent d'un porteur qui ne peut plus rien envoyer
  qu'à son destinataire ou en îlot, et moins de 5 % de ces liens vont au
  destinataire.

### 1.6 Énergie

98,8 % de l'énergie algo part dans les connexions (98,7 % / 98,8 % dans le
diagnostic : 38,43 sur 38,93 mAh, 37,74 sur 38,20 mAh). Les octets émis ne
pèsent presque rien. Le levier énergie, c'est le nombre d'ouvertures et la
durée de tenue des liens, pas l'air.

### 1.7 Historique (réglage du 2 oct.)

Ancien moteur (`random_waypoint`, 1 000 nœuds, 900 s, ~41 % de livraison).
Résultats recalculés depuis les CSV archivés :

- `l_max` 12 → 16 : +4,1 points, retenu.
- Réinjection rapide `(60, 180, 600)` seule : +2,9 points (positive sur les
  4 graines, overhead ×1,10). Elle **n'a pas été rejetée** : la combinaison
  `fast+l16` dépassait le garde-fou d'overhead (×1,23), et `l16` seul a été
  préféré.
- B1 (pas de spray vers un contact dense) : −3 à −23 points, rejeté.
- B2 (une seule copie d'îlot par message et par tick) : +0,6 point, dans le
  bruit, rejeté.
- Transitivité PRoPHET : coûteuse en CPU à grande échelle, laissée off.

Le sweep du 22 nov. (nouvelle radio, sans perte de port, jamais terminé)
prévoyait `reinjection_schedule_s=(90.0, 180.0, 600.0)`,
`max_syncs_per_minute=10` et `max_syncs_per_minute=None` : ces réglages
sont repris en H3 et H4.

## 2. Hypothèses (pour référence)

Aucune ne peut passer le critère actuel : le gain de livraison est borné
par 0,70 à 0,75 point par graine (§1.2), et la part récupérable par le
routage est de l'ordre de 0,05 point (§1.3). Pour chacune, on indique
aussi ce qu'elle pourrait gagner sur un autre critère, si l'utilisateur en
fixait un, par exemple la part ≤ 2 min ou l'énergie algo à livraison égale.

Les portes du plan (Task 0 Step 2), appliquées aux chiffres du §1.5 :
H1 **tombe** (67 % de relais, 53 % des liens vont déjà vers un relais) ;
H2 passe (22 à 24 % des ouvertures par des porteurs passifs ≥ 5 %) ; H4
passe (4,9 à 5,7 % de refus ≥ 0,1 %) ; H3 n'a pas de porte.

### H1 — Liens d'abord vers les relais entendus (`relay_announce_s`) — tombée à la porte

- **Paramètre** : `relay_announce_s: Optional[float]`, v1 = `None`,
  valeur v2 testée : `60.0`. Taille d'une annonce : attribut de classe
  `relay_announce_bytes = 16` (format binaire compact, comme les ACK
  diffusés de `managed_flood` ; valeur estimée).
- **Mécanisme** : chaque téléphone qui agit comme relais
  (`_acts_as_relay` : élu, borne ou repli) diffuse une annonce de rôle
  toutes les `relay_announce_s` secondes, à sa propre phase
  (`node_id mod période`), par `control_broadcasts`. Chaque récepteur garde
  l'heure de la dernière annonce reçue de chaque émetteur. `select_links`
  classe les candidats : destinataires d'abord (comme la v1), puis les
  voisins entendus comme relais dans les `2 × relay_announce_s` dernières
  secondes (une annonce perdue tolérée), puis les plus proches. `decide`
  ne change pas.
- **Pourquoi elle tombe** : sa prémisse (peu de relais parmi les plus
  proches) est bien plus faible que prévu : 67 % des téléphones agissent
  comme relais, et 53 % des liens ouverts vont déjà vers un relais (§1.5).
  Il reste 47 % de liens vers des non-relais, ce n'est donc pas nul. C'est
  le seuil de 0,5, fixé avant le diagnostic (plan, Task 0), qui la fait
  tomber. Avec le critère actuel, elle n'aurait de toute façon rien à
  gagner (§1.2).
- **Ce qu'elle pourrait gagner ailleurs** : peu. Au mieux, quelques
  secondes sur le spray (9 % des transferts), donc presque rien sur la part
  ≤ 2 min. En contrepartie, ~16 à 40 o/s d'annonces sur tout le site et une
  table de moins de 10 Mo par processus.
- **Oracle** : aucun ajout. Avant la connexion, le porteur ne lit que les
  annonces qu'il a **reçues** (facturées, perdables, jusqu'à 2 min de
  retard). `decide` lit toujours le rôle réel du contact une fois connecté,
  comme la v1 (déjà facturé par les 2 octets de drapeaux de
  `connection_table_bytes`).
- **Référence** : W. Heinzelman, A. Chandrakasan, H. Balakrishnan,
  *Energy-Efficient Communication Protocol for Wireless Microsensor
  Networks*, HICSS 2000 (LEACH : les chefs de grappe élus diffusent une
  annonce, les membres s'y rattachent).

### H2 — Copies passives : liens vers le seul destinataire (`passive_dst_links_only`)

- **Paramètre** : `passive_dst_links_only: bool`, v1 = `False`, v2 à
  tester : `True`.
- **Mécanisme** : une copie est *passive* si elle a 0 jeton (copie
  d'îlot, ou fantôme de la source), sauf si c'est la copie de la source et
  que sa prochaine réinjection est due (âge ≥ prochain palier de
  `reinjection_schedule_s`). Une copie sans jetons encore attribués ou à
  1 jeton (focus) est active. Si **toutes** les copies du porteur sont
  passives, `select_links` ne garde que les candidats destinataires de ses
  messages. Les liens que d'autres ouvrent vers lui restent utilisables.
- **Pourquoi elle ne peut pas passer** : elle vise l'énergie, pas la
  livraison. Elle peut même en coûter un peu : les îlots font 71 % des
  transferts, et H2 en coupe une partie : un porteur passif peut encore
  passer sa copie en îlot, mais seulement sur un lien ouvert par un autre.
  Cette part n'est pas mesurée. Si H2 revenait, il faudrait d'abord ajouter
  au diagnostic un compteur des transferts d'îlot faits par un porteur
  passif sur un lien qu'il a lui-même ouvert.
- **Ce qu'elle pourrait gagner ailleurs** : c'est la seule idée avec un
  levier énergie mesuré. 22 à 24 % des ouvertures de lien viennent de
  porteurs passifs, dont moins de 5 % vers le destinataire, et les
  connexions font 98,8 % de l'énergie algo. Borne haute : environ −20 %
  d'énergie algo (≈ −8 mAh par téléphone). Le gain réel serait plus faible :
  l'ouverture est facturée aux deux bouts, les liens ouverts par d'autres
  restent, et les créneaux libérés seront repris par d'autres porteurs.
  Critère possible : énergie algo à livraison égale (écart de livraison
  ≥ −0,1 point).
- **Coût et facturation** : rien de nouveau sur l'air ; moins de
  `connection_setup_mah` facturés. **RAM** : aucune.
- **Oracle** : aucun. Le porteur ne lit que son propre tampon et l'identité
  annoncée de ses voisins, que `select_links` lit déjà par défaut pour
  servir les destinataires en premier.
- **Référence** : T. Spyropoulos, K. Psounis, C. S. Raghavendra, *Spray and
  Wait: An Efficient Routing Scheme for Intermittently Connected Mobile
  Networks*, ACM WDTN 2005 (phase *wait* : une copie sans jeton ne va plus
  qu'au destinataire).

### H3 — Réinjection plus tôt (`reinjection_schedule_s`)

- **Paramètre** : existant, v1 = `(180.0, 360.0, 1200.0)`, v2 à tester :
  `(90.0, 180.0, 600.0)` (variante du 22 nov.).
- **Mécanisme** : la source rajoute des jetons à sa copie fantôme plus tôt
  si aucun ACK n'est arrivé.
- **Pourquoi elle ne peut pas passer** : les pertes ne viennent pas de
  copies trop rares (porteurs par message livré : 14 en médiane, 45 au
  p90), mais de destinataires qu'aucune copie n'approche (§1.3).
- **Ce qu'elle pourrait gagner ailleurs** : la queue de latence. Au-delà de
  10 min, il reste 4,1 % des messages (99,3 − 95,9 ; p90 370 à 424 s), et
  des jetons rendus à 90 s et 180 s au lieu de 180 s et 360 s visent ces
  messages lents. Sur la part ≤ 2 min, l'effet est faible : seul le palier
  de 90 s tombe avant 2 min. Critère possible : part ≤ 10 min. Coût :
  overhead en hausse (×1,10 dans l'ancien moteur), énergie presque
  inchangée. **RAM** : aucune.
- **Oracle** : aucun (l'ACK passe par le moteur, comme en v1).
- **Référence** : réinjection de la spec TIDE
  (`docs/algorithmes/specs/TIDE.md` §2.5).

### H4 — Pas de budget de synchronisation (`max_syncs_per_minute`)

- **Paramètre** : existant, v1 = `5`, v2 à tester : `None` (et `10` en
  variante intermédiaire).
- **Mécanisme** : un porteur sert autant de pairs par minute que ses liens
  et son budget d'antenne le permettent, îlots compris (`_sync_allowed`
  est testé avant la branche îlot).
- **Pourquoi elle ne peut pas passer** : même plafond. Le budget retarde
  des copies, il n'empêche pas d'atteindre un destinataire joignable.
- **Ce qu'elle pourrait gagner ailleurs** : 4,9 à 5,7 % des décisions sont
  refusées par ce budget, soit 3,1 à 3,8 millions de refus par run, îlots
  compris. Les lever accélère les îlots et la recherche. C'est l'idée la
  plus susceptible de relever la part ≤ 2 min (53,2 %). Le budget ne réduit
  plus l'énergie, puisque l'énergie vient des ouvertures de lien. Coût :
  overhead en hausse (plus de copies, déjà 99 par livraison), sans doute
  au-delà de +20 % avec `None` ; `10` est le compromis à mesurer. **RAM** :
  plus de fenêtres `_syncs`, des tampons plus remplis mais bornés à 100.
- **Oracle** : aucun.
- **Référence** : propre au projet (budget K de la spec TIDE).

## 3. Ce qui n'est pas proposé

- **B1, B2 du 2 oct.** : rejetés par ablation (§1.7). Rien dans le nouveau
  simulateur ne laisse penser que B1 (éviter les contacts denses) aide :
  la foule est partout, la portée se réduit déjà d'elle-même. B2 visait des
  copies d'îlot en trop ; avec un plafond de 0,7 point, il n'a rien à
  gagner.
- **Transitivité PRoPHET** : coût en O(N²) et tables plus grosses (RAM).
- **Retoucher `l_max`, `ρ_ref`, `ρ_cible`** : les sprays ne font que 9 % des
  transferts (§1.5).
- **Corriger les oracles hérités de la v1** (vue à 2 sauts des îlots, lecture
  gratuite de la batterie du contact, revue du 12 nov. §4.7) : ce serait une
  autre v1, pas une optimisation. La v2 n'en ajoutait aucun et ne
  s'appuyait pas davantage dessus.

## 4. Résultat

- **Aucune idée ne peut être retenue avec le critère actuel.** Le gain
  maximal est de 0,70 à 0,75 point par graine (§1.2), et celui qu'un
  routage peut aller chercher est d'environ 0,05 point (§1.3).
  L'orchestrateur a confirmé le critère (l'utilisateur est informé et peut
  encore changer d'avis). Le plan s'arrête donc à sa Task 0 : pas de
  `tide_v2` dans le code, pas de sweep.
- **Si l'utilisateur change de critère**, les candidats sont :
  - pour la part ≤ 2 min : H4, en testant `max_syncs_per_minute=10` à côté
    de `None` à cause du garde-fou d'overhead ;
  - pour l'énergie algo à livraison égale : H2 ;
  - pour la part ≤ 10 min : H3.
  H1 reste écartée (seuil de la porte, voir §2). Le plan est déjà écrit
  sans H1 : Task 2 supprimée, Task 3 (H2) autonome, sweep à 9 variantes.
  Il donne le code, les tests et les commandes ; il resterait à réécrire la
  règle de décision de la Task 5 selon le nouveau critère.
- **Validation** : à adoption 0,5, `tide` v1 livre 98,97 % sur la graine 1,
  soit 1,03 point de marge. Le réglage se fait sur le scénario à 0,25, où la
  marge est sous 1 point : cela ne change pas la conclusion.

## 5. Hors périmètre

`network.py`, `SimulationConfig` et ses défauts, `TideRouting` et
`TideGRouting` (aucune ligne, aucun défaut), les autres algorithmes.

## 6. Run de diagnostic (fait)

`diag_tide.py` rejoue `tide` v1 inchangé sur le scénario de réglage. Il
construit la config comme les scripts (`build_config`, `run_config_kwargs`,
`presets.mobility_factory`). Toutes les 10 s simulées, il relève les
porteurs de chaque message ouvert, la présence du destinataire dans le
voisinage d'un porteur, l'activité du destinataire, la part de relais et le
nombre de voisins. Il compte aussi les décisions et les choix de
`select_links`. Lancé par l'orchestrateur sur la VM, graines 1 et 2.
Ses rapports sont identiques à la baseline ; ses résultats sont aux §1.3 à
§1.5.
