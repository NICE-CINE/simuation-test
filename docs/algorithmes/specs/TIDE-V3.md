# TIDE v3 — Spécification

TIDE v2 dont les liens de spray visent une bande de portée et dont le budget initial grossit quand le destinataire n'a pas été vu récemment par la source.

> **Statut** : implémenté dans `src/festival_ble_sim/routing/tide_v3.py` (`--routing tide_v3`), tests dans `tests/test_routing_tide_v3.py` ; spec écrite à partir du code ; base : `docs/algorithmes/specs/TIDE-V2.md`. Fiche courte : `docs/algorithmes/tide_v3.md`. `TideV2Routing` n'a gagné qu'un point d'extension sans effet (`_ranked_picks`, qui appelle `RoutingAlgorithm.select_links` comme avant). Pas encore validée : tous les chiffres ci-dessous sont des ESTIMATIONS de petits runs (une graine, site small, run raccourci), non confirmées.

---

## 1. Principe

Le diagnostic de `tide_v2` place le retard dans la recherche (création jusqu'à un porteur à portée du destinataire : p50 25 s pour les livrés en 2 min, 126 s puis 234 s pour les autres). Les copies restent à 20–30 m de la source parce que `select_links` relie les voisins les plus proches. Objectif : plus de messages livrés en 2 min (au pire 3 min), garde-fous vs v2 : livraison ≥ v2 − 0,2 point, énergie algo et overhead ≤ ×1,10.

## 2. Idées

### 2.1 Bande de spray (`spray_band`)

- **Mécanisme** : dans `select_links`, un porteur qui détient une copie en phase spray (`tokens > 1`, ou jetons pas encore posés : message propre de la source) classe ses voisins avec `routing.base.band_ranked` : destinataires, puis voisins dont la part de portée estimée au RSSI bruité (ombrage tiré, pertes de foule et de port comme le moteur) tombe dans la bande, du plus loin au plus proche, puis les autres par écart à la bande. Les règles de la v2 restent : le filtre des porteurs passifs s'applique avant, le plafond `dial_link_cap` après (les destinataires restent toujours composés). Un porteur sans copie en spray garde le classement v2. `decide` et `on_forward` sont inchangés.
- **Paramètre** : `spray_band=(0.3, 0.45)` ; éteint : `None` (la v2 exacte, aucun tirage). RNG propre `random.Random(f"{seed}-band")`, créé et tiré seulement si la bande est allumée. Le `BleConfig` vient de `on_ble_config`. La bande est une bande de MARGE RSSI : « x % de la portée » n'est exact qu'en plein air ; en foule la perte de corps croît avec la distance, donc la bande 0,4 vise environ 0,56 de la portée réelle (chiffre de la relecture, supposé). Défaut ramené de (0.4, 0.7) à (0.3, 0.45) par décision de l'utilisateur le 15 déc. 2026, après la relecture : « le plus loin d'abord » dans 0,4–0,7 choisit des liens au bord de la portée (~2,8 dB de marge avec la radio de la CLI, pertes et renvois élevés, liens qui sortent de portée pendant les 12 s de mise en connexion ; calcul, non simulé). (0.4, 0.7) reste une variante à tester.
- **Pourquoi plus rapide** : chaque saut de spray éloigne la copie de 0,3 à 0,45 portée au lieu de 1 à 3 m ; les copies couvrent plus de surface en une minute et les îlots atteignent le destinataire plus tôt.
- **Coût attendu** : aucune ouverture en plus (`dial_link_cap` inchangé) ; un peu plus de retransmissions en bord de portée (tx/rx ≈ 1 % de l'énergie algo) ; risque de liens qui cassent avant d'avoir servi. Attendu ×0,9 à ×1,05 en énergie, overhead ≤ ×1,0.
- **Anti-oracle** : le téléphone ne lit que son buffer et le RSSI bruité de ses voisins avant de se connecter ; rien à facturer.
- **Estimation (diagnostic)** : ≤ 2 min 78,8 → 84,3 %, ≤ 3 min 88,0 → 94,5 %, overhead ×0,94, énergie algo ×0,86 (prototype à distance exacte, une graine ; la version RSSI bruité n'a pas été mesurée).

### 2.2 Budget pour destinataire lointain (`far_dst_factor`, `near_window_s`)

- **Mécanisme** : à la première décision de la source sur son propre message (`decide`, jetons pas encore posés, contact ne détenant pas déjà le message), si `_last_met[source][destinataire]` est absent ou plus ancien que `near_window_s`, le budget initial `L0` de tide devient `min(l_max, round(L0 × far_dst_factor))`. `L0`, jetons et réinjections sont posés ici ; la réinjection suit ce `L0`.
- **Paramètres** : `far_dst_factor=1.5`, `near_window_s=300.0` ; éteint : `far_dst_factor=1.0` (la v2 exacte).
- **Pourquoi plus rapide** : les messages en retard ont 6 à 8 copies ; le nombre de chercheurs dispersés manque. Avec la bande chaque jeton en plus devient un chercheur éloigné ; seule, l'idée ajoute surtout des copies près de la source (à tester avec la bande).
- **Coût attendu** : overhead +5 à +10 %, énergie ×1,00 à ×1,03. Au bord du garde-fou ; l'ablation dira si 2 tient.
- **Anti-oracle** : la source lit sa propre table de rencontres (`_last_met[source]`, remplie par `on_tick` avec les voisins qu'elle a eus à portée). Rien n'est lu chez un contact.

### 2.3 `max_syncs_per_minute` (inchangé)

L'argument existe déjà dans `TideRouting` (défaut 5) et la v3 garde 5. À tester par l'utilisateur : 10 (idée H4 rejetée en v2 à +1,7 point seule, redevenue candidate avec le critère ≤ 2 min ; seule à 10/min : overhead ×1,03, énergie ×1,00, estimation de la v2). Variant : `--variant "max_syncs_per_minute=10"` de `sweep_routing.py`.

## 3. Vérifications

`tests/test_routing_tide_v3.py` : tout éteint = rapport de `tide_v2` ; chaque idée seule change le rapport ; la bande classe loin d'abord, garde les destinataires en tête, laisse les porteurs sans spray et la bande éteinte au classement v2, respecte `dial_link_cap` ; le budget n'augmente que pour un destinataire non vu ; enregistrement et construction par `sweep_routing` avec la graine.

## 4. Limites

Estimations d'une graine en small ; en medium la portée en foule dense réduit la bande à 6–10 m (risque de liens cassés pendant la mise en place de 12 s). Découverte parfaite des voisins du simulateur : gains en borne haute.
