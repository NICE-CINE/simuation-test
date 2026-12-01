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

Sources des chiffres : baseline v1 de réglage
`archives/2026-11-30_12-08-26_comparaison_small.csv` (graines 1 à 4, code
`f3dafcc`, `dirty` False ; analyse dans
`docs/resultats/2026-11-30-baseline-v1.md`) et run de diagnostic `dasfv` v1
instrumenté, graine 1 (`diag_dasfv.py`, sortie `diag_dasfv_s1.json`, non
archivée). Contrôle de non-perturbation : le rapport du run de diagnostic est
identique, champ par champ, à la ligne `dasfv` graine 1 de la baseline
(livraison 0,913973, sauts 8,486, overhead 42,23, énergie algo 41,33
mAh/tél.).

### Chiffres de la baseline v1 (scénario de réglage)

| Graine | Livraison (%) | ≤ 2 min (%) | ≤ 10 min (%) | Latence moy. (s) | p95 (s) | Sauts | Overhead | Énergie algo (mAh/tél.) |
|---|---|---|---|---|---|---|---|---|
| 1 | 91,40 | 27,5 | 74,7 | 355 | 1 165 | 8,49 | 42,23 | 41,33 |
| 2 | 91,00 | 27,6 | 72,4 | 376 | 1 278 | 8,50 | 40,76 | 40,67 |
| 3 | 91,62 | 25,0 | 73,5 | 363 | 1 159 | 8,54 | 40,15 | 41,05 |
| 4 | 93,14 | 29,9 | 76,0 | 349 | 1 138 | 8,46 | 41,51 | 41,47 |
| Moy. ± IC 95 % | 91,8 ± 1,5 | 27,5 ± 3,2 | 74,1 ± 2,5 | 361 ± 19 | 1 185 ± 101 | 8,50 ± 0,05 | 41,16 ± 1,43 | 41,13 ± 0,56 |

Les connexions font 99,6 % de l'énergie algo ; aucune éviction de tampon.
Marge jusqu'à 100 % : 6,86 à 9,00 points selon la graine, donc le critère
(+1 point sur chaque graine) est atteignable. Pour comparaison, `spray_wait`
livre 91,4 ± 1,1 %, `tide` 99,3 %, `horizon` 99,2 %, `gossip_a` 99,6 %.

### Ce que fait la v1 (code et diagnostic, graine 1)

`src/festival_ble_sim/routing/dasfv.py`, `network._wanted`,
`network._update_connections`.

1. **Le budget initial est petit, mais `k_min` ne joue presque jamais.** Le
   budget vaut `clamp(round(8 · sqrt(20 / densité)), k_min, l_max)`, la
   densité étant le nombre de téléphones à portée vus sur 10 s. Sur les
   4 243 budgets calculés au cours du run (réponses et relances comprises) :
   2 copies pour 1,1 %, 3 pour 36,3 %, 4 pour 24,6 %, 5 pour 16,6 % ; médiane
   4, et 92,0 % sous 8. Le plancher `k_min` = 2 ne mord donc que sur 1,1 %
   des messages : c'est la règle en racine carrée qui donne 3 à 5 copies.
   `k_min=4` relèverait 37,4 % des budgets d'une ou deux copies ; `k_min=8`
   en relèverait 92,0 %. Les messages perdus avaient un peu moins de copies
   au plus fort (médiane 3, p75 4) que les livrés (médiane 4, p75 5).

2. **Les copies errent autour de la destination jusqu'à la limite de sauts.**
   - `network._wanted` traite la livraison (`contact.id == dst_id`) *avant*
     `hop_limit_reached()` : avec `message_ttl_hops` = 8, une copie peut faire
     8 relais puis la livraison, soit 9 sauts au plus.
   - **88,6 % des livraisons font 9 sauts** (1 553 sur 1 753) ; sauts moyens
     8,46 à 8,54 selon la graine.
   - La branche « relais à 2 sauts » de `decide` donne la copie à tout
     contact qui a vu la destination dans les 5 dernières secondes, **sans
     regarder si le porteur la voit lui-même**. Avec 1 jeton, la copie est
     *déplacée* (`on_forward` vide le tampon du porteur), sur une connexion
     déjà prête, et repart au tick suivant (1 s) chez un autre voisin de la
     destination. **Sur 80 619 relais à 2 sauts, 67 996 (84,3 %) partent d'un
     porteur qui entendait déjà la destination.** Ils croissent avec le saut
     (4 133 au saut 1, 13 320 au saut 8) : une même copie enchaîne les
     relais. À titre de comparaison, le focus fait 34 886 relais, dont
     2 690 (7,7 %) seulement depuis un porteur qui entend la destination, et
     le spray 12 313 (388).
   - Livrer, en revanche, demande une connexion avec la destination : 12 s
     d'établissement (`connection_setup_s`), un lien libre parmi les 6 de
     chaque côté. Le porteur qui reçoit la copie ouvre cette connexion
     (`select_links` : destinations d'abord), mais la copie repart avant
     qu'elle soit prête. **Entre le premier tick où un porteur a la
     destination à portée et la livraison, il s'écoule 89 s en médiane**
     (p25 33 s, p75 233 s, p95 815 s), contre 12 s pour une connexion. D'où
     une part livrée en 2 min de 27,5 % seulement.
   - Coût : chaque changement de porteur abandonne une connexion ouverte vers
     la destination (12 s d'établissement facturées aux deux bouts) ; les
     connexions font 99,6 % de l'énergie algo.

3. **Les pertes : surtout des messages restés à portée de leur
   destination.** 165 messages perdus sur 1 918 (8,6 %) :
   - 130 (78,8 %) : un porteur a eu la destination à portée pendant la vie du
     message, 148 ticks en médiane (p25 56, p75 261) ; au dernier relevé, 76
     avaient encore des copies vivantes et 54 n'avaient plus que des copies
     bloquées par la limite de sauts. Ce sont les victimes directes du
     diagnostic 2 : la copie ne reste jamais 12 s chez un même porteur
     proche de la destination, puis s'arrête à 8 relais là où elle se
     trouve.
   - 34 (20,6 %) : aucune copie n'a jamais eu la destination à portée,
     copies vivantes jusqu'à l'expiration (budget trop petit ou copies mal
     placées ; rien ne les relance).
   - 1 : destination jamais active (départ, churn). Aucun message perdu
     faute d'avoir quitté la source, aucune éviction.

   Le relais à 2 sauts explique donc jusqu'à 6,8 points de livraison sur la
   graine 1 (130 / 1 918), et le manque de copies ou de relance au plus
   1,8 point (34 / 1 918).

Indice secondaire, sur le run jouet du test d'équivalence (60 personnes,
600 s, config neutre, `random_waypoint` : rien de représentatif) : la v2
provisoire (H1 + H2 + H3) y fait 3,7 sauts par livraison contre 5,6 pour la
v1, avec un overhead de 25,9 contre 36,0.

### Ce que changent la nouvelle radio et la perte de port

- **PR #51.** La portée dépend de la foule (50 m en plein air, ~30 m à
  3 m²/personne, ~15 m en zone dense). L'aléa est corrélé sur 20 s : un lien
  en panne le reste plusieurs ticks, une connexion n'est pas fermée par une
  panne. Les acks sont facturés (210 o, temps d'antenne des deux radios). Un
  voisin fermé pour inactivité n'est rappelé qu'après 5 min s'il n'y a rien
  de nouveau (`reconnect_backoff_s`). Le défaut du relais à 2 sauts existait
  avec l'ancienne radio (8,65 sauts, rapport de phase 1) ; il est aussi net
  avec la nouvelle (8,50).
- **Adoption 0,25.** Un quart des gens portent l'appli : moins de voisins,
  donc des budgets un peu plus grands (médiane 4), mais aussi moins de
  relais.
- **PR #52.** La moitié des téléphones perdent 5 ou 10 dB : leurs liens sont
  plus courts, la portée d'une paire dépend des deux bouts. La v1 ne le sait
  pas (elle ne lit ni RSSI ni perte de port), la v2 non plus.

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
(provisoirement : toutes les idées activées), pour que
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
- **Effet attendu :** vise directement 84,3 % des relais à 2 sauts (67 996
  sur 80 619 partent d'un porteur qui entend la destination) et la classe de
  pertes principale : 130 des 165 messages perdus sur la graine 1 (6,8 points)
  ont eu un porteur à portée de leur destination, 148 ticks en médiane. Une
  copie qui reste 12 s chez un tel porteur peut être livrée : gain attendu de
  plusieurs points de livraison, sauts moyens nettement sous 8,5 (88,6 % des
  livraisons à 9 sauts aujourd'hui), attente après la première mise à portée
  (89 s en médiane) ramenée vers le temps d'une connexion, donc part livrée
  en 2 min (27,5 %) en hausse, et moins d'établissements de connexion pour
  rien, donc énergie algo en baisse.
- **Risque :** la destination est entendue mais n'a pas de lien libre (ses
  6 liens sont pris) ou le lien est en panne prolongée (aléa corrélé 20 s) ;
  la v1 aurait passé la copie à un voisin peut-être déjà connecté à la
  destination. L'ablation tranche. Aucune règle de secours (durée maximale
  de rétention ou autre) n'est ajoutée dans cette v2 : si H1 échoue, on
  regarde la latence et le diagnostic, et la piste est notée pour une
  suite, hors de ce plan.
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
- **Mécanisme :** le budget médian est de 4 copies, 37,4 % des budgets
  valent 2 ou 3, 92,0 % sont sous 8 (diagnostic 1). Avec `k_min=4`, plus
  aucun budget sous 4 ; avec `k_min=8`, plus aucun sous 8, comme
  `spray_wait`.
- **Effet attendu :** plus de copies indépendantes, donc plus de chances
  qu'une croise la destination. La classe de pertes visée est petite :
  34 messages sans aucune copie jamais à portée de la destination
  (1,8 point sur la graine 1), et les perdus avaient à peine moins de copies
  que les livrés (médiane 3 contre 4). Gain attendu modeste, surtout en
  complément de H1 ; `k_min=4` ne change que 37 % des budgets, d'où la
  variante `k_min=8`.
- **Coût radio/énergie :** chaque spray en plus est un transfert de données,
  et le plus souvent une connexion de plus (12 s d'établissement aux deux
  bouts, puis maintien), facturés par le moteur, plus la table
  (`connection_table_bytes`) et les résumés. Garde-fou +20 % : à surveiller
  surtout pour `k_min=8`.
- **RAM :** plus de copies en tampon, mais bornées : `node_buffer_capacity`
  100 × 1 000 téléphones = 100 000 copies au plus, quelques dizaines de Mo
  par run, devant un pic v1 mesuré ≤ 0,6 Go. 12 workers restent possibles.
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
  perdues ou bloquées (diagnostic 3) : les 34 messages jamais à portée
  (1,8 point) et les 54 dont les copies étaient toutes bloquées par la
  limite de sauts (2,8 points), puisque les copies réinjectées repartent de
  la source avec tout leur budget de sauts. Surtout la queue de
  distribution (p95 de 1 185 s, part livrée en 10 min de 74,1 %). La source
  garde aussi sa chance de livrer elle-même si elle recroise la
  destination.
- **Coût radio/énergie :** des sprays en plus, seulement pour les messages
  sans ack après 3 puis 10 min, facturés comme H2. **Principal risque pour
  le garde-fou d'énergie :** tant que la copie vide est dans son tampon
  (jusqu'à l'ack ou au TTL de 30 min), la source compte comme un nœud
  « avec quelque chose à envoyer » (`network._update_connections`,
  `if not snapshot.get(node_id)`). Elle continue donc d'ouvrir des
  connexions, jusqu'à 6, à 12 s d'établissement payées aux deux bouts, alors
  que la v1 cessait dès que sa dernière copie partait. Les connexions font
  99,6 % de l'énergie algo. L'id de la copie dans les résumés ne coûte rien
  de plus : `outbox` le liste déjà quand l'algorithme utilise les acks.
- **RAM :** au plus une copie vide par message non acquitté chez sa source
  (quelques messages par téléphone, TTL 30 min), dans la même borne de
  100 000 copies que H2 (tampons de 100 messages) : quelques dizaines de Mo
  au plus.
- **Oracle :** non. La source ne lit que son propre tampon ; elle sait si
  le message est livré uniquement par l'ack du moteur
  (`uses_delivery_acks`), jamais par un ensemble global.
- **Références :** propre au projet, reprise de la réinjection de `tide`
  (`TideRouting._maybe_reinject`, calendrier différent et budget recalculé
  sur la densité).

### Pistes écartées

- **H4 du premier jet, hystérésis du focus plus forte** (`delta=0.2`, du
  sweep du 22 nov.) : retirée après le diagnostic. Le focus ne fait que
  2 690 relais depuis un porteur qui entend la destination (contre 67 996
  pour le relais à 2 sauts), H1 les bloque déjà, et aucune classe de pertes
  ne le met en cause. Économise 8 runs.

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

1. Implémenter H1 et H3 dans `DasfVV2Routing` (H2 est un paramètre
   existant), avec un test d'équivalence v1 et un test unitaire par idée.
2. Un seul sweep d'ablation `scripts/sweep_routing.py --algorithm dasfv_v2`
   sur les graines 1 à 4 : v1, chaque idée seule (H2 avec `k_min` 4 et 8),
   toutes, toutes moins une (9 variantes, 36 runs, 3 vagues à 12 workers,
   1 h 30 à 2 h). La combinaison avec `k_min=8` n'est lancée qu'en
   confirmation, si `k_min=8` l'emporte seul. La variante v1 doit retrouver
   ligne à ligne la baseline `dasfv` (contrôle de déterminisme).
3. Règle fixe (plan, Task 6) : une idée est candidate si elle passe seule
   contre la v1 ; la combinaison C des candidates doit passer contre la v1
   (gain et garde-fous) ; et chaque idée X de C n'y reste que si C bat
   « C moins X » de plus d'1 point en moyenne **et** sur chaque graine (les
   garde-fous restent comparés à la v1). Pour un C à deux idées,
   « C moins X » est la ligne de l'autre idée seule, déjà lancée.
4. Les idées rejetées sont **retirées du code** ; les retenues deviennent les
   défauts de `dasfv_v2`. Si aucune ne passe, `dasfv_v2` n'est pas créé
   (seule l'archive du sweep est commitée, avec ce résultat négatif).
5. Validation sur les graines 42 1 2 3, adoption 0,5 : `dasfv_v2` seul
   (4 runs, une vague, 1,5 à 2 h), comparé à la baseline v1 de validation,
   finie et commitée (`archives/2026-11-30_17-59-16_comparaison_small.csv` :
   `dasfv` 84,79 ± 2,27 %, 1 h 33 par run, RSS < 1 Go). Critère commun à la
   mission : v1 et v2 sur les 4 graines (moyenne ± IC à 95 % et écart
   apparié par graine, graine 42 mise en avant). La décision est prise au
   réglage ; si l'écart moyen de validation est négatif, le résultat est
   rapporté « non confirmé en validation », sans retoucher le code.
6. Enregistrer `dasfv_v2` au registre l'ajoute aussi à la liste par défaut
   de `scripts/compare_algorithms.py` (`ALGORITHMS = ROUTING_NAMES`) : une
   comparaison lancée sans `--algorithms` fait un run de plus par graine. À
   écrire dans l'entrée README.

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

## Résultats

### Ablation (1er déc. 2026)

`archives/2026-12-01_12-11-10_sweep_dasfv_v2.csv` (+ `.json`), commit
`943dc28`, arbre propre, 36 runs (9 variantes × graines 1 à 4), scénario de
réglage. **Contrôle de déterminisme :** la variante v1 redonne la baseline
`dasfv` (`archives/2026-11-30_12-08-26_comparaison_small.csv`) ligne à
ligne : écart +0,00 sur chaque graine, overhead et énergie algo ×1,00.

Écarts de livraison en points contre la v1 (91,79 ± 1,49 %), par graine
1 / 2 / 3 / 4 ; garde-fous en rapport à la v1 :

| Variante | Livraison (%) | Écart moyen | Par graine | Overhead | Énergie algo | ≤ 2 min | ≤ 10 min | Latence (s) | Sauts | Règle |
|---|---|---|---|---|---|---|---|---|---|---|
| V1 | 91,79 ± 1,49 | — | — | ×1,00 | ×1,00 | 27,5 % | 74,1 % | 361 | 8,50 | — |
| H1 seule | 96,17 ± 1,85 | +4,38 | +5,42 / +3,69 / +4,22 / +4,19 | ×0,54 | ×0,97 | 32,2 % | 83,5 % | 297 | 4,66 | PASS |
| H2 `k_min=4` seule | 93,30 ± 2,31 | +1,51 | +1,82 / +1,01 / +0,98 / +2,21 | ×1,07 | ×1,00 | 27,7 % | 75,9 % | 353 | 8,52 | PASS |
| H2 `k_min=8` seule | 97,63 ± 0,94 | +5,84 | +6,73 / +5,98 / +5,66 / +5,00 | ×1,63 | ×1,01 | 35,8 % | 86,4 % | 275 | 8,48 | échec (overhead) |
| H3 seule | 98,07 ± 0,65 | +6,28 | +6,83 / +7,27 / +5,83 / +5,18 | ×1,78 | ×1,01 | 28,7 % | 86,7 % | 286 | 7,14 | échec (overhead) |
| H1 + H2 (k=4), **retenue** | 97,25 ± 1,12 | +5,46 | +6,00 / +5,25 / +5,83 / +4,77 | ×0,60 | ×0,98 | 34,3 % | 85,9 % | 285 | 4,73 | PASS |
| H1 + H3 | 98,70 ± 0,28 | +6,91 | +7,46 / +7,83 / +6,99 / +5,35 | ×1,09 | ×1,02 | 31,8 % | 91,3 % | 252 | 4,00 | (H3 non candidate) |
| H2 + H3 | 98,55 ± 0,11 | +6,76 | +7,19 / +7,49 / +6,99 / +5,35 | ×1,93 | ×1,01 | 29,2 % | 88,4 % | 275 | 7,26 | (H3 non candidate) |
| H1 + H2 + H3 | 98,91 ± 0,25 | +7,12 | +7,66 / +7,71 / +7,22 / +5,88 | ×1,19 | ×1,02 | 33,6 % | 92,5 % | 241 | 4,13 | (H3 non candidate) |

Décision (règle fixe du plan, Task 6) :

1. Candidates : H1 et H2 `k_min=4` passent seules. H3 et `k_min=8` livrent
   plus mais dépassent le garde-fou d'overhead (×1,78 et ×1,63) : elles ne
   sont pas candidates.
2. C = {H1, H2 k=4} passe contre la v1 (+5,46 points, positif sur chaque
   graine, overhead ×0,60, énergie ×0,98).
3. Interactions : C contre H2 seule (C moins H1) : +3,96 (+4,17 / +4,25 /
   +4,85 / +2,56) ; C contre H1 seule (C moins H2) : +1,08 (+0,57 / +1,57 /
   +1,62 / +0,58). Les deux restent.

H3 est retirée du code ; `dasfv_v2` a pour défauts
`hold_when_destination_seen=True` et `k_min=4`. Pas de sweep de
confirmation : toutes les lignes utiles ont été lancées.

À noter pour une suite : H3 passe le garde-fou dès qu'elle est combinée à
H1 (H1 + H3 : overhead ×1,09, +6,91 points ; H1 + H2 + H3 : ×1,19,
+7,12 points), car H1 supprime la plupart des relais. La règle « candidate
seule d'abord » l'a écartée ; la reprendre demanderait une nouvelle
décision de méthode.
