# HORIZON v2 — Spécification

`horizon` dont les porteurs en attente ne composent plus que vers les destinations de leurs copies et leurs prochains sauts de tirage.

> **Statut** : implémenté dans `src/festival_ble_sim/routing/horizon_v2.py` (`--routing horizon_v2`), 8 fonctions de test (10 cas avec le paramétrage) dans `tests/test_routing_horizon_v2.py`. Algorithme conçu pour ce simulateur, sans document d'origine : spec rédigée à partir du code, après l'ablation de la mission « algos v2 » (design : `docs/superpowers/specs/2026-11-30-horizon-v2-design.md`, plan : `docs/superpowers/plans/2026-11-30-horizon-v2.md`). Fiche courte : `docs/algorithmes/horizon_v2.md`. La v1 (`docs/algorithmes/specs/HORIZON.md`) est inchangée.

---

## 1. Motivation

Sur le scénario de réglage, `horizon` livre 99,2 % des messages : le critère « +1 point de livraison » est hors d'atteinte (plafond 0,81 point en moyenne). Le critère retenu est « part livrée en 2 min au plus **ou** énergie algo » (§ critères de la spec de design). Les connexions font 39,06 des 43,01 mAh d'énergie algo par téléphone (90,8 %) : chaque lien ouvert coûte 12 s d'établissement aux deux bouts, une place sur chacun et 3 mA au-delà du premier. Or un porteur dont toutes les copies attendent ouvre des liens qui ne transportent rien.

---

## 2. Différences avec `horizon`

### `useful_links_only`

`select_links` : si aucune copie du porteur ne peut se répandre, les candidats se réduisent aux voisins qui sont la destination d'une de ses copies ou le prochain saut de tirage (`_pull_target`) d'une d'elles, puis `HorizonRouting.select_links` s'applique (prochains sauts d'abord, puis les plus proches, dans la limite de `max_concurrent_links`).

Une copie « peut se répandre » (`_spreadable`) si elle a plus d'un jeton, si `hops < ttl_hops - horizon_hops` (ou pas de `ttl_hops`) et si elle n'a pas de prochain saut de tirage (sinon `decide` ne l'envoie qu'à lui). `decide` n'est pas surchargé : un lien ouvert par l'autre bout sert comme en v1. Aucun octet facturé en plus ; moins de connexions.

Ce que la règle abandonne : une copie à un jeton peut encore, dans `decide` de `fresh_spray`, passer à un voisin qui a vu la destination (`met_dst`), à un voisin plus frais (focus) ou à une borne. Un porteur en attente ne compose donc plus à l'aveugle vers ces contacts ; ces transferts n'ont plus lieu que sur les liens ouverts par les autres. On ne filtre pas sur `met_dst` : qui a vu la destination n'est connu qu'une fois connecté (table facturée par connexion, `connection_table_bytes`), le lire avant serait un oracle. La règle supprime donc des liens inutiles et aussi des liens qui auraient pu servir ; elle gagne quand même (§5). Un émetteur borne n'est pas filtré (pas de batterie à économiser) ; les scénarios de réglage et de validation n'ont pas de balise, les résultats mesurés n'en dépendent pas.

---

## 3. Paramètres

| Paramètre | Défaut v2 | Valeur v1 |
|---|---|---|
| `useful_links_only` | `True` | `False` |
| `**horizon_kwargs` | ceux de `horizon` | — |

---

## 4. Non modélisé

Ce que `horizon` ne modélise pas (`HORIZON.md` §7), plus :

- **Découverte parfaite des voisins.** Le gain de `useful_links_only` suppose que le moteur donne à chaque téléphone tous ses voisins à portée à chaque tick et que la destination s'y reconnaît sans délai (limite n° 2 de `docs/revue/2026-11-12-realisme.md`) : borne haute.
- **Oracle hérité de la v1.** `_next_hop` départage à égalité de sauts par la distance réelle (`node.position`), présentée comme un RSSI sans le bruit ni le fading d'un vrai RSSI (spec de design §2.4). La v2 ne le change pas.
- Effet sur les balises non mesuré : elles sont exclues du filtre (elles gardent le choix de liens de `horizon`), mais aucun scénario n'en a.

---

## 5. Résultats

Ablation, scénario de réglage (`archives/2026-12-02_14-29-42_sweep_horizon_v2.csv` + `.json`, graines 1 à 4, apparié par graine contre `defaults` = `horizon`). Détail et tableau complet dans la spec de design §6 ; ensemble retenu `F = {useful_links_only=True}`, qui passe L et E :

| | `horizon` | `horizon_v2` (F) |
|---|---|---|
| ≤ 2 min (%) | 30,52 | 45,43 (+14,92 ; g1 à g4 : +11,84 / +17,27 / +13,69 / +16,87) |
| ≤ 10 min (%) | 97,44 | 98,76 |
| Livraison (%) | 99,19 | 99,33 |
| Latence moyenne / p95 (s) | 198 / 442 | 149 / 324 |
| Overhead | 184,72 | 154,13 |
| Énergie algo (mAh/tél.) | 43,01 | 31,24 (×0,73) |
| dont connexions | 39,06 | 27,45 |

Points d'attention : la purge par acks est plus lente (moins de connexions, donc des acks qui circulent moins vite) ; `buffer_eviction_count` passe de 169 / 446 / 91 / 137 (v1, graines 1 à 4) à 4 / 26 / 0 / 18 avec `useful_links_only`.

Validation (adoption 0,5, graines 42 1 2 3) : **validée**, PASS-LE. Archive
`archives/2026-12-02_23-50-32_comparaison_small.csv` (+ `.json`, `_resume.csv`),
contre `horizon` v1 de `archives/2026-11-30_17-59-16_comparaison_small.csv`.
Moyennes sur 4 graines, recalculées par script depuis les deux CSV :

| Métrique | v1 `horizon` | v2 `horizon_v2` | Écart |
|---|---|---|---|
| Livraison | 98,48 % | 98,96 % | +0,48 point |
| Livrés ≤ 2 min | 23,11 % | 33,27 % | +10,16 points |
| Livrés ≤ 10 min | 94,30 % | 97,33 % | +3,04 points |
| Latence moyenne | 242,5 s | 189,9 s | −52,6 s |
| Overhead | 329,07 | 291,81 | ×0,89 |
| Énergie algo (mAh/tél.) | 42,32 | 36,69 | ×0,87 |

Le gain sur la part ≤ 2 min (+10,37 / +10,31 / +9,62 / +10,34 points, graines 1 / 2 / 3 / 42) et sur
l'énergie tient sur chaque graine ; les garde-fous tiennent et aucune
`ALERTE LATENCE`.
