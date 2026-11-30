# GOSSIP-A v2 (`gossip_a_v2`) — design

> **Statut** : design écrit le 30 nov. 2026 sur `feat/algos-v2` (commit
> `f3dafcc`), sans lancer de simulation. Les chiffres du nouveau simulateur
> (PR #51 radio, PR #52 perte de port) manquent encore : ils sont marqués
> `[À CHIFFRER : baseline]` (baseline v1 en cours sur la VM) ou
> `[À CHIFFRER : diag]` (run de diagnostic demandé, §4). Plan :
> `docs/superpowers/plans/2026-11-30-gossip_a-v2.md`.

## Objectif

Une v2 de `gossip_a` qui livre plus, sans toucher à `GossipARouting`. La v2
est une sous-classe `GossipAV2Routing` enregistrée sous le nom
`gossip_a_v2`, dont le constructeur porte les défauts v2. Chaque idée est un
paramètre de constructeur ; désactivées toutes, la v2 rend exactement le
rapport de la v1.

**Résultat probable, annoncé d'avance : aucune idée ne sera retenue.**
`gossip_a` livre déjà 99,6 % sur la graine 1 du réglage. Le gain moyen d'une
règle est borné par `100 − livraison moyenne v1` : si la baseline confirme
une moyenne au-dessus de 99 % sur les graines 1 à 4, le critère (+1 point
en moyenne et positif sur chaque graine) est **hors d'atteinte par
construction**, quelle que soit l'idée. Les critères ne changent pas pour
autant (§1) ; le plan commence donc par une porte (Task 0) qui arrête le
travail si la baseline le confirme, sauf décision contraire de
l'utilisateur, seul à pouvoir changer les critères.

## 1. Critères (communs aux 5 algos de la mission, inchangés)

- Métrique principale : `delivery_ratio`. Garde-fous : `overhead` et
  `avg_algo_energy_consumed_mah` au plus +20 % par rapport à la v1 sur le
  même scénario.
- Une règle est retenue si le gain moyen dépasse **1 point** de livraison
  **et** que le gain est positif sur **chaque** graine de réglage (1 à 4).
- La graine 42 ne sert jamais au réglage, seulement à la validation.
- On rapporte aussi les objectifs NICE de latence :
  `delivered_within_120s_ratio` (≤ 2 min, parfait) et
  `delivered_within_600s_ratio` (≤ 10 min, acceptable).

## 2. Scénarios

- **Réglage** (graines 1 2 3 4) : `--size small --duration 3600
  --adoption 0.25 --reply-probability 0.5 --followup-probability 0.3
  --gps-fix-failure 0.1 --random-charge --schedule --churn --set
  'ble.carry_loss_bins=((0.5,0.0),(0.35,5.0),(0.15,10.0))'`. 4 000
  festivaliers dont 1 000 avec l'appli, mobilité `group`, warm-up 2 700 s,
  cooldown 1 800 s (= TTL), radio de foule du CLI (50 m en plein air,
  `body_loss_db=0.8`, fading à mémoire de 20 s). Un run v1 : 59 min avec
  ~10 processus en parallèle sur la VM, pic RSS ≤ 0,6 Go.
- **Validation** (graines 42 1 2 3) : le même avec `--adoption 0.5`
  (2 000 téléphones), 1,5 à 4,5 h par run.
- La **perte de port** (`ble.carry_loss_bins` : 50 % en main à 0 dB, 35 %
  en poche à 5 dB, 15 % dans un sac à 10 dB) est activée par `--set` dans
  les deux scénarios, **sans changer les défauts du code** (le défaut reste
  un seul bac à 0 dB, perte de port désactivée). Un run sans ce `--set`
  n'est pas comparable.

## 3. Diagnostic

### 3.1 Chiffres connus

| Source | Livraison | Latence | Autres |
|---|---|---|---|
| Phase 1, ancienne radio (avant PR #51), 4 000 téléphones, 5 graines | 98,8 ± 0,1 % (98,6 à 98,9) | moy. 120 s, p95 295 s | overhead 440 ; 1 483 ko sur l'air par message livré ; énergie algo 55,6 mAh/tél. ; 2 412 ± 1 799 évictions |
| Nouveau simulateur, réglage, graine 1 (run de mesure, non archivé) | 99,6 % | `[À CHIFFRER : baseline]` | `[À CHIFFRER : baseline]` |
| Baseline v1, réglage, graines 1 à 4 | `[À CHIFFRER : baseline]` | `[À CHIFFRER : baseline]` (parts ≤ 2 min et ≤ 10 min) | overhead, énergie algo, évictions `[À CHIFFRER : baseline]` |

Les chiffres de phase 1 viennent de l'ancienne radio (portée fixe de 30 m,
aléa indépendant à chaque tick, rappel immédiat) et d'un autre scénario
(adoption complète, sans churn) : ils servent au diagnostic, jamais à la
comparaison. En phase 1, `gossip_a` était déjà premier sur 17, sur le front
de Pareto livraison / énergie algo, et le seul algorithme à bonne livraison
dont le p95 restait sous 10 min.

**Plafond.** Sur la graine 1, une règle peut gagner au plus 0,4 point. Pour
qu'un gain moyen de plus de 1 point soit seulement possible, il faut que la
livraison v1 moyenne des graines 1 à 4 soit sous 99 %, donc que les
graines 2 à 4 perdent ensemble plus de 3,6 points de plus que la graine 1.
Rien dans la phase 1 (écart de 0,3 point entre graines) ne le laisse
attendre. `[À CHIFFRER : baseline]` : livraison par graine et
`100 − moyenne`.

### 3.2 Ce que le nouveau simulateur change pour `gossip_a` (lecture du code)

1. **La densité ne mesure plus le nombre de pairs servis.**
   `p = clamp(C / densité, P_MIN, 1)` vient du broadcast (Haas et al.) : un
   envoi touche tous les voisins, d'où un `p` qui baisse avec leur nombre.
   Ici chaque copie passe par une connexion, au plus
   `BleConfig.max_concurrent_links = 6` à la fois, mais `on_tick` compte
   tous les voisins à portée. La radio de foule du CLI (PR #51) porte à
   50 m en plein air : (50 / 30)² ≈ 2,8 fois plus de voisins qu'à 30 m à
   densité égale, moins en foule (la portée baisse avec la densité). Au-delà
   de `K_FLOOD = 2` sauts, `p` tombe vers `P_MIN = 0,05` dès 80 voisins.
   `[À CHIFFRER : diag]` : densité moyenne et histogramme de `p`.
2. **Les liens vont aux plus proches, donc aux amis.** `gossip_a` garde le
   `select_links` de la base : destinations d'abord, puis les plus proches.
   En mobilité `group`, les plus proches sont les membres du groupe, qui ont
   déjà les mêmes copies (le résumé de 4 o par id le montre une fois le lien
   prêt). Un lien sans données se ferme après 30 s ; le rappel est bloqué
   300 s (`reconnect_backoff_s`) seulement si aucun des deux bouts n'a rien
   stocké depuis, ce qui arrive rarement chez un algorithme qui stocke sans
   cesse des copies. Chaque ouverture coûte 12 s d'annonce + scan aux deux
   bouts (`connection_setup_mah` = 0,048 mAh par bout), et les connexions
   font 85 à 99 % de l'énergie algo (`CLAUDE.md`, revue du 12 nov. §3.3).
   La spec d'origine prévoyait l'inverse : son choix des pairs favorise la
   **nouveauté** (« +3 · B jamais échangé dans cette époque »,
   `docs/algorithmes/specs/GOSSIP-A.md` §6.1), ce que la v1 n'implémente
   pas. `[À CHIFFRER : diag]` : part des ouvertures vers un ami, part des
   rappels d'un même pair en moins de 300 s, part des ouvertures sans
   aucune copie transmise.
3. **Un porteur garde son buffer jusqu'au TTL ou au jeton de purge**, donc
   continue d'ouvrir des liens alors que toutes ses copies sont supprimées
   (vues chez `K_SUP` porteurs) : le moteur ouvre des liens pour tout
   téléphone dont le buffer n'est pas vide. `[À CHIFFRER : diag]` : part des
   appels à `select_links` où le porteur n'a plus rien qu'il propagerait.
4. **`h_max = 15` est inerte** : `TrafficConfig.message_ttl_hops = 8` coupe
   le relais avant dans le moteur (`network._wanted`). Pas une cause de
   perte (3,25 sauts en moyenne en phase 1), mais un paramètre à ne pas
   régler.
5. **Évictions.** Buffer de 100, éviction « plus répliqué d'abord » ; le
   message propre d'une source peut partir s'il est le plus répliqué connu.
   Un message créé dans un buffer plein évince en FIFO (`traffic.py` appelle
   `store_message` sans `choose_eviction`) : hors périmètre (moteur).
   `[À CHIFFRER : diag]` : messages dont toutes les copies ont disparu avant
   l'expiration, et part due à `choose_eviction`.
6. **Pertes que le routage ne peut pas rattraper.** Avec `--churn`
   (arrivée uniforme sur 30 min, séjour uniforme de 30 min à 3 h), 30 % des
   téléphones partent avant la fin des 5 400 s mesurées + cooldown
   (`(3 600 − 900) / 9 000`) ; une destination partie avant la livraison
   est perdue. `--random-charge` met 8 % des téléphones entre 5 et 30 % de
   charge : quelques-uns meurent. `[À CHIFFRER : diag]` : points perdus par
   destination partie ou morte.
7. **Perte de port (PR #52)** : la moitié des téléphones perd 5 ou 10 dB,
   ce qui raccourcit la portée des paires concernées et augmente les
   renvois. Aucun levier propre à `gossip_a`, sauf le choix des liens
   (distance).
8. **Latence.** Chaque saut demande une connexion prête (12 s) ; la part
   livrée en ≤ 2 min est l'objectif NICE où `gossip_a` a le plus de marge.
   `[À CHIFFRER : baseline]` et `[À CHIFFRER : diag]` : délai du premier
   saut, délai entre « une copie est à portée de la destination » et la
   livraison.

### 3.3 Où se perdent les messages restants

Classement des messages spontanés mesurés non livrés, par le run de
diagnostic (§4), dans cet ordre :

| Catégorie | Signification | Rattrapable par le routage ? | Points perdus |
|---|---|---|---|
| `dst_left_site` | destination partie (churn) avant l'expiration | non | `[À CHIFFRER : diag]` |
| `dst_battery_dead` | destination morte (batterie) | non | `[À CHIFFRER : diag]` |
| `never_left_source_*` | aucune copie n'a quitté la source (source partie ou présente) | à peine (premier saut) | `[À CHIFFRER : diag]` |
| `copies_gone_evicted` / `_other` | toutes les copies ont disparu avant l'expiration (évictions) | oui : B2 | `[À CHIFFRER : diag]` |
| `dst_in_range_of_holder_not_delivered` | un porteur a eu la destination à portée, sans livraison (places de lien, renvois, coupures) | en partie : B4 | `[À CHIFFRER : diag]` |
| `dst_never_in_range_of_holder` | copies vivantes, destination présente, jamais à portée d'un porteur | en partie : A, B1 | `[À CHIFFRER : diag]` |

Lecture attendue : l'essentiel du reliquat est dans les deux premières
lignes, que rien ne rattrape. Si les lignes rattrapables pèsent moins de
1 point au total, c'est une seconde preuve que le critère est hors
d'atteinte.

## 4. Run de diagnostic demandé

Script hors dépôt :
`/private/tmp/claude-501/-Users-nils-Desktop-IMT-simu/d688bae3-7d71-4a8b-8460-ef8911afc765/scratchpad/diag_gossip_a.py`.
Il lance `gossip_a` v1 sur le scénario de réglage (config par
`compare_algorithms.build_config` + `run_config_kwargs`, mobilité par
`presets.mobility_factory`, donc ni le piège des défauts CLI ni celui de la
mobilité), à travers une sous-classe d'observation qui ne tire aucun nombre
aléatoire et ne modifie aucun état lu par la v1 : le run est celui de
`gossip_a` à la même graine (le JSON contient un contrôle : messages créés
et livrés du rapport = ceux suivis par le script). Il imprime un JSON :
classement du §3.3, latences (parts ≤ 120 / 300 / 600 s, délai du premier
saut, délai « destination à portée d'un porteur → livraison »), liens
(ouvertures par téléphone et par minute, part vers un ami, part de rappels
en moins de 300 s, part sans aucune copie transmise), part des
`select_links` sans rien à propager, évictions (dont messages propres),
remplissage des buffers, histogramme de `p`, densité moyenne au-delà de
`K_FLOOD`, pic RSS.

## 5. Hypothèses

Toutes sont des paramètres de constructeur de `GossipAV2Routing` ;
désactivées, elles redonnent le code de la v1 (même branche, même appel au
parent). B2 à B4 ne sont implémentées que si le diagnostic montre que leur
cible pèse (seuils au plan, Task 0) ; aucune ne touche à `decide`.

### A — Réglage de `C`, `K_FLOOD`, `K_SUP` (paramètres existants)

- **Mécanisme** : relever `p` au-delà de `K_FLOOD` pour compenser la
  densité gonflée par la portée de 50 m (§3.2, point 1). Trois variantes
  un-facteur-à-la-fois sur la v1, sans code : `c=12.0` (4 × 2,8, le `p` de
  la radio à 30 m), `k_flood=3`, `k_sup=6`.
- **Effet attendu** : copies plus nombreuses et plus tôt ; latence en
  baisse ; livraison +0 à +0,3 point (plafond).
- **Coût** : plus de transmissions (overhead, tx/rx, facturés par le moteur
  comme toute copie), buffers plus pleins donc plus d'évictions ; c'est le
  garde-fou +20 % qui tranchera.
- **RAM** : buffers bornés à 100 ; plus d'entrées dans `_seen_holders` :
  < +0,1 Go attendu, à remesurer avant le sweep d'ablation.
- **Oracle** : aucun, mêmes lectures que la v1.
- **Références** : Haas, Halpern, Li, *Gossip-Based Ad Hoc Routing*,
  INFOCOM 2002 (seuils de `p` et `k` de GOSSIP1(p,k)) ; Ni et al.,
  *The Broadcast Storm Problem*, MobiCom 1999 (seuil du compteur).
- **Paramètres** : `c` (v1 4.0), `k_flood` (v1 2), `k_sup` (v1 3). Seules
  les valeurs qui passent le critère deviennent des défauts de la v2.

### B1 — Choix des liens par ancienneté du dernier échange

- **Mécanisme** : `select_links` garde les destinations en tête, puis range
  les autres voisins du jamais relié (ou relié il y a plus de
  `link_memory_s`) au plus récemment relié, la distance départageant les
  ex aequo. Chaque téléphone retient, pour ses propres liens, l'heure de la
  dernière ouverture (des deux côtés : un lien est bidirectionnel). C'est le
  terme « nouveauté » du §6.1 de la spec d'origine, et le choix de
  partenaire de l'anti-entropie classique, aléatoire plutôt que local.
- **Effet attendu** : moins de liens vers les membres du groupe qui ont déjà
  tout, plus de passages d'un groupe à l'autre ; latence et part ≤ 2 min en
  hausse, livraison stable ou en légère hausse sur la catégorie
  `dst_never_in_range_of_holder`.
- **Coût** : aucun octet nouveau. Des liens plus longs en moyenne, donc plus
  de renvois (terme de signal faible, facturé par le moteur en temps
  d'antenne et en énergie) ; plus de copies utiles par lien, moins de liens
  ouverts pour rien (énergie de connexion à la baisse ou stable).
- **RAM** : `_linked[node][peer] = t`, purgé toutes les `link_memory_s` :
  au plus les pairs reliés en 10 min, ~60 par téléphone à 6 ouvertures par
  minute, soit ~6 Mo à 1 000 téléphones, ~25 Mo à 2 000.
- **Oracle** : aucun. Le téléphone connaît ses propres connexions ; les
  identifiants des voisins viennent de leurs annonces, comme dans la base ;
  la distance est la même approximation RSSI que le `select_links` de la
  base (position vraie, inchangé).
- **Références** : spec GOSSIP-A §6.1 ; A. Demers et al., *Epidemic
  Algorithms for Replicated Database Maintenance*, PODC 1987 ;
  R. Karp, C. Schindelhauer, S. Shenker, B. Vöcking, *Randomized Rumor
  Spreading*, FOCS 2000.
- **Paramètres** : `link_choice` (v1 `"nearest"`, v2 candidat
  `"least_recent"`), `link_memory_s` (600.0, sans effet en `"nearest"`).

### B2 — Garde du message propre par la source

- **Mécanisme** : dans `choose_eviction`, le rang devient (purgé, expiré,
  **copie relayée plutôt que message propre**, réplication, sauts) : une
  source n'évince ses propres messages qu'en dernier, tant qu'ils ne sont ni
  purgés ni expirés.
- **Effet attendu** : supprime les pertes `copies_gone_evicted` où la
  dernière copie était celle de la source. Seulement si le diagnostic en
  trouve (seuil au plan).
- **Coût** : aucun octet, aucune énergie.
- **RAM** : aucune.
- **Oracle** : aucun, `message.src_id == node.id` est connu du téléphone.
- **Références** : K. Fall, *A Delay-Tolerant Network Architecture for
  Challenged Internets*, SIGCOMM 2003 (garde par la source, *custody*) ;
  A. Lindgren, K. S. Phanse, *Evaluation of Queueing Policies and Forwarding
  Strategies for Routing in Intermittently Connected Networks*, COMSWARE
  2006 (politiques d'éviction, dont « le plus transmis d'abord »).
- **Paramètre** : `source_custody` (v1 `False`).

### B3 — Porteur silencieux (coût)

- **Mécanisme** : si le porteur n'a plus aucun message qu'il propagerait
  (`hops < K_FLOOD`, ou suppression désactivée, ou moins de `K_SUP`
  porteurs vus dans la fenêtre ; hors expirés et hors limite de sauts),
  `select_links` ne propose que les destinations à portée. Il reste
  joignable : les autres ouvrent toujours des liens vers lui.
- **Effet attendu** : moins d'ouvertures inutiles, donc énergie algo et
  connexions en baisse. Effet sur la livraison : nul à légèrement positif
  (places de lien libérées chez les destinations), ou négatif si un porteur
  silencieux était le seul pont. **Cette idée vise le coût : elle ne peut
  pas passer le critère actuel, sauf gain de livraison > 1 point.** Elle est
  mesurée pour chiffrer le compromis, puis retirée si elle échoue.
- **Coût** : aucun octet ; CPU : un parcours du buffer par appel à
  `select_links`, arrêté au premier message propageable.
- **RAM** : aucune.
- **Oracle** : aucun. Le porteur lit son propre buffer et ses propres
  `_seen_holders` (bâtis sur les résumés facturés) ; les destinations à
  portée sont reconnues dans les annonces, comme dans la base.
- **Références** : P. Levis, N. Patel, D. Culler, S. Shenker, *Trickle: A
  Self-Regulating Algorithm for Code Propagation and Maintenance in Wireless
  Sensor Networks*, NSDI 2004 (se taire quand l'état entendu est cohérent).
- **Paramètre** : `quiet_links` (v1 `False`).

### B4 — Places de lien réservées aux destinations

- **Mécanisme** : `select_links` n'ouvre des liens vers des
  non-destinations que dans `max_links − reserved_dst_slots` places ; les
  destinations à portée passent toujours.
- **Effet attendu** : un téléphone garde une place libre pour la destination
  d'un de ses messages, et reste plus souvent joignable par un porteur qui
  lui apporte le sien. Cible `dst_in_range_of_holder_not_delivered`.
- **Coût** : moins de liens ouverts (énergie de connexion en baisse), moins
  de copies d'un groupe à l'autre (latence possiblement en hausse).
- **RAM** : aucune.
- **Oracle** : aucun, mêmes lectures que la base.
- **Références** : propre au projet (limite de connexions GATT simultanées
  du moteur, `BleConfig.max_concurrent_links`).
- **Paramètre** : `reserved_dst_slots` (v1 `0`, v2 candidat `1`).

## 6. Plan d'expérience (détail au plan)

1. Porte : baseline v1 et diagnostic (Task 0).
2. Phase A : sweep de `gossip_a` v1 (3 variantes × 4 graines, sans code).
3. Phase B : sous-classe, idées implémentées seulement si leur cible pèse,
   test d'équivalence v1.
4. Sweep d'ablation de `gossip_a_v2` : tout activé, tout désactivé (= v1),
   chaque idée seule, chaque idée retirée.
5. Décision : une idée est retenue si, seule, elle passe le critère du §1
   contre la v1, et si la retirer du « tout activé » ne fait pas mieux.
   Les idées rejetées sont retirées du code.
6. Validation (graines 42 1 2 3, adoption 0,5) si au moins une idée est
   retenue.
7. Si aucune idée n'est retenue : `gossip_a_v2` est retirée du registre et
   du code, seuls les archives et un §7 « Résultat » ajouté à ce document
   sont commités.

## Hors périmètre

`network.py`, `SimulationConfig` et ses défauts (la perte de port reste
activée par `--set`), `traffic.py` (éviction FIFO à la création), les autres
algorithmes, et les défauts de `GossipARouting` (la v1 reste intacte).
