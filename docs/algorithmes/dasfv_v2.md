# `dasfv_v2` — DASF-V, version 2 du simulateur

Fichier : `src/festival_ble_sim/routing/dasfv_v2.py`
Spec : `docs/algorithmes/specs/DASF-V-V2.md`

## Principe

Sous-classe de `dasfv` (`DasfVRouting`) : tout le reste (budget selon la
densité, spray, focus PRoPHET, relais à 2 sauts, mules, politique batterie,
purge par l'ACK du moteur) est hérité tel quel. Deux règles s'ajoutent,
chacune un paramètre du constructeur dont la valeur v1 redonne `dasfv` à
l'identique. Elles ont été retenues par l'ablation du 1er déc. 2026
(`archives/2026-12-01_12-11-10_sweep_dasfv_v2.csv`, scénario de réglage,
graines 1 à 4, écarts en points de livraison contre la v1 à 91,8 %) :

- **Le porteur qui entend la destination garde sa copie**
  (`hold_when_destination_seen=True`, v1 `False`). S'il a lui-même vu la
  destination dans les 5 dernières secondes, `decide` renvoie `IGNORE` pour
  toutes les branches : la copie attend chez lui la connexion vers la
  destination (12 s d'établissement), que le moteur ouvre en priorité. Dans
  la v1, le relais à 2 sauts déplaçait la copie à chaque tick d'un voisin de
  la destination à l'autre, jusqu'à la limite de 8 sauts (88,6 % des
  livraisons à 9 sauts). Seule : +4,38 points (+5,42 / +3,69 / +4,22 /
  +4,19), overhead ×0,54, énergie algo ×0,97, sauts 8,50 → 4,66.
- **Plancher de budget à 4 copies** (`k_min=4`, v1 `2`). Dans la foule, la
  règle en racine carrée donnait 2 ou 3 copies à 37 % des messages. Seule :
  +1,51 point (+1,82 / +1,01 / +0,98 / +2,21), overhead ×1,07.

Ensemble : 97,25 ± 1,12 % de livraison, soit +5,46 points (+6,00 / +5,25 /
+5,83 / +4,77), overhead ×0,60, énergie algo ×0,98, part livrée en 2 min
34,3 % (v1 27,5 %), en 10 min 85,9 % (v1 74,1 %), latence moyenne 285 s
(v1 361 s), 4,73 sauts.

## Diagramme

Décision prise pour chaque message du porteur à chaque contact (« nouveau » :
ce qui change par rapport à `dasfv`) :

```mermaid
flowchart TD
    A["Contact entre porteur et voisin"] --> B{"Voisin = destination ?"}
    B -- oui --> L["Livraison (moteur) puis ACK propagé"]
    B -- non --> C{"Voisin a déjà le message ?"}
    C -- oui --> I["IGNORE"]
    C -- non --> HOLD{"Nouveau : porteur entend lui-même la destination (5 s) ?"}
    HOLD -- oui --> I
    HOLD -- non --> T["Jetons initiaux selon la densité, nouveau : au moins 4 (premier passage)"]
    T --> BAT{"Batterie du voisin critique ?"}
    BAT -- oui --> I
    BAT -- non --> H{"Voisin a vu la destination récemment ?"}
    H -- oui --> F1["FORWARD relais 2 sauts"]
    H -- non --> S{"Jetons > 1 ?"}
    S -- oui --> F2["FORWARD spray : division des jetons"]
    S -- non --> U{"Utilité voisin > utilité porteur + delta ?"}
    U -- oui --> F3["FORWARD focus : la copie passe au voisin"]
    U -- non --> M{"Utilité porteur ~ 0, voisin = mule, pas encore répliqué ?"}
    M -- oui --> F4["FORWARD réplication mule"]
    M -- non --> I
```

## Forces

- Une copie arrivée près de sa destination y reste : moitié moins de sauts,
  moitié moins d'overhead, et plus de livraisons en 2 et 10 min.
- Aucun octet ni aucune lecture du contact en plus : le porteur se sert de
  sa propre écoute des annonces, déjà tenue par `on_tick`.
- Chaque règle se coupe par son paramètre (ablations, comparaison à la v1).

## Faiblesses

- Hérite des oracles de la v1 : vitesse des mules calculée sur la position
  exacte, batterie et statut de mule du contact lus sans coût, vue « a vu la
  destination » tirée de la portée déterministe.
- Si la destination entendue n'a pas de lien libre ou que le lien reste en
  panne, la copie attend au lieu de passer ; aucune durée maximale de
  rétention.
- Rien ne relance un message dont toutes les copies se sont perdues : la
  réinjection par la source (H3) livrait plus (+6,28 points seule) mais
  multipliait l'overhead par 1,78 et a été retirée ; `k_min=8` (+5,84
  points) aussi, à ×1,63.
- **Le gain dépend de la découverte parfaite du simulateur.** H1 garde la
  copie dès que le porteur « entend » la destination : le moteur donne à
  chaque téléphone, à chaque seconde, tous ses voisins à portée, et le
  destinataire y est reconnu sans délai ni coût (limite n° 2 de
  `docs/revue/2026-11-12-realisme.md`). Un vrai téléphone découvre ses
  voisins avec retard et en rate : les +5,5 points de livraison mesurés sont
  une borne haute, à confirmer avec un modèle de découverte (scan BLE
  intermittent, annonces perdues). Les règles anti-oracle de `CLAUDE.md`
  autorisent cette lecture des voisins, d'où l'absence de signalement en
  relecture.

## References

Origine : sous-classe de `dasfv` propre au projet, règles choisies par
ablation (`docs/superpowers/specs/2026-11-30-dasfv-v2-design.md`).

- H. Dubois-Ferrière, M. Grossglauser, M. Vetterli, *Age Matters: Efficient Route Discovery in Mobile Ad Hoc Networks Using Encounter Ages*, ACM MobiHoc, 2003. — FRESH : ne passer la main qu'à un nœud qui a vu la destination plus récemment que soi (rétention de la copie).
- T. Spyropoulos, K. Psounis, C. S. Raghavendra, *Efficient Routing in Intermittently Connected Mobile Networks: The Multiple-Copy Case*, IEEE/ACM Transactions on Networking 16(1), 2008. — le nombre de copies règle le compromis délai/coût (plancher de budget).
