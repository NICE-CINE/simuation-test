# GOSSIP-A v2 (`gossip_a_v2`) — design

> **Statut** : **révisée le 2 déc. 2026 : critère latence ou énergie**
> (§1), décidé par l'utilisateur le 1er déc. La première version (30 nov.,
> `feat/algos-v2`, commit `f3dafcc`) s'était arrêtée à la porte : avec le
> critère de +1 point de livraison, le plafond du gain était de 0,42 point
> (§7.1). Les chiffres viennent toujours de la baseline v1 de réglage
> (`archives/2026-11-30_12-08-26_comparaison_small.csv`, analysée dans
> `docs/resultats/2026-11-30-baseline-v1.md`) et du run de diagnostic des
> graines 1 et 2 (annexe), sans nouveau run. Le nouveau critère rend
> testable **B4** (places de lien réservées aux destinations, essayée à
> deux valeurs), avec **B1** (pairs les moins récemment reliés) en
> complément. Les autres idées sont écartées (§5.0). Code écrit, ablation faite et validée à la graine 42 (§7.2). Plan : `docs/superpowers/plans/2026-11-30-gossip_a-v2.md`.

## Objectif

Une v2 de `gossip_a` qui livre plus vite **ou** dépense moins d'énergie,
sans livrer moins, et sans toucher à `GossipARouting`. La v2 est une
sous-classe `GossipAV2Routing` enregistrée sous le nom `gossip_a_v2`, dont
le constructeur porte les défauts v2. Chaque idée y est un paramètre de
constructeur ; désactivées toutes, la v2 rend exactement le rapport de la
v1.

La livraison est saturée (99,58 %, toutes les pertes ont une destination
partie du site, §3.3) : elle ne sert plus que de garde-fou. La marge est
ailleurs :

- **latence** : 49,2 % des messages seulement sont livrés en 2 min au plus,
  et la moitié de la latence se perd au dernier saut (§3.2, point 8) ;
- **énergie** : les connexions font 94,7 % de l'énergie algo, et les six
  places de lien de chaque téléphone sont pleines en permanence (§3.6).

L'idée B4 vise les deux à la fois : moins de liens tenus, donc moins
d'ouvertures et de tenue, et des places libres pour les destinations.

## 1. Critères (décidés le 1er déc. 2026, communs à `gossip_a`, `tide` et `horizon`)

Mesurés sur le scénario de réglage (graines 1 2 3 4), appariés par graine
contre la v1 :

- Une idée, ou un ensemble d'idées, est **retenue** si :
  - **(L)** le gain moyen de `delivered_within_120s_ratio` dépasse
    **+2 points** et le gain est positif sur **chaque** graine, **ou**
  - **(E)** `avg_algo_energy_consumed_mah` baisse de plus de **10 %** en
    moyenne (rapport des moyennes < 0,90) et baisse sur **chaque** graine.
- **Garde-fous**, toujours : `delivery_ratio` moyen au plus **0,2 point**
  sous la v1 ; `overhead` et `avg_algo_energy_consumed_mah` au plus
  **×1,20** de la v1 (rapports des moyennes).
- On rapporte aussi `delivered_within_600s_ratio`, `avg_latency_s`,
  `p95_latency_s` et `delivery_ratio`.
- L'ensemble retenu doit lui-même passer le critère contre la v1. Méthode
  d'ablation de `dasfv_v2` et `spray_wait_v2` (tout activé, tout désactivé
  = v1, chaque idée seule, chaque idée retirée). Une idée qui ne passe pas
  est **retirée du code**.
- La graine 42 ne sert jamais au réglage, seulement à la validation (§2).
- **Alerte latence** (décision de l'orchestrateur, 2 déc., identique pour
  les trois algos) : si l'ensemble retenu ne passe que sur (E) et que la
  part ≤ 2 min moyenne baisse de plus de 2 points contre la v1, ou que la
  latence p95 moyenne augmente de plus de 20 %, le script de verdict
  affiche `ALERTE LATENCE`, à l'ablation comme à la validation. On
  s'arrête avant de passer l'ensemble en défauts : l'orchestrateur rapporte
  à l'utilisateur, qui décide. À la validation, on rapporte aussi L quand
  l'ensemble a été retenu sur E. B4 à la valeur 3 est le cas à risque
  (moins de liens, donc propagation plus lente).

Premier critère (30 nov., abandonné pour cet algo) : +1 point de
`delivery_ratio` en moyenne et sur chaque graine, garde-fous `overhead` et
énergie algo à ×1,20. Il est hors d'atteinte (§7.1).

## 2. Scénarios

- **Réglage** (graines 1 2 3 4) : `--size small --duration 3600
  --adoption 0.25 --reply-probability 0.5 --followup-probability 0.3
  --gps-fix-failure 0.1 --random-charge --schedule --churn --set
  'ble.carry_loss_bins=((0.5,0.0),(0.35,5.0),(0.15,10.0))'`. 4 000
  festivaliers dont 1 000 avec l'appli, mobilité `group`, warm-up 2 700 s,
  cooldown 1 800 s (= TTL), radio de foule du CLI (50 m en plein air,
  `body_loss_db=0.8`, fading à mémoire de 20 s). Durée d'un run v1 : environ
  1 h. Elle est de 59 min avec ~10 processus en parallèle, et de 58 et
  60 min pour les deux runs du diagnostic, lancés à deux. Pic RSS mesuré par
  le diagnostic : 0,43 Go.
- **Validation de `gossip_a_v2`** : le scénario de **réglage** avec la
  seule graine **42**, v1 et v2 (2 runs, ~1 h). Le scénario de validation
  de la mission (graines 42 1 2 3, `--adoption 0.5`, 2 000 téléphones)
  prend plus de 10 h par run pour `gossip_a` (§3.5) ; il reste celui de
  `tide` et `horizon`. Avec n = 1, le critère doit tenir dans le même sens
  (la métrique qui a retenu la v2 bouge dans le bon sens, garde-fous
  tenus), sans la marge de réglage graine par graine.
- La **perte de port** (`ble.carry_loss_bins` : 50 % en main à 0 dB, 35 %
  en poche à 5 dB, 15 % dans un sac à 10 dB) est activée par `--set` dans
  les deux scénarios, **sans changer les défauts du code** (le défaut reste
  un seul bac à 0 dB, perte de port désactivée). Un run sans ce `--set`
  n'est pas comparable.

## 3. Diagnostic

### 3.1 Chiffres

| Source | Livraison | ≤ 2 min | ≤ 10 min | Latence | Autres |
|---|---|---|---|---|---|
| Phase 1, ancienne radio (avant PR #51), 4 000 téléphones, 5 graines | 98,8 ± 0,1 % | non mesuré | non mesuré | moy. 120 s, p95 295 s | overhead 440 ; énergie algo 55,6 mAh/tél. |
| **Baseline v1 de réglage**, graines 1 à 4 (`archives/2026-11-30_12-08-26_comparaison_small.csv`) | **99,6 ± 0,2 %** (g1 99,64 / g2 99,44 / g3 99,54 / g4 99,71) | 49,2 ± 2,6 % | 99,3 ± 0,1 % | moy. 143 ± 6 s, p95 347 ± 21 s | 3,40 sauts ; overhead 486,1 ± 24,8 ; 1,42 Mo émis par message livré ; énergie algo 39,45 ± 0,69 mAh/tél., dont 94,7 % de connexions ; 533 882 ± 28 596 évictions ; réponses 99,5 % |
| Diagnostic, graines 1 et 2 (annexe) | 99,64 / 99,44 % | 50,6 / 49,1 % | 99,4 / 99,3 % | moy. 140 / 146 s | identique à la baseline (contrôle ci-dessous) |

Les chiffres de phase 1 viennent de l'ancienne radio (portée fixe de 30 m,
aléa indépendant à chaque tick, rappel immédiat) et d'un autre scénario
(adoption complète, sans churn) : ils servent au diagnostic, jamais à la
comparaison.

**Contrôle du diagnostic.** Son JSON vérifie que les messages créés et
livrés du rapport sont ceux qu'il a suivis : 1 918 / 1 911 sur la graine 1,
1 789 / 1 779 sur la graine 2. Sa livraison (0,99635 et 0,99441) est celle
de la baseline aux mêmes graines : le run instrumenté est bien le run de
`gossip_a`.

**Plafond de livraison (premier critère).** Gain moyen possible :
`100 − 99,58 = 0,42` point ; par graine, 0,36 / 0,56 / 0,46 / 0,29
(`docs/resultats/2026-11-30-baseline-v1.md` §3). Le critère de +1 point
est impossible.

**Baseline v1 par graine** (recalculée depuis le CSV ; parts en %, latences
en s, énergies en mAh par téléphone ; « connexions » =
`total_connection_energy_consumed_mah` divisé par le nombre de téléphones,
999 ou 1 000) :

| Graine | Messages | Livraison | ≤ 2 min | ≤ 10 min | Latence moy. | p95 | Overhead | Énergie algo | dont connexions |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 1 918 | 99,64 | 50,57 | 99,43 | 139,7 | 333,6 | 474,27 | 39,48 | 37,36 (94,6 %) |
| 2 | 1 789 | 99,44 | 49,13 | 99,27 | 146,0 | 357,9 | 472,63 | 38,95 | 36,90 (94,8 %) |
| 3 | 1 731 | 99,54 | 46,91 | 99,25 | 147,2 | 358,1 | 492,41 | 39,39 | 37,30 (94,7 %) |
| 4 | 1 719 | 99,71 | 50,20 | 99,36 | 140,4 | 338,0 | 505,24 | 40,00 | 37,87 (94,7 %) |

Ce qu'il faut atteindre : (L) plus de 51,2 % en ≤ 2 min en moyenne, au-dessus
de la v1 sur chaque graine ; ou (E) moins de 35,5 mAh d'énergie algo en
moyenne, sous la v1 sur chaque graine. Garde-fou de livraison : 99,38 % en
moyenne au moins, soit ~3,6 messages perdus de plus par graine.

### 3.2 Ce que le nouveau simulateur change pour `gossip_a` (code et diagnostic)

1. **La densité ne mesure plus le nombre de pairs servis.**
   `p = clamp(C / densité, P_MIN, 1)` vient du broadcast (Haas et al.) : un
   envoi touche tous les voisins, d'où un `p` qui baisse avec leur nombre.
   Ici chaque copie passe par une connexion (au plus
   `max_concurrent_links = 6`), mais `on_tick` compte tous les voisins à
   portée. **Mesuré** : la densité moyenne au-delà de `K_FLOOD` est de 93
   voisins (graines 1 et 2), donc `p = 4 / 93 ≈ 0,043`, ramené à
   `P_MIN = 0,05`. Les tirages se répartissent ainsi :

   | Graine | Tirages | ]0 ; 0,1[ | 0 (suppression par compteur) | 1 (`hops < K_FLOOD`) |
   |---|---|---|---|---|
   | 1 | 26,1 M | 57 % | 32 % | 2,2 % |
   | 2 | 24,6 M | 55 % | 34 % | 2,2 % |

   La propagation reste large. Au plus fort, la moitié au moins des messages
   non livrés avaient plus de 600 copies, sur 1 000 téléphones : médiane de
   604 copies sur la graine 1 et de 722 sur la graine 2, maximum de 860 et
   862.
2. **Les liens : peu vers les amis, un quart sans copie transmise.** Hypothèse de
   départ : le `select_links` de la base (destinations d'abord, puis les
   plus proches) relie surtout les membres du groupe. **Réfuté** : 5,1 %
   des ouvertures seulement vont vers un ami. En revanche, sur
   3,9 ouvertures par téléphone et par minute, 23 à 24 % rappellent un pair
   déjà relié dans les 300 s, et 27 à 28 % ne transportent aucune copie
   pendant les 12 s d'établissement et les 30 s d'inactivité qui suivent.
   Ces liens ne sont pas tout à fait vides : ils échangent les jetons de
   purge et les résumés.
   Les connexions font 94,7 % de l'énergie algo (baseline) : 37,4 sur
   39,5 mAh/tél. sur la graine 1.
3. **Porteur sans rien à propager : rare.** Seuls 1,8 à 2,0 % des appels à
   `select_links` trouvent un porteur dont aucun message ne serait plus
   propagé (tous supprimés par `K_SUP`, expirés ou à la limite de sauts).
4. **`h_max = 15` ne joue pas** : `TrafficConfig.message_ttl_hops = 8`
   coupe le relais avant, dans le moteur (`network._wanted`). La moyenne
   est de 3,4 sauts.
5. **Les tampons sont saturés.** Ils sont remplis à 82 % en moyenne et
   pleins dans 21 à 23 % des relevés. Il y a ~530 000 évictions par run,
   presque toutes par `choose_eviction`, dont ~1 250 de messages propres.
   Le diagnostic ne classe aucun message non livré en « copies disparues ».
   **Ce n'est pas une preuve d'absence de perte par éviction** : le script
   teste `dst_left_site` en premier. Un message dont la destination est
   partie avant l'expiration et dont toutes les copies ont aussi disparu est
   donc compté là. Les pertes par éviction sont seulement bornées par le
   plafond de 0,42 point.
6. **Destinations parties du site.** Avec `--churn`
   (arrivée uniforme sur 30 min, séjour uniforme de 30 min à 3 h), 30 % des
   téléphones partent avant la fin des 5 400 s (3 600 s mesurées + 1 800 s
   de cooldown ; `(3 600 − 900) / 9 000`). Tous les messages perdus ont
   une destination partie avant l'expiration (§3.3).
   Aucun téléphone n'est mort de batterie (`dead_node_count = 0`).
7. **Perte de port (PR #52)** : elle n'apparaît nulle part dans les pertes.
   Son seul effet visible est dans les octets retransmis (~1,1 Go par run).
8. **Latence : le dernier saut coûte plus que la propagation.** Le premier
   saut part en 0,5 s en médiane (moyenne 1 à 2,3 s), parce que la source
   inonde (`hops < K_FLOOD`). Entre le premier relevé où un porteur a la
   destination à portée radio et la livraison, il faut 49 s en médiane,
   68 à 72 s en moyenne et 148 à 162 s au 90ᵉ centile. Ces délais sont
   relevés toutes les 10 s, à ±10 s près. Ce dernier saut vaut à lui seul
   environ la moitié de la latence moyenne (140 à 146 s). C'est là que se
   perd l'objectif ≤ 2 min, tenu par 49 % des messages seulement (91 à
   93 % en ≤ 5 min, 99,3 % en ≤ 10 min). Une partie s'explique par l'établissement
   de la connexion (12 s). Le reste vient de la file d'attente avant
   d'obtenir une place de lien chez la destination, que le diagnostic n'a
   pas mesurée.

### 3.3 Où se perdent les messages restants

Classement des messages spontanés mesurés non livrés par le run de
diagnostic, dans l'ordre de priorité du script. Chaque message va dans la
première catégorie qui s'applique, donc `dst_left_site`, testée en premier,
capte tout message dont la destination est partie avant l'expiration, même
25 min après la création.

| Catégorie | Signification | Rattrapable ? | Graine 1 | Graine 2 |
|---|---|---|---|---|
| `dst_left_site` | destination partie (churn) avant l'expiration | inconnu : le diagnostic ne dit pas si elle était joignable avant son départ | **0,365 pt (7 messages)** | **0,559 pt (10 messages)** |
| `dst_battery_dead` | destination morte (batterie) | non | 0 | 0 |
| `never_left_source_*` | aucune copie n'a quitté la source | à peine | 0 | 0 |
| `copies_gone_*` | toutes les copies ont disparu avant l'expiration | oui (B2) | 0 | 0 |
| `dst_in_range_of_holder_not_delivered` | destination à portée d'un porteur, sans livraison | en partie (B4) | 0 | 0 |
| `dst_never_in_range_of_holder` | destination présente, jamais à portée d'un porteur | en partie (A, B1) | 0 | 0 |

**Tous les messages perdus ont une destination partie avant
l'expiration.** Le diagnostic ne dit pas si elle était joignable avant son
départ : on ne peut pas en conclure que ces pertes sont inévitables, ni
que les autres catégories sont vraiment vides, puisqu'elles ne sont testées
qu'après `dst_left_site`. La part rattrapable par le routage est seulement
bornée par le plafond de 0,42 point. Elle est probablement proche de 0 :
la moitié au moins de ces messages avaient plus de 600 copies au plus fort.
La porte repose sur le plafond seul ; il aurait fallu un nouveau run (heure
du départ comparée à la première présence à portée d'un porteur) pour en
faire une seconde preuve, et ce run n'est pas nécessaire.

### 3.4 Run de diagnostic

Script hors dépôt `diag_gossip_a.py`, dans le scratchpad de la session du
30 nov. Il lance `gossip_a` v1 sur le scénario de réglage. La config vient
de `compare_algorithms.build_config` + `run_config_kwargs` et la mobilité de
`presets.mobility_factory`, ce qui évite les deux pièges de `CLAUDE.md`. Une
sous-classe observe le run : elle ne tire aucun nombre aléatoire et ne
modifie aucun état lu par la v1. Lancé par l'orchestrateur sur la VM, pour
les graines 1 et 2 en parallèle. Principales sorties : annexe.

### 3.5 Coût CPU à l'adoption 0,5 (validation)

**Constat** (orchestrateur) : le run de validation de `gossip_a` v1, à
l'adoption 0,5 sur la graine 1, **n'avait pas fini après 7 h 36**. Il en
était à 6 500 s simulées sur 8 100, avec un RSS de 1,6 Go. Son rythme
tombe à ~0,04 s simulée par seconde dans la seconde moitié du run. À
l'adoption 0,25, le run complet prend ~1 h pour 0,43 Go.

**Cause probable (lecture du code, non profilée)** : la purge par jetons.

- Chaque téléphone garde ses jetons de purge dans un dictionnaire ordonné
  (`_purges[node]`), plafonné à `max_purge_tokens = 5000`, le plus ancien
  partant en premier.
- Chaque message livré, réponses et trafic du cooldown compris, ajoute un
  jeton qui se propage à presque tout le monde. Le stock de chaque
  téléphone grossit donc avec le nombre cumulé de livraisons, jamais avec
  le TTL : rien n'expire un jeton.
- `_sync_purges` compare puis fusionne les deux stocks entiers à chaque
  tick et pour chaque lien prêt où le porteur a un message
  (`tokens_a.keys() == tokens_b.keys()`, puis deux listes des manquants).
  Le coût par tick vaut donc nombre de liens × taille des stocks.
- À l'adoption 0,25, le trafic total (~3 500 livraisons par heure mesurée,
  réponses comprises) atteint à peine 5 000 jetons en fin de run.
- À l'adoption 0,5, le nombre de liens double, le trafic double, et le
  plafond est atteint vers la moitié du run. Dès lors, deux voisins n'ont
  jamais le même stock, puisque chacun a jeté ses plus anciens jetons à un
  moment différent. Chaque synchronisation réinjecte chez l'un les jetons
  que l'autre a gardés, ce qui fait partir d'autres jetons anciens, et ainsi
  de suite : un brassage permanent, en O(5 000) par lien et par tick.
- Cela colle avec le calendrier (effondrement en seconde moitié) et avec la
  mémoire. Les stocks pèsent 2 000 téléphones × 5 000 entrées de dict, de
  l'ordre du Go, contre ~0,3 Go à l'adoption 0,25 : c'est l'écart de RSS
  observé (1,6 Go contre 0,43).

Les autres coûts qui croissent avec l'adoption ne changent pas avec le
temps : `choose_eviction` (100 rangs à chaque éviction) et les tirages de
`decide`. Ils expliquent un run plus lent du début à la fin, pas un
effondrement en seconde moitié.

**Pour confirmer sans relancer de simulation** : si le run de validation
tourne encore, `py-spy dump --pid <pid du worker>` (quelques fois), ou
`py-spy record -d 60 -o gossip_a_validation.svg --pid <pid>` doit montrer
`_sync_purges` / `_add_purges` en tête. Sinon, l'hypothèse reste ouverte
(§6). Depuis le 1er déc., la validation de `gossip_a_v2` se fait au
réglage avec la graine 42 (§2) : ce coût ne bloque plus la mission.

### 3.6 Énergie : les places de lien sont pleines (déduit, 2 déc.)

Calcul fait depuis l'annexe et `EnergyConfig`, sans nouveau run (graine 1 ;
la graine 2 donne les mêmes ordres de grandeur) :

- **Ouverture** : chaque ouverture coûte `connection_setup_mah` =
  12 s × 14,5 mA = 0,0483 mAh **aux deux bouts**. 265 978 ouvertures ×
  2 × 0,0483 / 999 téléphones = **25,7 mAh/tél.**, soit 69 % de l'énergie
  de connexion (37,36) et 65 % de l'énergie algo (39,48).
- **Tenue** : le reste, **11,6 mAh/tél.** (29 % de l'énergie algo), est
  facturé à 3 mA par lien prêt au-delà du premier. Sur 1,12 h de présence
  moyenne par téléphone (67 106 minutes-téléphone, rapport
  `openings / openings_per_phone_per_min`), cela fait 3,5 liens en plus du
  premier : **~4,5 liens prêts** en moyenne.
- **Liens en établissement** : 3,96 ouvertures par téléphone et par minute
  côté appelant, donc 7,9 bouts de lien ; à 12 s chacun, **~1,6 lien** est
  en cours d'établissement à tout instant.
- **Total : ~6 places occupées sur 6** (`max_concurrent_links`). Chaque
  téléphone a toujours un message à proposer (98 % des appels à
  `select_links`, §3.2 point 3) et remplit donc toutes ses places avec ses
  voisins les plus proches. Un lien vit ~45 s (6 places / 7,9 ouvertures
  par minute) : 12 s d'établissement, l'échange des résumés et de la purge,
  quelques copies, puis 30 s d'inactivité avant la fermeture. Le reste
  (tx/rx, ~2,1 mAh, 5 %) dépend des copies.
- **Conséquence pour l'énergie** : seul le nombre de liens tenus peut faire
  baisser l'énergie algo de plus de 10 %. Moins de copies (idée A
  inversée) ne change ni les ouvertures ni la tenue, puisque le tampon
  n'est jamais vide.
- **Conséquence pour la latence** : la destination a presque toujours ses
  six places prises. Un porteur qui l'entend doit attendre qu'une place se
  libère chez elle *et* chez lui, puis 12 s d'établissement. C'est
  cohérent avec le dernier saut de 49 s en médiane (§3.2, point 8), mais la
  part de cette attente due aux places pleines n'est pas mesurée.

## 4. Run de diagnostic : ce qu'il mesure

- Le classement du §3.3.
- Les latences : parts livrées en ≤ 120, 300 et 600 s, délai du premier
  saut, délai entre « destination à portée d'un porteur » et la livraison.
- Les liens : ouvertures par téléphone et par minute, part vers un ami,
  part des rappels d'un même pair en moins de 300 s, part des ouvertures
  sans aucune copie transmise.
- La part des appels à `select_links` où le porteur n'a plus rien à
  propager.
- Les évictions (dont celles de messages propres) et le remplissage des
  tampons.
- L'histogramme de `p`, la densité moyenne au-delà de `K_FLOOD` et le pic
  RSS.

## 5. Hypothèses

Chacune est un paramètre de constructeur de `GossipAV2Routing`, sa valeur
v1 redonnant le code de la v1. Aucune ne touche `decide`. Aucune ne peut
gagner plus de 0,42 point de livraison (plafond, §3.1).

### 5.0 Reclassement selon le critère du 1er déc. (2 déc. 2026)

L = part ≤ 2 min, E = énergie algo. Effets attendus estimés depuis §3.2 et
§3.6, contre la v1 au réglage.

| Idée | Vise | Effet attendu | Décision |
|---|---|---|---|
| A — `c`, `k_flood`, `k_sup` | aucun | Relevés : copies et évictions en plus, L à peine (le goulot est le dernier saut). Baissés : overhead en moins, mais E ≈ ×1,00 (les liens s'ouvrent tant que le tampon n'est pas vide, §3.6) et L en baisse. | **écartée** (ne vise ni L ni E ; pas de phase A) |
| B1 — `link_choice` | les deux, faible | Seule : nombre d'ouvertures inchangé (93 voisins, il y a toujours un candidat), E ≈ ×1,00, voire en hausse (les pairs jamais reliés sont souvent plus loin : liens plus courts, plus d'ouvertures et de renvois) ; les 23 % de rappels d'un pair déjà relié deviennent des pairs neufs, L de 0 à +1 point. Seule, elle ne peut atteindre aucun seuil ; sa seule justification est de compléter B4 (chaque place rare va à un pair qui a quelque chose de neuf), ce que vérifie la règle de retrait. | **testée**, complément de B4 |
| B2 — `source_custody` | livraison seule | ≤ 0,42 point de livraison, rien sur L ni E | **écartée** |
| B3 — `quiet_links` | E | Ne joue que sur 1,8 à 2,0 % des appels à `select_links` : au plus ~2 % des ouvertures, soit ~−1,3 % d'énergie algo (2 % × 65 %) | **écartée** (ne peut pas atteindre −10 %) |
| B4 — `reserved_dst_slots` | **les deux** | Valeur 3 : plafond souple de ~3 liens tenus au lieu de ~6, E ×0,5 à ×0,7 ; places libres chez les destinations, L de +1 à +5 points (incertain : la réserve ne sert qu'aux sources, adressage anonyme de GOSSIP-A ; pour les relais seul joue le plafond). Valeur 1 : E ×0,85 à ×0,95, L 0 à +2 points. Risque : L en baisse si la propagation ralentit (alerte latence, §1). | **testée, à deux valeurs** (3 par défaut, 1 en repli) |
| C — `purge_token_ttl` | aucun (temps de calcul) | Livraison, L et E inchangés ; utile seulement à l'adoption 0,5, que la validation de `gossip_a_v2` n'utilise plus (§2) | **écartée** (reste une piste, §6) |
| N1 — liens seulement avec une copie fraîche (nouvelle, 2 déc.) | E | De l'ordre de 13 à 25 copies reçues par téléphone et par minute (overhead 474 sur ~1 900 messages livrés et ~1 600 réponses, sur 67 min de présence) : un téléphone a presque toujours une copie de moins de 60 s, la règle ne jouerait presque jamais, sauf à une fenêtre de quelques secondes où elle redevient B3 | **écartée** |
| N2 — fermer un lien pour la destination (nouvelle, 2 déc.) | L | Libérerait une place dès qu'un porteur entend la destination ; mais un algorithme ne ferme pas de connexion, c'est le moteur (`network._update_connections`) | **écartée** (hors périmètre : `network.py`) |

Restent **deux idées** dans l'ablation : B4 (à deux valeurs) et B1, soit
un plan factoriel complet de 6 variantes (plan, Task 5). Les sections
ci-dessous gardent le texte du 30 nov., avec en tête de chacune ce qui a
changé.

**Risque commun de B4 et B1** : ils reposent sur la découverte parfaite des
voisins du simulateur. Un téléphone y reconnaît à chaque seconde la
destination parmi ses voisins, sans délai ni coût. C'est la limite n° 2 de
`docs/revue/2026-11-12-realisme.md`, déjà relevée pour `dasfv_v2` et
`spray_wait_v2` (`docs/resultats/2026-12-01-optimisation-v2.md` §7). La
`select_links` de la base s'appuie déjà dessus, mais B4 en dépend plus :
une place réservée à une destination qu'on ne découvre pas reste vide. Le
gain mesuré sera une borne haute, à écrire dans les Faiblesses de la
fiche.

### A — Réglage de `C`, `K_FLOOD`, `K_SUP` (paramètres existants)

> **2 déc. : écartée.** Elle ne vise ni L ni E (§5.0).

- **Mécanisme** : relever `p` au-delà de `K_FLOOD` (`c=12.0`, `k_flood=3`,
  `k_sup=6`) pour compenser la densité gonflée par la portée de 50 m.
- **Après diagnostic** : la propagation n'est pas le goulot. Le premier
  saut part en 0,5 s et la moitié au moins des messages non livrés ont eu
  plus de 600 copies. Le
  relèvement ajouterait des copies dans des tampons déjà pleins à 82 %,
  donc de l'overhead, des évictions et du CPU.
- **Potentiel** : nul sur la livraison, faible sur la part ≤ 2 min (perdue
  au dernier saut, §3.2 point 8), négatif sur le coût. **Le sens utile est
  l'inverse** : baisser `c`, `k_flood` ou `k_sup` pour couper l'overhead
  (486) et les évictions sans toucher à la livraison. Ce serait une
  hypothèse de coût, à tester seulement avec un critère de coût.
- **Coût, RAM, oracle** : copies facturées par le moteur ; buffers bornés à
  100 ; mêmes lectures que la v1.
- **Références** : Haas, Halpern, Li, *Gossip-Based Ad Hoc Routing*,
  INFOCOM 2002 ; Ni et al., *The Broadcast Storm Problem*, MobiCom 1999.
- **Paramètres** : `c` (v1 4.0), `k_flood` (v1 2), `k_sup` (v1 3).

### B1 — Choix des liens par ancienneté de la dernière ouverture de lien

> **2 déc. : testée, en complément de B4** (§5.0). Seule, elle ne change
> pas le nombre de liens tenus, donc presque pas l'énergie. Avec B4, il ne
> reste que ~3 places par téléphone : les donner à des pairs pas reliés
> depuis 10 min plutôt qu'aux mêmes voisins proches doit compenser une
> partie de la propagation perdue. Elle est gardée seulement si elle passe
> la règle de retrait (plan, Task 6). Le code retient l'heure de la
> dernière **ouverture** d'un lien avec chaque pair (pas du dernier
> échange de données).
>
> **Risque sur l'énergie** : les pairs jamais reliés sont souvent plus
> loin que les voisins proches déjà reliés. Les liens qu'elle choisit
> durent donc moins (sortie de portée), ce qui fait plus d'ouvertures, et
> coûtent plus de renvois (terme de signal faible). Seule, elle ne peut
> atteindre ni le seuil L ni le seuil E.

- **Mécanisme** : `select_links` garde les destinations en tête, puis range
  les autres voisins du jamais relié (ou dont le dernier lien a été ouvert
  il y a plus de `link_memory_s`) au plus récemment relié, la distance
  départageant les ex aequo. C'est le terme « nouveauté » du §6.1 de la spec d'origine.
- **Après diagnostic** : la prémisse « les liens vont aux amis » est
  réfutée (5 %). En revanche, 23 % des ouvertures rappellent un pair relié
  il y a moins de 5 min et 27 % ne transmettent aucune copie (elles
  échangent quand même jetons de purge et résumés). Or les connexions font
  94,7 % de l'énergie algo.
- **Potentiel** : énergie algo. Si l'idée supprimait toutes les ouvertures
  sans copie transmise, le gain resterait inférieur à ~27 % de la part « ouverture » de
  l'énergie de connexion, la part « tenue » ne bougeant pas. En pratique,
  le gain serait bien moindre, et des liens plus longs coûtent des renvois.
  Effet sur la part ≤ 2 min incertain.
- **Coût** : aucun octet nouveau. **RAM** : `_linked[node][peer]`, ~6 Mo à
  1 000 téléphones. **Oracle** : aucun (ses propres connexions, annonces
  des voisins, même approximation de distance que la base).
- **Références** : spec GOSSIP-A §6.1 ; A. Demers et al., *Epidemic
  Algorithms for Replicated Database Maintenance*, PODC 1987 ; R. Karp,
  C. Schindelhauer, S. Shenker, B. Vöcking, *Randomized Rumor Spreading*,
  FOCS 2000.
- **Paramètres** : `link_choice` (v1 `"nearest"`, candidat
  `"least_recent"`), `link_memory_s` (600.0).

### B2 — Garde du message propre par la source

> **2 déc. : écartée.** Elle ne vise que la livraison (§5.0).

- **Mécanisme** : dans `choose_eviction`, une source évince ses propres
  messages en dernier, tant qu'ils ne sont ni purgés ni expirés.
- **Après diagnostic** : cible non mesurable. Il y a ~1 250 évictions de
  messages propres par run, et la catégorie « copies disparues » est vide.
  Mais elle n'est testée qu'après `dst_left_site` (§3.3), qui peut la
  masquer.
- **Potentiel** : au plus le plafond de 0,42 point, probablement proche de 0. **Coût, RAM** : nuls. **Oracle** :
  aucun (`message.src_id`).
- **Références** : K. Fall, *A Delay-Tolerant Network Architecture for
  Challenged Internets*, SIGCOMM 2003 ; A. Lindgren, K. S. Phanse,
  *Evaluation of Queueing Policies and Forwarding Strategies for Routing in
  Intermittently Connected Networks*, COMSWARE 2006.
- **Paramètre** : `source_custody` (v1 `False`).

### B3 — Porteur silencieux

> **2 déc. : écartée.** Elle vise E, mais ne joue que sur ~2 % des appels :
> ~−1,3 % d'énergie algo au mieux (§5.0).

- **Mécanisme** : un porteur qui n'a plus rien à propager n'ouvre de liens
  que vers les destinations à portée.
- **Après diagnostic** : la situation ne concerne que 1,8 à 2,0 % des
  appels à `select_links`, sous le seuil de 20 % prévu par le plan.
- **Potentiel** : négligeable, même sur l'énergie. **Coût** : un parcours
  du buffer par appel. **RAM, oracle** : aucun.
- **Références** : P. Levis, N. Patel, D. Culler, S. Shenker, *Trickle*,
  NSDI 2004.
- **Paramètre** : `quiet_links` (v1 `False`).

### B4 — Places de lien réservées aux destinations

> **2 déc. : l'idée principale de la v2, testée à deux valeurs** (3 par
> défaut, 1 en repli). Révisée : avec une réserve de 3, ce n'est plus une
> petite réserve mais un plafond souple du nombre de liens tenus, qui vise
> l'énergie autant que la latence (§3.6).

- **Mécanisme** : `select_links` reçoit `max_links` = places libres du
  téléphone (6 moins ses liens tenus ou en établissement). Il passe
  d'abord les destinations des messages **dont il est la source**
  (`m.src_id == sender.id`), puis au plus `max_links − reserved_dst_slots`
  autres voisins, les plus proches d'abord. Un téléphone qui tient déjà
  `6 − reserved_dst_slots` liens n'appelle donc plus que ses propres
  destinations. Avec `reserved_dst_slots = 3`, il garde au moins 3 places
  pour elles.
- **Adressage anonyme** (décision de l'orchestrateur, 2 déc.) : dans
  GOSSIP-A, un relais ne voit qu'une étiquette HMAC et ne connaît pas le
  destinataire (`docs/algorithmes/specs/GOSSIP-A.md` §2.2-2.3, §6.1). Pour
  une copie relayée, seul le plafond s'applique : aucune place n'est
  réservée à sa destination. Celle-ci garde le « destinations d'abord »
  de la `select_links` de base, mais à l'intérieur des places plafonnées.
  C'est une limite héritée de la v1 (qui utilise cette `select_links` sans
  modéliser les étiquettes), que B4 n'étend pas. La partie E de B4 est
  intacte.
- **Plafond souple** : la règle ne vaut que pour les liens qu'un téléphone
  ouvre lui-même. Un voisin qui tient moins de 3 liens peut encore
  l'appeler, jusqu'aux 6 places. Comme tous les téléphones suivent la même
  règle, seuls ceux qui ont peu de liens appellent : le nombre moyen de
  liens tenus doit tomber vers 3 à 4, au lieu de ~6 (§3.6).
- **Effet attendu, énergie (E)** :
  - Valeur 3 : si la durée de vie d'un lien ne change pas, les ouvertures
    baissent comme le nombre de liens tenus, de ~6 à ~3-4 (×0,5 à ×0,65),
    soit −9 à −13 mAh sur 25,7. La tenue passe de ~3,5 à ~1,5-2 liens au
    delà du premier, soit −5 à −7 mAh sur 11,6. Énergie algo estimée
    **×0,5 à ×0,7** : le critère E (×0,90) a de la marge.
  - Valeur 1 : plafond de ~5 liens, **×0,85 à ×0,95**, à la limite du
    critère.
- **Effet attendu, latence (L)** : le dernier saut prend 49 s en médiane
  et 68 à 72 s en moyenne, dont 12 s d'établissement incompressibles. Si
  la moitié au moins du reste est l'attente d'une place libre chez la
  destination ou chez le porteur, la réserve le raccourcit de 20 à 30 s.
  Entre 2 et 5 min, la distribution des latences compte en moyenne
  ~0,23 point de messages par seconde (50,8 % des livrés à 120 s, 93,0 %
  à 300 s, graine 1) : soit +4 à +7 points en ≤ 2 min pour la valeur 3 si
  toute place libérée servait la livraison. Mais la réserve ne sert
  qu'aux sources (adressage anonyme ci-dessus) ; pour un relais qui entend
  la destination, seule joue la place libérée par le plafond, chez lui et
  chez elle. Estimation revue : **+1 à +5 points** pour la valeur 3, 0 à
  +2 pour la valeur 1, et possiblement négatif si la propagation ralentit
  (risques ci-dessous ; alerte latence, §1). Hypothèse non mesurée : le
  diagnostic n'a pas séparé l'attente de place du reste du dernier saut.
- **Risques** :
  - Propagation plus lente : moins de liens par porteur, et la source
    n'inonde (`hops < K_FLOOD`) que vers ses liens. Cela peut annuler le
    gain en latence et coûter de la livraison : le garde-fou (−0,2 point,
    ~3,6 messages par graine) se joue sur des destinations qui partent du
    site. D'où la valeur 1 en repli, et B1 en complément.
  - Découverte parfaite du simulateur (§5.0) : une place réservée ne sert
    que si la destination est reconnue parmi les voisins.
  - Énergie gagnée, latence perdue : si B4(3) passe sur E en faisant
    baisser la part ≤ 2 min, l'alerte latence (§1) arrête le passage en
    défauts.
- **Coût facturé** : aucun octet nouveau. **RAM** : aucune (moins de liens,
  donc moins de sessions et de tirages refusés en mémoire). **Oracle** :
  aucun de plus que la v1. Les places réservées ne vont qu'aux
  destinations de ses propres messages, qu'une source connaît ; il lit
  aussi les identifiants des voisins (comme la `select_links` de la base)
  et son propre nombre de places libres. La priorité donnée aux
  destinations des copies relayées est celle de la base, héritée de la v1
  (un relais réel ne les connaît pas) : limite signalée, pas étendue.
- **Références** : propre au projet (`BleConfig.max_concurrent_links`) ;
  même levier que `spray_wait_v2` (`useful_links_only`, énergie algo
  ×0,26), qui coupe les liens vers les non-destinations quand ils ne
  transportent rien.
- **Paramètre** : `reserved_dst_slots` (v1 `0`, défaut v2 `3`, repli `1`).

### C — Jetons de purge bornés par le TTL (CPU, ajoutée après le diagnostic)

> **2 déc. : écartée de l'ablation.** Elle ne vise que le temps de calcul à
> l'adoption 0,5, que la validation de `gossip_a_v2` n'utilise plus (§2).
> Elle reste une piste (§6).

- **Mécanisme** : chaque jeton garde l'expiration du message
  (`creation_time + ttl_s`, connue à la livraison comme pour les ACK du
  moteur) et disparaît à cette date. Un jeton d'un message expiré ne
  protège plus rien, puisque les copies ont expiré avec lui. La
  synchronisation pourrait aussi ne transmettre que les jetons ajoutés
  depuis le dernier échange avec ce pair, comme le résumé du moteur par
  `_Connection`.
- **Effet attendu** : le stock ne dépasse plus le nombre de livraisons
  d'un TTL. Le brassage au plafond de 5 000 disparaît (§3.5), et avec lui
  l'effondrement du rythme et une partie de la RAM à l'adoption 0,5.
  Livraison inchangée ou à peine touchée.
- **Coût radio** : inchangé, puisque PURGE_SYNC est un Bloom de taille fixe
  facturé `purge_sync_bytes` par connexion. **RAM** : en baisse.
  **Oracle** : aucun.
- **Potentiel** : temps de calcul de la validation, peut-être d'un facteur
  important (à confirmer par le profil du §3.5).
- **Remarque** : si seule la synchronisation incrémentale était faite, à
  résultats identiques, ce serait une accélération pure de la v1, du type
  « cache de `decide` » déjà testé par `test_decide_cache_leaves_results_unchanged`.
  Elle ne relève alors pas d'une v2, et c'est à l'utilisateur de décider
  (§6).
- **Références** : Zhang, Neglia, Kurose, Towsley, *Performance Modeling of
  Epidemic Routing*, Computer Networks 2007 (schémas IMMUNE / VACCINE de
  purge après livraison).
- **Paramètre envisagé** : `purge_token_ttl` (v1 `False`).

## 6. Pistes ouvertes pour l'utilisateur

1. **Autre critère pour `gossip_a`** : *tranché le 1er déc.* (§1). B4 et
   B1 sont testées ; A-inversée (baisser `c`, `k_flood` ou `k_sup`) est
   écartée, car elle ne baisse que l'overhead, qui n'est pas un critère
   (§5.0).
2. **Coût CPU à l'adoption 0,5** : confirmer la cause (§3.5) par un profil
   `py-spy`. Décider ensuite entre une accélération à résultats identiques
   dans la v1, avec un test doré comme pour le cache de `decide`, et
   l'idée C. Sans objet pour la mission tant que la validation de
   `gossip_a_v2` reste au réglage (§2).
3. **Attente de place au dernier saut** : l'effet attendu de B4 sur L
   suppose qu'une bonne part du dernier saut est l'attente d'une place
   libre (§3.6). L'ablation le mesure directement ; un diagnostic dédié
   n'est utile que si B4 échoue sur L sans qu'on sache pourquoi.

## 7. Résultat

### 7.1 Première porte (30 nov., critère de livraison)

- **Porte de la Task 0 : fermée.** Plafond du gain moyen 0,42 point (0,29
  à 0,56 par graine), inférieur au +1 point exigé
  (`docs/resultats/2026-11-30-baseline-v1.md` §3).
- **Diagnostic** : tous les messages perdus ont une destination partie
  avant l'expiration. Le diagnostic ne dit pas si elle était joignable avant
  son départ. La part rattrapable est bornée par le plafond de 0,42 point,
  et probablement proche de 0 : la moitié au moins des messages perdus
  avaient plus de 600 copies (§3.3).
- **Décision de l'orchestrateur, critères de l'utilisateur inchangés** :
  arrêt avant le code. Aucun fichier `gossip_a_v2`, aucune entrée de
  registre, aucun sweep de phase A ni d'ablation. `gossip_a` reste tel
  quel.
- Ce que les données disent au-delà du critère : la part ≤ 2 min (49 %)
  est perdue au dernier saut (B4) ; un quart des ouvertures de lien ne
  transmet aucune copie (B1) ; le run à l'adoption 0,5 est limité par le CPU,
  vraisemblablement par la synchronisation des jetons de purge (C).

### 7.2 Critère latence ou énergie (ablation et validation faites le 2 déc.)

Ablation : `archives/2026-12-02_20-26-50_sweep_gossip_a_v2.csv` (+ `.json`,
commit `ad66306`, `dirty: False`), 6 variantes x graines 1 à 4, 24 runs,
22 h 11 de CPU (20 h 26 à 22 h 24 le 2 déc.), pic mémoire du scope 4,4 Go
à 12 workers, aucun OOM. La ligne v1 est identique à la baseline `gossip_a`.
Chiffres recalculés depuis le CSV, moyennes sur 4 graines, écarts contre la
v1 :

| Variante | Livraison | ≤ 2 min | ≤ 10 min | Latence / p95 | Overhead | Énergie algo | Verdict |
|---|---|---|---|---|---|---|---|
| v1 | 99,58 % | 49,2 % | 99,3 % | 143 / 347 s | x1,00 | 39,45 | — |
| B4=1 | 99,68 % | 54,8 % (+5,57 ; +5,16 +3,86 +7,22 +6,05) | 99,4 % | 130 / 325 s | x0,84 | 36,20 (x0,92) | PASS L |
| B4=1 + B1 | 99,72 % | 55,4 % (+6,17) | 99,6 % | 127 / 316 s | x0,97 | 36,96 (x0,94) | PASS L |
| B4=3 + B1 | 99,58 % | 49,0 % (−0,24) | 99,1 % | 147 / 362 s | x0,73 | 25,14 (x0,64) | PASS E, sans alerte |
| B4=3 | 99,67 % | 46,6 % (−2,61) | 99,1 % | 153 / 376 s | x0,60 | 24,19 (x0,61) | PASS E, ALERTE LATENCE |
| B1 | 99,71 % | 50,4 % (+1,20) | 99,4 % | 141 / 341 s | x1,06 | 39,84 (x1,01) | échec |

- **B4** est l'idée qui compte : la valeur 1 gagne en latence (L) et un peu
  d'énergie ; la valeur 3 divise l'énergie par 1,6 au prix de la latence
  (alerte quand B1 est absente).
- **B1** échoue au test de retrait dans les deux ensembles : dans B4=3,
  +2,37 points en 2 min contre B4=3 seule mais −0,12 sur la graine 4 et
  overhead x1,22 ; dans B4=1, +0,60 point (+0,10 +0,67 −0,06 +1,69),
  overhead x1,15.
- **Décision de l'utilisateur (2 déc.) : deux versions.** `gossip_a_v2`
  (B4=1, B1 coupée par défaut, retenue sur L) et `gossip_a_v2_eco` (B4=3 +
  B1, retenue sur E, B1 gardée malgré l'échec de justesse au test de
  retrait : sans elle, l'énergie passerait sans la latence). Registre :
  `gossip_a_v2_eco` juste après `gossip_a_v2`.
- **Validation à la graine 42 (scénario de réglage, adoption 0,25)** : faite.
Archive : `archives/2026-12-02_22-56-29_comparaison_small.csv` (+ `.json`, commit `4e88ec4`, `dirty: False`). Scénario de **réglage** (adoption 0,25), **graine 42 seule**, n = 1. Chiffres recalculés depuis le CSV ; écarts contre la v1 entre parenthèses.

| Variante | Livraison | ≤ 2 min | ≤ 10 min | Latence / p95 | Overhead | Énergie algo (mAh) | Verdict |
|---|---|---|---|---|---|---|---|
| v1 (`gossip_a`) | 99,57 % | 53,7 % | 99,4 % | 134 s / 333 s | ×1,00 | 39,83 | — |
| `gossip_a_v2` | 99,57 % (±0) | 58,2 % (+4,44) | 99,3 % (−0,12) | 125 s / 329 s | ×0,81 | 36,49 (×0,92) | PASS L |
| `gossip_a_v2_eco` | 99,51 % (−0,06) | 52,7 % (−1,05) | 99,1 % (−0,37) | 140 s / 355 s (p95 ×1,06) | ×0,72 | 25,26 (×0,63) | PASS E |

Le sens est confirmé pour les deux versions (L pour `gossip_a_v2`, E pour `gossip_a_v2_eco`), garde-fous tenus, sans alerte de latence. Limite : une seule graine, sans marge graine par graine ; le scénario de validation de la mission (adoption 0,5, graines 42 1 2 3) n'est pas fait (plus de 10 h par run pour `gossip_a`).

## Hors périmètre

`network.py`, `SimulationConfig` et ses défauts (la perte de port reste
activée par `--set`), `traffic.py` (éviction FIFO à la création), les autres
algorithmes, et les défauts de `GossipARouting` (la v1 reste intacte).

## Annexe : diagnostic (graines 1 et 2, scénario de réglage)

Sortie JSON du script, lancé par l'orchestrateur sur la VM le 30 nov. Les
fichiers bruts (`diag_out/diag_gossip_a_seed{1,2}.json`) sont dans le
scratchpad de la session, qui n'est pas durable : leurs valeurs utiles sont
reprises ici.

| Mesure | Graine 1 | Graine 2 |
|---|---|---|
| Durée du run / pic RSS | 3 612 s / 429 Mo | 3 484 s / 424 Mo |
| Créés / livrés (rapport = suivis) | 1 918 / 1 911 | 1 789 / 1 779 |
| `delivery_ratio` | 0,99635 | 0,99441 |
| ≤ 120 s / ≤ 600 s (sur les créés) | 0,506 / 0,994 | 0,491 / 0,993 |
| Parts des livrés en ≤ 120 / 300 / 600 s | 0,508 / 0,930 / 0,998 | 0,494 / 0,911 / 0,998 |
| Latence p50 / moy. / p90 / p95 (s) | 118 / 140 / 271 / 334 | 121 / 146 / 287 / 358 |
| Premier saut p50 / moy. / p95 (s) | 0,55 / 2,30 / 2,72 | 0,52 / 1,03 / 2,09 |
| Destination à portée → livraison p50 / moy. / p90 / p95 (s) | 49 / 68 / 148 / 190 | 49 / 72 / 162 / 216 |
| Sauts / overhead | 3,35 / 474,3 | 3,41 / 472,6 |
| Énergie algo / dont connexions (mAh/tél.) | 39,48 / 37,36 | 38,95 / 36,90 |
| Octets retransmis | 1,10 Go | 1,03 Go |
| Non livrés : `dst_left_site`, testée en premier (autres catégories : 0) | 7 (0,365 pt) | 10 (0,559 pt) |
| Copies au plus fort d'un message non livré, p50 / moy. / max. | 604 / 645 / 860 | 722 / 727 / 862 |
| Ouvertures de lien / par tél. et par min | 265 978 / 3,96 | 262 128 / 3,92 |
| Part vers un ami / rappel < 300 s / sans copie | 5,1 % / 22,7 % / 27,8 % | 5,1 % / 23,8 % / 27,0 % |
| `select_links` sans rien à propager (avec destination à portée) | 1,78 % (0,008 %) | 2,05 % (0,013 %) |
| Évictions : total / par `choose_eviction` / messages propres | 551 129 / 550 130 / 1 278 | 508 616 / 507 749 / 1 230 |
| Tampons : remplissage moyen / part des relevés pleins | 82,3 % / 22,8 % | 81,0 % / 21,3 % |
| Densité moyenne au-delà de `K_FLOOD` | 93,1 | 92,1 |
| Tirages de `p` : 0 / ]0 ; 0,1[ / [0,1 ; 1[ / 1 | 8,40 M / 14,76 M / 2,32 M / 0,57 M | 8,32 M / 13,50 M / 2,21 M / 0,53 M |
| Morts de batterie / pertes de paquets | 0 / 0 | 0 / 0 |
