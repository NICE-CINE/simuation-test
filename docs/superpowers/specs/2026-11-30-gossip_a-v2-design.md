# GOSSIP-A v2 (`gossip_a_v2`) — design

> **Statut** : design écrit le 30 nov. 2026 sur `feat/algos-v2` (commit
> `f3dafcc`), chiffré le même jour avec la baseline v1 de réglage
> (`archives/2026-11-30_12-08-26_comparaison_small.csv`, analysée dans
> `docs/resultats/2026-11-30-baseline-v1.md`) et le run de diagnostic des
> graines 1 et 2 (annexe). **Résultat : négatif, arrêt avant le code** (§7).
> Le critère de +1 point est hors d'atteinte : le plafond du gain est de
> 0,42 point. Tous les messages perdus ont une destination partie avant
> l'expiration. Le diagnostic ne dit pas si elle était joignable avant son
> départ. Aucune ligne de code n'a été écrite. Plan : `docs/superpowers/plans/2026-11-30-gossip_a-v2.md`
> (arrêté à sa Task 0).

## Objectif

Une v2 de `gossip_a` qui livre plus, sans toucher à `GossipARouting`. La v2
aurait été une sous-classe `GossipAV2Routing` enregistrée sous le nom
`gossip_a_v2`, dont le constructeur porte les défauts v2. Chaque idée y
serait un paramètre de constructeur ; désactivées toutes, la v2 aurait
rendu exactement le rapport de la v1.

**Résultat annoncé dans la première version de ce document et confirmé :
aucune idée ne peut être retenue.** Le gain moyen d'une règle est borné par
`100 − livraison moyenne v1`, soit 0,42 point ici (0,29 à 0,56 selon la
graine). Le critère (+1 point en moyenne et positif sur chaque graine) est
donc hors d'atteinte par construction. Le diagnostic va dans le même sens
sans le démontrer (§3.3). Tous les messages perdus ont une destination
partie avant l'expiration, mais rien ne dit qu'elle était injoignable avant
son départ. La part rattrapable par le routage est bornée par le plafond de
0,42 point. Elle est probablement proche de 0 : la moitié au moins des
messages perdus avaient plus de 600 copies. Les critères
restent ceux de l'utilisateur (§1) : il a été informé et peut en changer.
Les hypothèses du §5 sont gardées pour référence, avec ce qu'elles
pourraient gagner sur d'autres métriques.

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
  `body_loss_db=0.8`, fading à mémoire de 20 s). Durée d'un run v1 : environ
  1 h. Elle est de 59 min avec ~10 processus en parallèle, et de 58 et
  60 min pour les deux runs du diagnostic, lancés à deux. Pic RSS mesuré par
  le diagnostic : 0,43 Go.
- **Validation** (graines 42 1 2 3) : le même avec `--adoption 0.5`
  (2 000 téléphones). Coût CPU : voir §3.5.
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

**Plafond.** Gain moyen possible : `100 − 99,58 = 0,42` point ; par
graine, 0,36 / 0,56 / 0,46 / 0,29 (`docs/resultats/2026-11-30-baseline-v1.md`
§3). Le critère de +1 point est impossible.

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
(§6).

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

## 5. Hypothèses (gardées pour référence, aucune implémentée)

Elles étaient prévues comme paramètres de constructeur de
`GossipAV2Routing`, désactivées = code de la v1, et aucune ne touchait
`decide`. Aucune ne peut gagner plus de 0,42 point de livraison sur ce
scénario (plafond, §3.1). Le
« potentiel » de chacune porte sur les autres métriques et servira si
l'utilisateur fixe un autre critère : part ≤ 2 min, overhead, énergie
algo, temps de calcul.

### A — Réglage de `C`, `K_FLOOD`, `K_SUP` (paramètres existants)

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

### B1 — Choix des liens par ancienneté du dernier échange

- **Mécanisme** : `select_links` garde les destinations en tête, puis range
  les autres voisins du jamais relié (ou relié il y a plus de
  `link_memory_s`) au plus récemment relié, la distance départageant les
  ex aequo. C'est le terme « nouveauté » du §6.1 de la spec d'origine.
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

- **Mécanisme** : `select_links` n'ouvre de liens vers des non-destinations
  que dans `max_links − reserved_dst_slots` places ; les destinations
  passent toujours.
- **Après diagnostic** : sa catégorie de pertes est vide, mais elle n'est
  testée qu'après `dst_left_site` (§3.3). En revanche, le
  dernier saut (de « destination à portée » à la livraison) prend 49 s en
  médiane et ~150 s au 90ᵉ centile, alors que le premier prend 0,5 s. C'est
  ce délai qui plafonne la part ≤ 2 min à 49 %.
- **Potentiel** : **la meilleure piste pour l'objectif NICE ≤ 2 min**, et
  une petite baisse de l'énergie de connexion (moins de liens). Risque :
  propagation plus lente entre groupes. À vérifier d'abord : la part des
  attentes du dernier saut due à des places de lien pleines chez la
  destination, que le diagnostic n'a pas mesurée.
- **Coût** : aucun octet. **RAM, oracle** : aucun (mêmes lectures que la
  base).
- **Références** : propre au projet (`BleConfig.max_concurrent_links`).
- **Paramètre** : `reserved_dst_slots` (v1 `0`, candidat `1`).

### C — Jetons de purge bornés par le TTL (CPU, ajoutée après le diagnostic)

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

1. **Autre critère pour `gossip_a`** : la livraison est saturée. Un critère
   ≤ 2 min (49 %) ou énergie algo / overhead à livraison égale rendrait B4,
   B1 et A-inversée (baisser `c`, `k_flood` ou `k_sup`) testables.
2. **Coût CPU de la validation** : confirmer la cause (§3.5) par un profil
   `py-spy`. Décider ensuite entre une accélération à résultats identiques
   dans la v1, avec un test doré comme pour le cache de `decide`, et
   l'idée C.

## 7. Résultat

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
