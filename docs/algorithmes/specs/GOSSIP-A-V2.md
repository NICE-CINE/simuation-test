# GOSSIP-A v2 — Spécification

GOSSIP-A dont `select_links` réserve des places de lien aux destinations (B4) et classe les autres voisins par ancienneté du dernier lien (B1). Deux versions : `gossip_a_v2` (latence) et `gossip_a_v2_eco` (énergie).

> **Statut** : écrit depuis le code (`src/festival_ble_sim/routing/gossip_a_v2.py`, `--routing gossip_a_v2` et `gossip_a_v2_eco`), pas de spec de protocole d'origine ; tests dans `tests/test_routing_gossip_a_v2.py`. Design et ablation : `docs/superpowers/specs/2026-11-30-gossip_a-v2-design.md`. Fiche courte : `docs/algorithmes/gossip_a_v2.md`. `GossipARouting` est inchangé. Validation à la graine 42 : faite (§3, sous-section Validation).

---

## 0. Principe

`GossipAV2Routing` est une sous-classe de `GossipARouting` : tout ce qui n'est pas dit ici (probabilité de retransmission, anti-entropie, suppression, jetons de purge, budgets, éviction) est dans `docs/algorithmes/specs/GOSSIP-A.md`. `GossipAV2EcoRouting` est une sous-classe de `GossipAV2Routing` qui ne change que deux défauts. Avec `reserved_dst_slots=0` et `link_choice="nearest"`, `select_links` est celui de la base et le rapport est celui de `gossip_a` à l'identique (test d'équivalence, pour les deux classes).

## 1. Règles ajoutées

1. **B4, places réservées** (`reserved_dst_slots`, `r`) : `select_links` reçoit `max_links` (places libres du téléphone). Il passe d'abord les voisins qui sont la destination d'un message dont le porteur est la source, les plus proches d'abord, puis au plus `max_links − r` autres voisins. Un téléphone qui tient déjà `max_concurrent_links − r` liens n'appelle donc plus que ses propres destinataires. Plafond souple : les appels entrants remplissent encore les places.
2. **B1, ancienneté du dernier lien** (`link_choice="least_recent"`, `link_memory_s`) : les autres voisins sont triés par (destination d'une copie relayée d'abord, heure de la dernière ouverture de lien avec ce pair, jamais relié ou plus ancien que `link_memory_s` en tête, distance). Chaque lien choisi est noté aux deux bouts (`_linked[nœud][pair]`), élagué toutes les `link_memory_s` secondes (`on_tick`).

**Facturation** : aucun octet nouveau. **Oracle** : aucun de plus que la v1. Le porteur lit ses messages, les identifiants des voisins (annonces) et ses propres ouvertures de lien ; les places réservées ne vont qu'aux destinations de ses messages propres, qu'une source connaît. La priorité donnée aux destinations des copies relayées est celle de la `select_links` de base, héritée de la v1 (un relais réel ne connaît qu'une étiquette HMAC, GOSSIP-A.md §2.2) : limite héritée, non étendue par B4.

## 2. Paramètres

| Paramètre | `gossip_a_v2` | `gossip_a_v2_eco` | Valeur v1 |
|---|---|---|---|
| `reserved_dst_slots` | 1 | 3 | 0 |
| `link_choice` | `"nearest"` | `"least_recent"` | `"nearest"` |
| `link_memory_s` | 600,0 | 600,0 | sans objet |
| `seed` | 0 (le registre passe celle du run) | idem | idem |

`seed` est nommé dans les deux constructeurs : `sweep_routing.build_variant` ne passe la graine du run qu'à un constructeur dont la signature la nomme.

## 3. Résultats

Scénario de réglage (`docs/superpowers/specs/2026-11-30-gossip_a-v2-design.md` §2), graines 1 à 4, contre la v1 (ligne `reserved_dst_slots=0;link_choice="nearest"`, identique à la baseline `gossip_a`). Archive : `archives/2026-12-02_20-26-50_sweep_gossip_a_v2.csv` (+ `.json`, commit `ad66306`). Critères : L = gain en 2 min > +2 points et positif sur chaque graine ; E = énergie algo en baisse de plus de 10 % en moyenne (rapport des moyennes < ×0,90) ET en baisse sur chaque graine ; garde-fous livraison −0,2 point, overhead et énergie ×1,20.

| Variante | Livraison | ≤ 2 min | ≤ 10 min | Latence moy. / p95 | Overhead | Énergie algo | Verdict |
|---|---|---|---|---|---|---|---|
| v1 | 99,58 % | 49,2 % | 99,3 % | 143 s / 347 s | ×1,00 | 39,45 mAh | — |
| B4=1 (`gossip_a_v2`) | 99,68 % | 54,8 % (+5,57) | 99,4 % | 130 s / 325 s | ×0,84 | 36,20 (×0,92) | PASS L |
| B4=1 + B1 | 99,72 % | 55,4 % (+6,17) | 99,6 % | 127 s / 316 s | ×0,97 | 36,96 (×0,94) | PASS L |
| B4=3 + B1 (`gossip_a_v2_eco`) | 99,58 % | 49,0 % (−0,24) | 99,1 % | 147 s / 362 s | ×0,73 | 25,14 (×0,64) | PASS E, sans alerte |
| B4=3 | 99,67 % | 46,6 % (−2,61) | 99,1 % | 153 s / 376 s | ×0,60 | 24,19 (×0,61) | PASS E, ALERTE LATENCE |
| B1 seule | 99,71 % | 50,4 % (+1,20) | 99,4 % | 141 s / 341 s | ×1,06 | 39,84 (×1,01) | échec |

Retrait de B1 : dans B4=3, B1 ajoute +2,37 points en 2 min mais −0,12 sur la graine 4, et l'overhead passe à ×1,22 ; dans B4=1, +0,60 point seulement (+0,10 / +0,67 / −0,06 / +1,69 par graine), overhead ×1,15. Elle échoue donc au test de retrait dans les deux ensembles. L'utilisateur l'a gardée pour `gossip_a_v2_eco` (2 déc. 2026), où elle rend la latence presque égale à la v1 au lieu de −2,61 points (B4=3 seule, alerte).

### Validation (graine 42)

Archive : `archives/2026-12-02_22-56-29_comparaison_small.csv` (+ `.json`, commit `4e88ec4`, `dirty: False`). Scénario de **réglage** (adoption 0,25), **graine 42 seule**, n = 1. Chiffres recalculés depuis le CSV ; écarts contre la v1 entre parenthèses.

| Variante | Livraison | ≤ 2 min | ≤ 10 min | Latence / p95 | Overhead | Énergie algo (mAh) | Verdict |
|---|---|---|---|---|---|---|---|
| v1 (`gossip_a`) | 99,57 % | 53,7 % | 99,4 % | 134 s / 333 s | ×1,00 | 39,83 | — |
| `gossip_a_v2` | 99,57 % (±0) | 58,2 % (+4,44) | 99,3 % (−0,12) | 125 s / 329 s | ×0,81 | 36,49 (×0,92) | PASS L |
| `gossip_a_v2_eco` | 99,51 % (−0,06) | 52,7 % (−1,05) | 99,1 % (−0,37) | 140 s / 355 s (p95 ×1,06) | ×0,72 | 25,26 (×0,63) | PASS E |

Le sens est confirmé pour les deux versions (L pour `gossip_a_v2`, E pour `gossip_a_v2_eco`), garde-fous tenus, sans alerte de latence. Limite : une seule graine, sans marge graine par graine ; le scénario de validation de la mission (adoption 0,5, graines 42 1 2 3) n'est pas fait (plus de 10 h par run pour `gossip_a`).

## 4. Limites

- Découverte parfaite des voisins par le simulateur (limite n° 2 de `docs/revue/2026-11-12-realisme.md`) : les gains sont une borne haute.
- Adressage anonyme : B4 ne réserve des places que pour les messages propres.
- B1 non justifiée au test de retrait (voir §3), gardée par décision.
- Énergie de connexion sur des coûts estimés (`docs/energie/consommation.md`).
- Plafond souple seulement.
