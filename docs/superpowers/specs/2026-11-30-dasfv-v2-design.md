# DASF-V v2 (`dasfv_v2`) — design

## Objectif

Relever le taux de livraison de `dasfv` dans le simulateur actuel (nouvelle
radio de la PR #51, perte de port de la PR #52) sans dépasser les garde-fous
d'overhead et d'énergie. La v2 est une sous-classe, `DasfVV2Routing`,
enregistrée sous le nom `dasfv_v2` ; `DasfVRouting` (`dasfv`) ne change pas,
ni ses défauts.

Attention au nom : la spec d'origine `docs/algorithmes/specs/DASF-V.md`
s'intitule déjà « DASF-V v2 » (version 2 du protocole NICE). `dasfv_v2`
désigne ici la deuxième version *de l'implémentation du simulateur* ; sa spec
sera `docs/algorithmes/specs/DASF-V-V2.md`, qui le dira dans son bandeau.

## Critères de décision (identiques pour les 5 algos de la mission)

- Métrique principale : `delivery_ratio`. Garde-fous : `overhead` et énergie
  algo (`avg_algo_energy_consumed_mah`) ≤ +20 % par rapport à la v1 sur le
  même scénario.
- Une règle est retenue si le gain moyen dépasse **1 point** de livraison
  **et** que le gain est positif sur **chaque** graine de réglage.
- Graines de réglage 1 à 4. **La graine 42 n'est jamais utilisée pour
  régler**, seulement pour la validation finale.
- On rapporte aussi la latence par rapport aux objectifs NICE :
  `delivered_within_120s_ratio` (≤ 2 min, parfait) et
  `delivered_within_600s_ratio` (≤ 10 min, acceptable).

## Scénarios

- **Réglage** (graines 1 2 3 4) : `--size small --duration 3600 --adoption
  0.25 --reply-probability 0.5 --followup-probability 0.3 --gps-fix-failure
  0.1 --random-charge --schedule --churn --set
  'ble.carry_loss_bins=((0.5,0.0),(0.35,5.0),(0.15,10.0))'`. 4 000
  festivaliers dont 1 000 avec l'appli, mobilité `group`, warm-up 2 700 s,
  cooldown 1 800 s, radio de foule du CLI (`body_loss_db` 0,8, cohérence
  20 s). Un run v1 de `dasfv` : 30 min (≈ 10 processus en parallèle sur la
  VM), pic RSS ≤ 0,6 Go.
- **Validation** (graines 42 1 2 3) : le même avec `--adoption 0.5`
  (2 000 téléphones), 1,5 à 4,5 h par run selon l'algo.
- **Perte de port activée** par `--set ble.carry_loss_bins=...` dans les deux
  scénarios, **sans changer les défauts du code** (`BleConfig` garde un seul
  compartiment à 0 dB) : la moitié des téléphones perdent 5 ou 10 dB, leur
  portée et celle de leurs liens baissent d'autant (`network._pair_reach`).

## Diagnostic

### Ce que fait la v1, lu dans le code

`src/festival_ble_sim/routing/dasfv.py`, `network._wanted`,
`network._update_connections`.

1. **Dans la foule, le budget tombe à 2 à 4 copies.** Le budget initial est
   `clamp(round(8 · sqrt(20 / densité)), k_min, l_max)`, la densité étant le
   nombre de téléphones à portée vus sur 10 s. En zone dense (70 % des
   gens sur 15 % du site, 1 000 téléphones avec l'appli), un téléphone en
   entend de l'ordre de la centaine : `8 · sqrt(20 / 100)` = 3,6, soit 4
   copies, et au-delà de ~205 voisins le calcul donne 2 (`k_min`). Un ou deux
   sprays, puis chaque copie est en phase focus. `spray_wait` (8 copies fixes)
   livre autant que `dasfv` sur la graine 1 (91,7 % contre 91,4 %), et le
   faisait mieux avec l'ancienne radio (92,7 % contre 88,6 %, 5 graines).
   Distribution réelle des budgets : `[À CHIFFRER : diagnostic]`.

2. **Les copies errent autour de la destination jusqu'à la limite de sauts.**
   Vérifié dans le code :
   - `network._wanted` traite la livraison (`contact.id == dst_id`) *avant*
     `hop_limit_reached()` : avec `message_ttl_hops` = 8, une copie peut faire
     8 relais puis la livraison, soit 9 sauts au plus. Les 8,65 sauts moyens
     du rapport de phase 1 (ancienne radio) impliquent qu'au moins 65 % des
     livraisons font 9 sauts : les copies utilisent tous leurs relais.
   - La branche « relais à 2 sauts » de `decide` donne la copie à tout
     contact qui a vu la destination dans les 5 dernières secondes, **sans
     regarder si le porteur la voit lui-même**. Avec 1 jeton, la copie est
     *déplacée* (`on_forward` vide le tampon du porteur). Le nouveau porteur
     voit lui aussi la destination, et ses autres contacts aussi : la copie
     repart au tick suivant (1 s), sur une connexion déjà prête.
   - Livrer, en revanche, demande une connexion avec la destination :
     12 s d'établissement (`connection_setup_s`), un lien libre parmi les 6
     de chaque côté. Le porteur qui vient de recevoir la copie ouvre cette
     connexion (`select_links` par défaut : destinations d'abord), mais la
     copie part avant qu'elle soit prête. La copie fait donc ses 8 relais en
     ~8 s autour de la destination, puis attend, bloquée, chez le dernier
     porteur. Si ce dernier s'éloigne (mobilité de groupe), elle n'est plus
     livrée que par un contact direct.
   - Même chose en phase spray (jetons > 1) : chaque contact qui a vu la
     destination reçoit une copie à 1 jeton. Plusieurs copies se pressent
     autour de la destination et réclament ses 6 liens.
   - La branche focus a le même défaut près de la destination (`u_contact >
     u_holder + delta` sans condition sur ce que voit le porteur), mais elle
     est bornée par le gradient (+0,1 par saut) ; le relais à 2 sauts ne
     l'est pas.

   Coût : chaque changement de porteur abandonne une connexion ouverte vers
   la destination (12 s d'établissement facturées aux deux bouts, puis
   30 s d'inactivité) ; les connexions font 85 à 99 % de l'énergie algo
   (`CLAUDE.md`). Part des relais faits alors que le porteur voyait déjà la
   destination, et sauts des livraisons dans le nouveau simulateur :
   `[À CHIFFRER : diagnostic]`. Seul indice pour l'instant, sur le run
   jouet du test d'équivalence (60 personnes, 600 s, config neutre,
   `random_waypoint` : rien de représentatif) : la v2 provisoire
   (H1 + H2 + H3) y fait 3,7 sauts par livraison contre 5,6 pour la v1,
   avec un overhead de 25,9 contre 36,0.

3. **Rien ne reprend un message dont les copies se sont perdues.** Une fois
   les jetons distribués, la source ne fait plus rien, même sans accusé de
   livraison après 10 ou 20 min. `tide`, qui réinjecte des jetons à la
   source tant que l'ack n'est pas revenu (et donne une copie à chaque
   voisin qui voit la destination, sans la laisser repartir), livre 99,3 %
   sur la graine 1, contre 91,4 % pour `dasfv`. Répartition des pertes
   (destination partie, copies bloquées par la limite de sauts, copies
   vivantes jamais à portée de la destination) : `[À CHIFFRER :
   diagnostic]`.

### Ce que changent la nouvelle radio et la perte de port

- **PR #51.** La portée dépend de la foule (50 m en plein air, ~30 m à
  3 m²/personne, ~15 m en zone dense) : la densité vue par `dasfv` et la
  fenêtre « a vu la destination » couvrent moins de monde au centre de la
  foule. L'aléa est corrélé sur 20 s : un lien en panne le reste plusieurs
  ticks, une connexion n'est pas fermée par une panne. Les acks sont
  facturés (210 o, temps d'antenne des deux radios). Un voisin fermé pour
  inactivité n'est rappelé qu'après 5 min s'il n'y a rien de nouveau
  (`reconnect_backoff_s`) : un porteur en phase focus rencontre moins de
  nouveaux pairs utiles.
- **Adoption 0,25.** Un quart des gens portent l'appli : moins de voisins,
  donc des budgets un peu plus grands, mais aussi moins de relais.
- **PR #52.** La moitié des téléphones perdent 5 ou 10 dB : leurs liens sont
  plus courts, la portée d'une paire dépend des deux bouts. Une copie
  déplacée vers un téléphone dans un sac atteint moins bien la destination ;
  la v1 ne le sait pas (elle ne lit ni RSSI ni perte de port), la v2 non
  plus.

### Chiffres de la baseline v1 (scénario de réglage)

`[À CHIFFRER : baseline]` — graines 1 à 4 : `delivery_ratio`,
`delivered_within_120s_ratio`, `delivered_within_600s_ratio`,
`avg_latency_s`, `p95_latency_s`, `avg_hops`, `overhead`,
`avg_algo_energy_consumed_mah`, `total_connection_energy_consumed_mah`,
`wall_s`. Seul chiffre connu : graine 1, livraison 91,4 % (run de mesure, non
archivé).

### Run de diagnostic demandé

Script hors dépôt `diag_dasfv.py` (scratchpad de la session) : un run `dasfv`
v1 instrumenté, graine 1, scénario de réglage. Il mesure les budgets
initiaux, les relais par raison (spray, spray_mule, two_hop, focus,
mule_replicate) selon que le porteur voyait ou non la destination, les sauts
des livraisons (part à 9 sauts), l'attente entre la première fois qu'un
porteur a la destination à portée et la livraison, et classe chaque message
perdu (destination jamais active, message jamais sorti de la source, un
porteur a eu la destination à portée, jamais à portée) avec l'état de ses
copies au dernier relevé (aucune, toutes bloquées par la limite de sauts,
vivantes). Les hypothèses ci-dessous ne dépendent pas de ce run pour être
testées ; il sert à vérifier le mécanisme de H1 et à chiffrer ce document.

### Limites de réalisme héritées de la v1 (non corrigées)

La v1 doit rester identique, et la v2 en hérite telles quelles : vitesse des
mules calculée sur `node.position` (position exacte, `_observe_motion`),
batterie et statut de mule du contact lus sans coût, vue « a vu la
destination » tirée de la portée déterministe (pas de perte d'annonce). Le
reste de ce que `decide` lit d'un contact est facturé par
`connection_table_bytes` (12 o par destination portée par le pair). La v2
n'ajoute aucune lecture de ce genre.

## Hypothèses

Chaque idée est un paramètre du constructeur de `DasfVV2Routing`. Sa valeur
« v1 » redonne exactement le comportement de `dasfv` (test d'équivalence sur
un run complet). Les défauts de `DasfVV2Routing` sont les valeurs v2
(provisoirement : toutes les idées activées, H4 exclue), pour que
`scripts/sweep_routing.py` puisse les couper une à une.

### H1 — Garder la copie quand on entend soi-même la destination

- **Paramètre :** `hold_when_destination_seen: bool` ; v1 `False`, v2
  provisoire `True`.
- **Mécanisme :** si le porteur a lui-même vu la destination dans les
  `two_hop_freshness_s` (5 s) dernières secondes (`_recently_seen(holder,
  dst)`), `decide` renvoie `IGNORE` pour toutes les branches (spray, relais à
  2 sauts, focus, mule). La copie reste chez lui ; le moteur lui donne déjà
  un lien vers la destination en priorité (`select_links`). Dès que la
  destination n'est plus entendue depuis 5 s, les règles de la v1
  reprennent. Une copie reçue par relais à 2 sauts s'arrête donc chez le
  premier porteur qui entend la destination : c'est le gradient « âge de la
  dernière rencontre » de FRESH appliqué au dernier saut.
- **Effet attendu :** sauts moyens nettement plus bas (vers 2 à 4 au lieu de
  ~8,6), moins de connexions ouvertes pour rien, donc énergie algo en baisse ;
  livraison en hausse si une part des pertes vient de copies bloquées à la
  limite de sauts loin de la destination. `[À CHIFFRER : diagnostic]`.
- **Risque :** la destination est entendue mais n'a pas de lien libre (ses
  6 liens sont pris) ou le lien est en panne prolongée (aléa corrélé 20 s) ;
  la v1 aurait passé la copie à un voisin peut-être déjà connecté à la
  destination. L'ablation tranche ; une durée maximale de rétention n'est
  ajoutée que si elle échoue pour cette raison (diagnostic à l'appui).
- **Coût radio/énergie :** aucun octet en plus : le porteur se sert de sa
  propre écoute des annonces, déjà enregistrée par `on_tick`. Moins de
  transferts et d'établissements de connexion.
- **RAM :** aucune (lecture de `_last_seen`, déjà tenu).
- **Oracle :** non. L'information est la propre écoute du porteur ; le
  moteur suppose déjà qu'un téléphone reconnaît ses destinations dans les
  annonces (`RoutingAlgorithm.select_links`). Rien n'est lu du contact.
- **Références :** H. Dubois-Ferrière, M. Grossglauser, M. Vetterli, *Age
  Matters: Efficient Route Discovery in Mobile Ad Hoc Networks Using
  Encounter Ages*, ACM MobiHoc, 2003 (FRESH : ne passer la main qu'à un nœud
  qui a vu la destination plus récemment que soi). La spec DASF-V §5.2
  (« un détour, jamais une perte ») supposait une livraison immédiate par
  scan ciblé, que le simulateur (12 s de connexion) ne donne pas.

### H2 — Plancher de budget plus haut dans la foule

- **Paramètre :** `k_min: int` (existe déjà dans la v1) ; v1 `2`, v2
  provisoire `4`, variante `8`. Repris du sweep interrompu du 22 nov.
  (`archives/2026-11-22_14-23-59_sweep_dasfv.json` : `k_min=4`, `k_min=8`).
- **Mécanisme :** dans une foule, le budget vaut 2 à 4 (diagnostic 1).
  Avec `k_min=4`, plus aucun budget sous 4 copies ; avec `k_min=8`, plus
  aucun sous 8, comme `spray_wait`. Sous 20 voisins, le budget dépasse
  déjà 8 et rien ne change.
- **Effet attendu :** plus de copies indépendantes, donc plus de chances
  qu'une croise la destination ; `spray_wait` à 8 copies fait au moins
  aussi bien que `dasfv` dans les deux simulateurs.
- **Coût radio/énergie :** chaque spray en plus est un transfert de données,
  et le plus souvent une connexion de plus (12 s d'établissement aux deux
  bouts, puis maintien), facturés par le moteur, plus la table
  (`connection_table_bytes`) et les résumés. Garde-fou +20 % : à surveiller
  surtout pour `k_min=8`.
- **RAM :** 2 à 4 fois plus de copies en tampon, soit quelques milliers
  d'objets `Message` de plus : négligeable devant 0,6 Go.
- **Oracle :** non (aucune lecture nouvelle).
- **Références :** T. Spyropoulos, K. Psounis, C. S. Raghavendra,
  *Efficient Routing in Intermittently Connected Mobile Networks: The
  Multiple-Copy Case*, IEEE/ACM ToN 16(1), 2008 (le nombre de copies règle
  le compromis délai/coût).

### H3 — Réinjection de jetons par la source sans ack

- **Paramètre :** `reinjection_schedule_s: Optional[Tuple[float, ...]]` ; v1
  `None`, v2 provisoire `(180.0, 600.0)`.
- **Mécanisme :** la source garde une copie vide (0 jeton) quand sa
  dernière copie part par focus ou relais à 2 sauts, au lieu de la
  supprimer ; une copie à 0 jeton ne fait que la livraison directe (le
  moteur livre avant `decide`). À chaque échéance de l'âge du message,
  tant que la source n'a pas appris l'ack (`learn_ack` supprime sa copie, et
  la réinjection avec), elle ajoute à ses jetons un budget neuf calculé sur
  sa densité du moment (au moins `k_min`), borné par `l_max`.
- **Effet attendu :** rattrape les messages dont toutes les copies se sont
  perdues ou bloquées (diagnostic 3), surtout la queue de distribution
  (p95, part livrée en 10 min). La source garde aussi sa chance de livrer
  elle-même si elle recroise la destination.
- **Coût radio/énergie :** des sprays en plus, seulement pour les messages
  sans ack après 3 puis 10 min, facturés comme H2 ; la copie vide de la
  source figure dans ses résumés (4 o par id, facturés par le moteur).
- **RAM :** au plus une copie vide par message non acquitté chez sa source
  (quelques messages par téléphone, TTL 30 min) : négligeable ; le tampon
  (100 messages) n'est pas en jeu.
- **Oracle :** non. La source ne lit que son propre tampon ; elle sait si
  le message est livré uniquement par l'ack du moteur
  (`uses_delivery_acks`), jamais par un ensemble global.
- **Références :** propre au projet, reprise de la réinjection de `tide`
  (`TideRouting._maybe_reinject`, calendrier différent et budget recalculé
  sur la densité).

### H4 — Hystérésis du focus plus forte

- **Paramètre :** `delta: float` (existe déjà dans la v1) ; v1 `0.1`,
  variante `0.2`. Reprise du sweep du 22 nov. Pas activée dans les défauts
  provisoires : testée seule et ajoutée à toutes les autres.
- **Mécanisme :** une copie seule ne passe à un contact que si son utilité
  PRoPHET dépasse celle du porteur de 0,2 au lieu de 0,1.
- **Effet attendu :** moins de déplacements focus, donc moins de sauts et
  de connexions ; effet sur la livraison incertain (un focus moins réactif).
  Sert aussi de témoin « bon marché » pour H1 : si H4 seule rapporte autant
  que H1, la règle nouvelle n'est pas nécessaire.
- **Coût :** aucun en plus (moins de transferts). **RAM :** aucune.
  **Oracle :** non.
- **Références :** T. Spyropoulos, K. Psounis, C. S. Raghavendra, *Spray and
  Focus: Efficient Mobility-Assisted Routing for Heterogeneous and
  Correlated Mobility*, IEEE PerCom Workshops, 2007 (seuil d'utilité du
  focus).

### Pistes écartées

- **Transitivité PRoPHET** (`enable_transitivity=True`) : la v1 l'applique
  dans `on_tick` à toute paire à portée, même sans connexion, en lisant tout
  le vecteur du voisin ; un vrai téléphone devrait l'échanger et le payer.
  Oracle, et tables pleines (~1 000 × 1 000 entrées : RAM et CPU en hausse).
- **`select_links` guidé par ce que les voisins ont vu** (score « message
  pour un NID dans `B.nbr_bloom` » de la spec §6.1) : avant toute
  connexion, le porteur ne connaît pas les tables des voisins. Il faudrait
  les diffuser par `control_broadcasts` (Bloom dans les annonces) : un
  chantier à part, hors de cette v2.
- **Relever la limite de sauts** : c'est `TrafficConfig.message_ttl_hops`,
  hors périmètre (configuration du scénario, commune à tous les algos).

## Méthode

1. Implémenter H1 et H3 dans `DasfVV2Routing` (H2 et H4 sont des
   paramètres existants), avec un test d'équivalence v1 et un test
   unitaire par idée.
2. Un seul sweep d'ablation `scripts/sweep_routing.py --algorithm dasfv_v2`
   sur les graines 1 à 4 : v1, chaque idée seule, toutes, toutes moins une,
   plus `k_min=8` et `delta=0.2` sur la combinaison (12 variantes, 48 runs).
   La variante v1 doit retrouver ligne à ligne la baseline `dasfv`
   (contrôle de déterminisme).
3. Règle fixe (plan, Task 6) : une idée est candidate si elle passe seule
   contre la v1 ; la combinaison des candidates doit passer contre la v1, et
   aucune candidate ne doit faire perdre plus d'1 point à la combinaison.
4. Les idées rejetées sont **retirées du code** ; les retenues deviennent les
   défauts de `dasfv_v2`. Si aucune ne passe, `dasfv_v2` n'est pas créé
   (seule l'archive du sweep est commitée, avec ce résultat négatif).
5. Validation sur les graines 42 1 2 3, adoption 0,5 : v2 contre v1.

## Hors périmètre

`network.py`, `SimulationConfig` et ses défauts (dont `BleConfig` et la
perte de port), les autres algorithmes, `DasfVRouting` et ses défauts.

## Tests

- `pytest` et `ruff check .` verts à chaque commit.
- Test d'équivalence : `DasfVV2Routing` avec toutes les idées à leur valeur
  v1 donne le même `SimulationReport` que `DasfVRouting()` sur un petit run
  déterministe.
- Un test unitaire par idée dans `tests/test_routing_dasfv_v2.py`, dans le
  style de `tests/test_routing_dasfv.py`.
- Les CSV et `.json` des sweeps sont archivés dans `archives/` et commités.
