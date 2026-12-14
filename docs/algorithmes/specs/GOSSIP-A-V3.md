# GOSSIP-A v3 — Spécification

`gossip_a_v2` / `gossip_a_v2_eco` avec deux idées de plus pour raccourcir la livraison : liens longs (`link_band`) et probabilité de relais inclinée vers les copies jeunes.

> **Statut** : écrit depuis le code (`src/festival_ble_sim/routing/gossip_a_v3.py`, `--routing gossip_a_v3` et `gossip_a_v3_eco`), pas de spec de protocole d'origine ; tests dans `tests/test_routing_gossip_a_v3.py`. Fiche courte : `docs/algorithmes/gossip_a_v3.md`. Les chiffres du diagnostic ci-dessous sont des ESTIMATIONS tirées de petits runs, non confirmées par une campagne.

---

## 0. Principe

`GossipAV3Routing` sous-classe `GossipAV2Routing` ; `GossipAV3EcoRouting` sous-classe `GossipAV3Routing` avec les défauts de `GossipAV2EcoRouting` (`reserved_dst_slots=3`, `link_choice="least_recent"`) et `link_band=(0.3, 0.3)`. Tout éteint, le rapport est celui de la v2 (resp. v2 eco) à l'identique (test d'équivalence). `select_links` de la v2 gagne un crochet `_neighbor_rank` (distance par défaut) que la v3 surcharge ; comportement v2 inchangé.

## 1. Idées

### V3-1 — Liens longs (`link_band`)

- **Mécanisme** : les voisins sont classés par leur position dans `band_ranked(sender, neighbors, link_band, ble, rng)` au lieu de leur distance. La logique v2 reste en place : places réservées B4 aux destinations des messages propres, destinataires de copies relayées avant les autres ; pour `least_recent`, le rang de bande remplace la distance comme dernier critère (`(relayed, last_link, rang)`).
- **Paramètre** : `link_band: Optional[Tuple[float, float]]` ; v3 `(0.4, 0.4)`, eco v3 `(0.3, 0.3)` (l'énergie eco est proche de son plafond), éteint `None`. La bande est une bande de MARGE RSSI : « x % de la portée » n'est exact qu'en plein air ; en foule la perte de corps croît avec la distance, donc la bande 0,4 vise environ 0,56 de la portée réelle (chiffre de la relecture, supposé).
- **RNG** : `random.Random(f"{seed}-band")`, créé seulement si la bande est allumée ; le `BleConfig` est gardé via `on_ble_config`.
- **Pourquoi plus rapide** : chaque saut avance de ~0,4 R (6-12 m) au lieu de 1,5-5 m ; la zone couverte dans le TTL en sauts est 4 à 10 fois plus grande (estimation). Diagnostic : +5 à +12 points en ≤ 2 min en medium (estimation, non confirmée).
- **Coût attendu** : énergie algo ×1,00 à ×1,08 (plus d'ouvertures si les partenaires sortent de portée), renvois ×1,2 sur tx/rx (~5 % de l'énergie algo) ; overhead ×0,95 à ×1,05 (estimations).
- **Anti-oracle** : `select_links` ne lit que les identifiants des voisins, le RSSI bruité de leurs annonces (via `rssi_range_fraction`) et le buffer / les liens propres du porteur.
- **Éteint** : `link_band=None`.

### V3-2 — Copies jeunes poussées

- **Mécanisme** : dans `forward_probability`, après la valeur v2 `p` : si `p > 0` et `hops >= k_flood` (les règles `H_MAX`, `K_FLOOD`, `K_SUP` restent prioritaires), `p ← min(1, p × young_factor)` si l'âge `now − creation_time` < `young_age_s`, `p ← min(1, p × old_factor)` si > `old_age_s`. Aucun tirage en plus. L'âge vient de `creation_time`, champ en clair du bundle (GOSSIP-A.md §3.1).
- **Paramètres** : `young_age_s=90`, `young_factor=4`, `old_age_s=300`, `old_factor=0,5` (mêmes valeurs pour eco). Éteint : facteurs à 1,0.
- **Pourquoi plus rapide** : seules les copies de moins de 2 min comptent pour l'objectif ; les copies vieilles paient le surcoût. Diagnostic : +1 à +4 points en ≤ 2 min, plus fort avec V3-1 (estimation).
- **Coût attendu** : énergie ≈ ×1,00 ; overhead gardé sous ×1,10 par `old_factor` (estimation).
- **Anti-oracle** : seuls l'âge et les sauts du bundle sont lus ; rien du contact.

## 2. Paramètres

| Paramètre | `gossip_a_v3` | `gossip_a_v3_eco` | Éteint |
|---|---|---|---|
| `link_band` | (0.4, 0.4) | (0.3, 0.3) | `None` |
| `young_age_s` / `young_factor` | 90 / 4,0 | 90 / 4,0 | facteur 1,0 |
| `old_age_s` / `old_factor` | 300 / 0,5 | 300 / 0,5 | facteur 1,0 |
| `seed` | nommé (le registre passe celui du run) | idem | idem |

L'idée « réserve de liens entrants » du diagnostic est écartée et non implémentée.
