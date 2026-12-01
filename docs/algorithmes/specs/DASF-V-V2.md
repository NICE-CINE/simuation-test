# DASF-V-V2 — Spécification

`dasfv` avec deux règles en plus : un porteur qui entend la destination garde sa copie, et le budget initial ne descend pas sous 4 copies.

> **Statut** : implémenté dans `src/festival_ble_sim/routing/dasfv_v2.py` (`--routing dasfv_v2`), tests dans `tests/test_routing_dasfv_v2.py`. Spec écrite d'après le code, pas une spec de protocole. **Ne pas confondre** avec `DASF-V.md`, qui décrit le protocole NICE « DASF-V v2 » (version 2 du protocole) : ici, « v2 » désigne la deuxième version *de l'implémentation du simulateur* (`dasfv` étant la première). Fiche courte : `docs/algorithmes/dasfv_v2.md` ; conception et ablation : `docs/superpowers/specs/2026-11-30-dasfv-v2-design.md`.

---

## 1. Paramètres

`DasfVV2Routing(DasfVRouting)` accepte tous les paramètres de `DasfVRouting` (`**kwargs`) et en change ou ajoute deux :

| Paramètre | Défaut v2 | Valeur v1 (`dasfv`) | Rôle |
|---|---|---|---|
| `hold_when_destination_seen` | `True` | `False` | le porteur qui a vu la destination dans les `two_hop_freshness_s` (5 s) garde sa copie |
| `k_min` | `4` | `2` | plancher du budget initial de jetons |

Avec `hold_when_destination_seen=False, k_min=2`, la v2 donne le même rapport que `dasfv`, champ par champ (test d'équivalence sur un run complet).

## 2. Règles de `decide`, dans l'ordre

1. Le contact a déjà le message (tampon ou ack) : `IGNORE`.
2. Si `hold_when_destination_seen` et que le porteur a vu la destination dans les 5 dernières secondes (`_recently_seen(holder, dst)`, sa propre écoute enregistrée par `on_tick`) : `IGNORE`. La copie reste chez lui ; le moteur donne déjà au porteur un lien vers ses destinations en priorité (`select_links`) et livre avant d'appeler `decide`.
3. Sinon, `decide` de `dasfv` inchangé : jetons initiaux `clamp(round(l_base · sqrt(d_ref / densité)), k_min, l_max)` au premier passage, refus d'un contact à batterie critique, relais à 2 sauts, spray, focus PRoPHET, réplication sur mule.

`on_forward`, `on_tick`, `connection_table_bytes` et la purge par ack sont ceux de `dasfv`.

## 3. Facturation

Rien de nouveau. La règle 2 ne lit que la table d'écoute du porteur lui-même, rien du contact. Transferts, connexions, résumés, acks et table par destination (`connection_table_bytes`, 12 o par destination portée par le pair) sont facturés par le moteur comme pour `dasfv`. Un budget plus grand (règle `k_min`) coûte des transferts et des connexions en plus, facturés eux aussi.

## 4. Non modélisé (hérité de `dasfv`)

- Vitesse des mules calculée sur `node.position` (position exacte), batterie et statut de mule du contact lus sans coût, vue « a vu la destination » tirée de la portée déterministe (pas de perte d'annonce).
- Pas de durée maximale de rétention : si la destination entendue n'a pas de lien libre, la copie attend tant qu'elle l'entend.
- Ni RSSI ni perte de port : la v2 ne sait pas plus que la v1 qu'un lien est court.

## 5. Règles essayées et retirées

Ablation du 1er déc. 2026 (`archives/2026-12-01_12-11-10_sweep_dasfv_v2.csv`, graines 1 à 4), garde-fou overhead ≤ ×1,2 contre la v1 :

- **Réinjection de jetons par la source sans ack** (`reinjection_schedule_s=(180, 600)`, copie vide gardée par la source) : +6,28 points seule mais overhead ×1,78. Retirée du code.
- **`k_min=8`** : +5,84 points seule mais overhead ×1,63.
