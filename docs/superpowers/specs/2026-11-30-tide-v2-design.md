# TIDE v2 (`tide_v2`) — design

> **Statut** : design écrit le 30 nov. 2026 sur `feat/algos-v2` (commit
> `f3dafcc`), sans lancer de simulation. Les chiffres du nouveau simulateur
> (PR #51 radio, PR #52 perte de port) manquent encore : ils sont marqués
> `[À CHIFFRER : baseline]` (baseline v1 en cours sur la VM) ou
> `[À CHIFFRER : diag]` (run de diagnostic demandé, §6). Plan :
> `docs/superpowers/plans/2026-11-30-tide-v2.md`.

## Objectif

Une v2 de `tide` qui livre plus, sans toucher à `TideRouting` : `tide_g` et
`tide_g2` en héritent, donc aucun défaut de `TideRouting` ne change. La v2
est une sous-classe `TideV2Routing` enregistrée sous le nom `tide_v2`, dont
le constructeur porte les défauts v2. Chaque idée est un paramètre de
constructeur ; désactivées toutes, la v2 rend exactement le rapport de la v1.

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
  (2 000 téléphones).
- La perte de port est activée par `--set` : le code garde son défaut (un
  seul compartiment à 0 dB). Toute comparaison avec un run sans ce `--set`
  est fausse.

## 1. Diagnostic

### 1.1 Plafond de livraison

Sur la graine 1 du réglage (run de mesure, non archivé), `tide` v1 livre
**99,3 %** (`gossip_a` 99,6 %, `spray_wait` 91,7 %, `dasfv` 91,4 %). Il
reste **0,7 point** à gagner sur cette graine, moins que le seuil de
1 point. Graines 2 à 4 : `[À CHIFFRER : baseline]`.

Le gain moyen maximal possible est la moyenne, sur les graines 1 à 4, de
`100 × (1 − delivery_ratio_v1)`. **S'il est ≤ 1 point, ou si une graine est
à 100 %, le critère est mathématiquement hors d'atteinte** : aucune idée ne
peut être retenue, quel que soit son effet. C'est l'issue la plus probable.
Le plan (Task 0) en fait une porte : dans ce cas, on le dit et on ne lance
pas le sweep sans décision de l'utilisateur.

Une partie des pertes restantes est de toute façon hors de portée du
routage : destinataire parti (churn) ou batterie morte avant la livraison.
Leur part est `[À CHIFFRER : diag]` (`lost` du run de diagnostic).

### 1.2 Où vont les créneaux de liaison

Le moteur (`network._update_connections`) fait ouvrir des liens à tout
téléphone dont le tampon n'est pas vide, vers les voisins que choisit
`select_links` : par défaut les destinataires de ses messages, puis les plus
proches, dans la limite de `max_concurrent_links` = 6 (comptés aux deux
bouts). Deux décalages avec la logique de TIDE :

- **Les plus proches sont surtout des membres.** En foule, TIDE n'élit
  relais qu'une fraction `p = ρ_cible / ρ` des téléphones (`_elect`,
  `ρ_cible` = 15), et `decide` refuse tout spray vers un membre (seules les
  copies d'îlot passent). Ordre de grandeur, à 1 000 téléphones sur
  12 090 m² : un disque de 30 m (portée à 3 m² par personne) contient
  jusqu'à ~230 téléphones, un disque de 15 m en zone dense ~270 ; d'où
  `p` ≈ 6 à 15 %, et une probabilité `(1 − p)^6` ≈ 38 à 69 % que les six
  plus proches ne comptent **aucun** relais. Le spray attend alors que les
  liens inutiles se ferment (30 s sans données, puis 300 s avant de rappeler
  le même voisin) pour essayer d'autres voisins. Part réelle de relais et
  nombre de voisins : `[À CHIFFRER : diag]` (`relay_share`,
  `mean_neighbors`, `select_picks_relay / select_picks`).
- **Les copies passives occupent des créneaux.** La source garde une copie
  fantôme à 0 jeton jusqu'à l'ACK ou au TTL (1 800 s), et chaque copie
  d'îlot a 0 jeton. Une telle copie ne peut plus aller qu'au destinataire
  (ou en îlot), mais son porteur remplit quand même six liens vers ses plus
  proches voisins, qui occupent aussi un créneau chez ces voisins (relais
  compris). Part des ouvertures faites par un porteur dont toutes les
  copies sont passives : `[À CHIFFRER : diag]`
  (`select_calls_passive_sender / select_calls`).

### 1.3 Énergie

La revue du 12 nov. (`docs/revue/2026-11-12-realisme.md` §3.3 et §7, 400 à
1 200 personnes, nouvelle radio) mesure pour `tide` **99 à 99,6 % de
l'énergie algo dans les connexions**, 4,9 à 5,5 ouvertures de lien par
téléphone et par minute. Les octets émis ne pèsent presque rien : ce qui
coûte, c'est d'ouvrir des liens. Énergie algo et part des connexions sur le
réglage : `[À CHIFFRER : baseline]` (`avg_algo_energy_consumed_mah`,
`avg_connection_energy_consumed_mah`).

### 1.4 Latence

Ancienne radio (fusion du 28 oct., 4 000 téléphones) : latence moyenne
334 s, p95 1 040 s, 6,57 sauts. Nouvelle radio (revue du 12 nov.,
1 200 personnes dont 400 téléphones) : 114 s en moyenne, contre 37 s pour
`fresh_spray` et 12 s pour `epidemic`. Chaque saut coûte au moins
`connection_setup_s` = 12 s si le lien n'existe pas déjà. Parts livrées en
≤ 2 min et ≤ 10 min : `[À CHIFFRER : baseline]`. Temps avant la première
copie hors de la source et délai entre « un porteur voit le destinataire »
et la livraison : `[À CHIFFRER : diag]`.

### 1.5 Budget de synchronisation

`max_syncs_per_minute` = 5 borne les pairs servis par porteur et par minute,
**îlots compris** (`_sync_allowed` est testé avant la branche îlot). Il
avait été pensé pour limiter l'air et l'énergie ; or dans le nouveau moteur
l'énergie vient des ouvertures de lien, que ce budget ne réduit pas (un
tampon non vide ouvre ses liens quoi qu'il arrive). Il ne fait donc plus
que retarder des copies. Fréquence des refus : `[À CHIFFRER : diag]`
(`ignore_sync_budget`).

### 1.6 Radio (PR #51) et perte de port (PR #52)

- Portée liée à la foule (≈ 50 m en plein air, ≈ 30 m à 3 m² par personne,
  ≈ 15 m en zone dense) : beaucoup de voisins, donc `ρ` ≫ `ρ_cible` et peu
  de relais (§1.2), et des jetons initiaux faibles
  (`l_max √(ρ_ref/ρ)` ≈ 16 × √(10/230) ≈ 3). En foule, TIDE livre surtout
  par îlots. Répartition îlot / spray / focus : `[À CHIFFRER : diag]`
  (`forward_island`, `forward_spray`, `forward_focus`).
- Aléa corrélé sur 20 s et rappel après 300 s : un lien raté ne se rattrape
  pas à la seconde suivante, et un lien inutile fermé bloque ce voisin
  5 min.
- Perte de port : la moitié des téléphones perdent 5 ou 10 dB et voient
  moins de voisins. Pertes selon la perte de port du destinataire :
  `[À CHIFFRER : diag]` (`undelivered_dst_carry_*` contre
  `created_dst_carry_*`).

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
`max_syncs_per_minute=10` et `max_syncs_per_minute=None` : ces trois
réglages sont repris en H3 et H4, comme défauts de `TideV2Routing`
seulement.

## 2. Hypothèses

Quatre hypothèses. Désactivée, chacune redonne la v1. Pendant l'ablation,
`TideV2Routing()` les a toutes activées ; seules les retenues restent ensuite
dans le code, comme défauts.

### H1 — Liens d'abord vers les relais entendus (`relay_announce_s`)

- **Paramètre** : `relay_announce_s: Optional[float]`, v1 = `None`,
  valeur v2 à tester : `60.0`. Taille d'une annonce : attribut de classe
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
- **Effet attendu** : les créneaux de liaison vont aux voisins qui
  acceptent un spray (§1.2) ; spray plus rapide, latence plus basse, un peu
  de livraison sur les messages dont la source ou le destinataire part tôt.
  Gain de livraison borné par le plafond (§1.1).
- **Coût et facturation** : chaque annonce passe par
  `network._send_control_broadcast` : budget d'antenne, énergie tx de
  l'émetteur et rx de chaque récepteur, charge des canaux d'advertising,
  réceptions perdues sans renvoi. Ordre de grandeur : 6 à 15 % de
  1 000 téléphones, soit 60 à 150 relais × 16 o / 60 s ≈ 16 à 40 o/s
  émis sur tout le site, négligeable devant les données (31 000 o/s par
  radio). Les ouvertures de lien ne changent pas de nombre
  (six créneaux remplis dans les deux cas) ; risque : les relais, appelés
  par tous, saturent leurs six créneaux (le moteur saute alors les
  candidats pleins).
- **RAM** : une table `récepteur → {émetteur : heure}` élaguée toutes les
  `relay_announce_s` des entrées plus vieilles que la fenêtre ; ≈ 1 000
  récepteurs × quelques dizaines de relais entendus, moins de 10 Mo par
  processus. Le plan demande quand même de remesurer le pic RSS avant le
  sweep.
- **Oracle** : aucun ajout. Avant la connexion, le porteur ne lit que les
  annonces qu'il a **reçues** (facturées, perdables, jusqu'à 2 min de
  retard) ; s'il se trompe, il perd un lien, pas plus. `decide` lit toujours
  le rôle réel du contact une fois connecté, comme la v1 (déjà facturé
  par les 2 octets de drapeaux de `connection_table_bytes`).
- **Référence** : W. Heinzelman, A. Chandrakasan, H. Balakrishnan,
  *Energy-Efficient Communication Protocol for Wireless Microsensor
  Networks*, HICSS 2000 (LEACH : les chefs de grappe élus diffusent une
  annonce, les membres s'y rattachent). TIDE reprend déjà son élection
  tournante ; H1 en reprend l'annonce.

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
- **Effet attendu** : moins d'ouvertures de lien (énergie algo en baisse),
  et des créneaux libérés chez les voisins, relais compris. Une copie à
  0 jeton ne peut de toute façon que livrer ou partir en îlot ; la perte
  possible est l'îlot qu'un porteur passif aurait servi par un lien ouvert
  par lui. Effet sur la livraison : faible, dans un sens ou dans l'autre.
- **Coût et facturation** : rien de nouveau sur l'air ; moins de
  `connection_setup_mah` facturés.
- **RAM** : aucune.
- **Oracle** : aucun. Le porteur ne lit que son propre tampon et l'identité
  annoncée de ses voisins, que `select_links` lit déjà par défaut pour
  servir les destinataires en premier.
- **Référence** : T. Spyropoulos, K. Psounis, C. S. Raghavendra, *Spray and
  Wait: An Efficient Routing Scheme for Intermittently Connected Mobile
  Networks*, ACM WDTN 2005 (phase *wait* : une copie sans jeton ne va plus
  qu'au destinataire). H2 en tire la conséquence pour les liens.

### H3 — Réinjection plus tôt (`reinjection_schedule_s`)

- **Paramètre** : existant, v1 = `(180.0, 360.0, 1200.0)`, v2 à tester :
  `(90.0, 180.0, 600.0)` (variante du 22 nov.).
- **Mécanisme** : la source rajoute des jetons à sa copie fantôme plus tôt
  si aucun ACK n'est arrivé.
- **Effet attendu** : latence et part livrée en ≤ 10 min en hausse ; un
  peu de livraison sur les destinataires qui partent tôt. Le 2 oct.,
  `(60, 180, 600)` seul donnait +2,9 points dans l'ancien moteur.
- **Coût** : plus de copies, donc `overhead` en hausse (×1,10 le 2 oct.) ;
  énergie presque inchangée (les liens s'ouvrent de toute façon).
- **RAM** : aucune.
- **Oracle** : aucun (l'ACK passe par le moteur, comme en v1).
- **Référence** : réinjection de la spec TIDE
  (`docs/algorithmes/specs/TIDE.md` §2.5).

### H4 — Pas de budget de synchronisation (`max_syncs_per_minute`)

- **Paramètre** : existant, v1 = `5`, v2 à tester : `None` (et `10` en
  variante intermédiaire).
- **Mécanisme** : un porteur sert autant de pairs par minute que ses liens
  et son budget d'antenne le permettent, îlots compris.
- **Effet attendu** : copies d'îlot et sprays plus rapides en foule
  (§1.5) ; si `ignore_sync_budget` est presque nul dans le diagnostic,
  aucun effet et l'idée tombe à la porte du plan.
- **Coût** : `overhead` en hausse (plus de copies) ; énergie presque
  inchangée.
- **RAM** : baisse (plus de fenêtres `_syncs`) ; tampons plus remplis, mais
  bornés par `node_buffer_capacity` = 100.
- **Oracle** : aucun.
- **Référence** : propre au projet (budget K de la spec TIDE).

## 3. Ce qui n'est pas proposé

- **B1, B2 du 2 oct.** : rejetés par ablation (§1.7). Rien dans le nouveau
  simulateur ne laisse penser que B1 (éviter les contacts denses) aide :
  la foule est partout, la portée se réduit déjà d'elle-même. B2 visait des
  copies d'îlot en trop ; avec un plafond de 0,7 point, il n'a rien à
  gagner.
- **Transitivité PRoPHET** : coût en O(N²) et tables plus grosses (RAM).
- **Retoucher `l_max`, `ρ_ref`, `ρ_cible`** : en foule, les îlots livrent
  l'essentiel (§1.6) ; à revoir seulement si le diagnostic montre que les
  sprays comptent.
- **Corriger les oracles hérités de la v1** (vue à 2 sauts des îlots, lecture
  gratuite de la batterie du contact, revue du 12 nov. §4.7) : ce serait une
  autre v1, pas une optimisation ; la v2 n'en ajoute aucun et ne s'appuie
  pas davantage dessus.

## 4. Résultat probable

Avec 99,3 % sur la graine 1, la livraison ne peut guère gagner plus de
1 point. **Le plus probable est qu'aucune idée ne passe le critère**,
même si H1, H3 et H4 améliorent nettement la latence (parts ≤ 2 min et
≤ 10 min) et H2 l'énergie. On le rapportera tel quel, chiffres NICE
compris, sans changer les critères. Si aucune idée n'est retenue,
`tide_v2` est retiré du code (classe, registre, tests) et ce document reçoit
une section « Résultat » ; garder `tide_v2` identique à `tide` ne ferait
qu'un doublon dans les comparaisons.

## 5. Hors périmètre

`network.py`, `SimulationConfig` et ses défauts, `TideRouting` et
`TideGRouting` (aucune ligne, aucun défaut), les autres algorithmes.

## 6. Run de diagnostic demandé

Script hors dépôt :
`/private/tmp/claude-501/-Users-nils-Desktop-IMT-simu/d688bae3-7d71-4a8b-8460-ef8911afc765/scratchpad/diag_tide.py`
(à copier sur la VM hors du dépôt, lancé depuis la racine du dépôt). Il
rejoue `tide` v1 inchangé sur le scénario de réglage (même config que les
scripts : `build_config` + `run_config_kwargs` + `presets.mobility_factory`)
et mesure, toutes les 10 s simulées :

- pour chaque message non livré : destinataire jamais actif pendant le TTL,
  message jamais sorti de la source, copies sorties mais aucun porteur à
  portée du destinataire, ou porteur à portée sans livraison ; le tout
  aussi selon la perte de port du destinataire ;
- latence, temps avant la première copie hors de la source, délai entre
  « un porteur voit le destinataire » et la livraison ;
- part de relais, nombre moyen de voisins ;
- appels de `select_links` : liens choisis vers des destinataires, vers des
  relais, par des porteurs entièrement passifs ;
- décisions : transferts par raison (îlot, spray, focus), refus par
  membre, refus par budget de synchronisation.

Le rapport (`report`) doit être identique à la baseline sur les mêmes
graines : l'instrumentation ne fait que lire.
