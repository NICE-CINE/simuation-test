# Spray and Wait v3 — Specification

Spray and Wait v2 dont le spray vise des relais à mi-portée, n'ouvre que les liens utiles et épargne les amis.

> **Statut** : implémenté dans `src/festival_ble_sim/routing/spray_wait_v3.py` (`--routing spray_wait_v3`), tests dans `tests/test_routing_spray_wait_v3.py`. Spec écrite depuis le code. Les chiffres du diagnostic ci-dessous sont des ESTIMATIONS tirées d'un petit run (small, 177 messages, graine 1), non confirmees : aucune campagne n'a été lancée. Fiche courte : `docs/algorithmes/spray_wait_v3.md`. La v2 est inchangée.

`SprayAndWaitV3Routing` sous-classe `SprayAndWaitV2Routing`. Chaque idée est un argument du constructeur ; toutes éteintes (`spray_band=None, needed_dials_spare=None, skip_friends=False, mover_first_s=0.0`), le rapport est celui de la v2 (test `test_all_ideas_off_is_v2`). Les défauts v3 sont dans `__init__`, le registre passe `initial_copies` et `seed`.

## Diagnostic (estimations)

- 34,5 points sur 41,8 de messages non livrés en 2 min : aucune copie à portée de la destination avant 2 min (copies collées à la source, foule à l'arrêt). Tranche 50-80 m : 44 % livrés en 2 min.
- >= 44 % des ouvertures de liens de spray ne peuvent rien porter (~21 % de l'énergie algo).

## Idées

### 1. `spray_band` (v3 : `(0.3, 0.3)`, éteint : `None`)
Mécanisme : `select_links` d'un porteur ayant au moins une copie à plus d'un jeton classe ses voisins avec `base.band_ranked` (destinations d'abord, puis proches de la marge visée par 30 % de la portée, estimée au RSSI bruité, tirage dans un `random.Random(f"{seed}-band")` créé seulement si l'idée est allumée). Si toutes les copies attendent, la règle `useful_links_only` de la v2 s'applique. Pourquoi : chaque génération déplace sinon la copie de 1 à 3 m. Coût : surtout l'overhead (perte de signal faible plus loin ; 0,4 serait environ ×1,15, d'où 0,3). Anti-oracle : RSSI de l'annonce seulement. La bande est une bande de MARGE RSSI : « x % de la portée » n'est exact qu'en plein air ; en foule la perte de corps croît avec la distance, donc la bande 0,4 vise environ 0,56 de la portée réelle (chiffre de la relecture, supposé).

### 2. `needed_dials_spare` (v3 : `1`, éteint : `None`)
Mécanisme : un porteur en spray garde ses destinations plus au plus `sum(ceil(log2 jetons))` sur ses copies en spray, plus `spare`, voisins non destinataires, moins les liens déjà tenus (`max_concurrent_links - max_links`, comme `dial_link_cap` de `tide_v2`). Il exclut les voisins qu'il SAIT servis : ceux à qui il a donné la copie, ou de qui il l'a reçue (mémoire `_gave` par (porteur, msg_id) alimentée dans `on_forward` et purgée toutes les 60 s, jamais `has_message` d'un voisin). Pourquoi : libérer les places de connexion (chez lui et chez les destinataires). Coût : énergie attendue en baisse (estimation -8 à -15 %). Risque : un lien nécessaire échoue, `spare` l'amortit.

### 3. `skip_friends` (v3 : `True`, éteint : `False`)
Mécanisme : en phase spray, `decide` renvoie `IGNORE` pour un contact dans `holder.friends` qui n'est pas la destination, et `select_links` les retire. La livraison à un ami destinataire passe par le moteur. Pourquoi : les amis suivent la source et doublent sa couverture. Coût : nul. Anti-oracle : la liste d'amis est la donnée du téléphone.

### 4. `mover_first_s` (v3 et v2 : `0.0` = éteint, à tester : `30.0`)
Mécanisme : pendant les `mover_first_s` premières secondes d'une copie en spray (`routing_state["spray_since"]`, création pour la source, tick de transfert pour une copie relayée), `decide` ne donne de jetons qu'aux contacts en mouvement. « En mouvement » : le déplacement du propre téléphone du contact sur 10 s d'au moins 3 m, mémorisé dans `on_tick` (accéléromètre). `connection_table_bytes` facture 1 octet par connexion quand l'idée est allumée (0 sinon), alors que `decide` lit l'état courant : un peu plus que ce qui est payé sur une connexion longue. `select_links` ne filtre pas dessus. Simplification : la position vraie sert de capteur, sans bruit. Pourquoi : une copie sur quelqu'un qui marche couvre plus de terrain. Risque : spray retardé dans une zone à l'arrêt.

## Verification
Tests : tout éteint = v2 ; chaque idée seule change le rapport ; bande, plafond, mémoire, amis, mouvement et facturation en tests unitaires.
