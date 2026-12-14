# Spray and Wait v3 — Specification

Spray and Wait v2 dont le spray vise des relais mi-portee, n'ouvre que les liens utiles et epargne les amis.

> **Statut** : implemente dans `src/festival_ble_sim/routing/spray_wait_v3.py` (`--routing spray_wait_v3`), tests dans `tests/test_routing_spray_wait_v3.py`. Spec ecrite depuis le code. Les chiffres du diagnostic ci-dessous sont des ESTIMATIONS tirees d'un petit run (small, 177 messages, graine 1), non confirmees : aucune campagne n'a ete lancee. Fiche courte : `docs/algorithmes/spray_wait_v3.md`. La v2 est inchangee.

`SprayAndWaitV3Routing` sous-classe `SprayAndWaitV2Routing`. Chaque idee est un argument du constructeur ; toutes eteintes (`spray_band=None, needed_dials_spare=None, skip_friends=False, mover_first_s=0.0`), le rapport est celui de la v2 (test `test_all_ideas_off_is_v2`). Les defauts v3 sont dans `__init__`, le registre passe `initial_copies` et `seed`.

## Diagnostic (estimations)

- 34,5 points sur 41,8 de messages non livres en 2 min : aucune copie a portee de la destination avant 2 min (copies collees a la source, foule a l'arret). Tranche 50-80 m : 44 % livres en 2 min.
- >= 44 % des ouvertures de liens de spray ne peuvent rien porter (~21 % de l'energie algo).

## Idees

### 1. `spray_band` (v3 : `(0.3, 0.3)`, eteint : `None`)
Mecanisme : `select_links` d'un porteur ayant au moins une copie a plus d'un jeton classe ses voisins avec `base.band_ranked` (destinations d'abord, puis proches de 30 % de la portee estimee au RSSI bruite, tirage dans un `random.Random(f"{seed}-band")` cree seulement si l'idee est allumee). Si toutes les copies attendent, la regle `useful_links_only` de la v2 s'applique. Pourquoi : chaque generation deplace sinon la copie de 1 a 3 m. Cout : surtout l'overhead (perte de signal faible plus loin ; 0,4 serait environ x1,15, d'ou 0,3). Anti-oracle : RSSI de l'annonce seulement.

### 2. `needed_dials_spare` (v3 : `1`, eteint : `None`)
Mecanisme : un porteur en spray garde ses destinations plus au plus `sum(ceil(log2 jetons))` sur ses copies en spray, plus `spare`, voisins non destinataires, moins les liens deja tenus (`max_concurrent_links - max_links`, comme `dial_link_cap` de `tide_v2`). Il exclut les voisins qu'il SAIT servis : ceux a qui il a donne la copie, ou de qui il l'a recue (memoire `_gave` par (porteur, msg_id) alimentee dans `on_forward`, jamais `has_message` d'un voisin). Pourquoi : liberer les places de connexion (chez lui et chez les destinataires). Cout : energie attendue en baisse (estimation -8 a -15 %). Risque : un lien necessaire echoue, `spare` l'amortit.

### 3. `skip_friends` (v3 : `True`, eteint : `False`)
Mecanisme : en phase spray, `decide` renvoie `IGNORE` pour un contact dans `holder.friends` qui n'est pas la destination, et `select_links` les retire. La livraison a un ami destinataire passe par le moteur. Pourquoi : les amis suivent la source et doublent sa couverture. Cout : nul. Anti-oracle : la liste d'amis est la donnee du telephone.

### 4. `mover_first_s` (v3 et v2 : `0.0` = eteint, a tester : `30.0`)
Mecanisme : pendant les `mover_first_s` premieres secondes d'une copie en spray (`routing_state["spray_since"]`, creation pour la source, tick de transfert pour une copie relayee), `decide` ne donne de jetons qu'aux contacts en mouvement. « En mouvement » : le deplacement du propre telephone du contact sur 10 s au moins 3 m, memorise dans `on_tick` (accelerometre). `connection_table_bytes` facture 1 octet quand l'idee est allumee (0 sinon), `decide` le lit apres la connexion ; `select_links` ne filtre pas dessus. Simplification : la position vraie sert de capteur, sans bruit. Pourquoi : une copie sur quelqu'un qui marche couvre plus de terrain. Risque : spray retarde dans une zone a l'arret.

## Verification
Tests : tout eteint = v2 ; chaque idee seule change le rapport ; bande, plafond, memoire, amis, mouvement et facturation en tests unitaires.
