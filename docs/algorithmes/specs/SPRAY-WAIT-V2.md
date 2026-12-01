# Spray and Wait v2 — Spécification

Spray and Wait binaire dont les porteurs en attente ne composent plus que vers leurs destinations.

> **Statut** : implémenté dans `src/festival_ble_sim/routing/spray_wait_v2.py` (`--routing spray_wait_v2`), 8 tests dans `tests/test_routing_spray_wait_v2.py`. Spec rédigée à partir du code, après l'ablation de la mission « algos v2 » (design : `docs/superpowers/specs/2026-11-30-spray_wait-v2-design.md`, plan : `docs/superpowers/plans/2026-11-30-spray_wait-v2.md`). Fiche courte : `docs/algorithmes/spray_wait_v2.md`. La v1 (`docs/algorithmes/specs/SPRAY-WAIT.md`) est inchangée.

---

## 1. Principe

1. **Spray et wait** : identiques à `spray_wait` (`L` jetons, partage binaire, une copie à 1 jeton n'est plus transmise qu'au destinataire).
2. **Liens utiles seulement** (`useful_links_only`) : un porteur dont toutes les copies attendent n'ouvre de connexion qu'avec un voisin destinataire d'un de ses messages.

`SprayAndWaitV2Routing` est une sous-classe de `SprayAndWaitRouting` ; `useful_links_only=False` redonne la v1 au rapport près (test `test_all_ideas_off_is_v1`).

---

## 2. Diagnostic qui motive la règle

Run de diagnostic de la v1, graine 1 du scénario de réglage (spec de design, §2.3) :

- 160 des 1 918 messages spontanés (8,34 points) ne sont pas livrés ; pour **102** d'entre eux (5,32 points), un porteur et la destination sont restés à portée 13 s de suite ou plus (161 s en moyenne) sans livraison.
- 350 188 liens ouverts par `select_links` (3,9 par téléphone et par minute), dont **92,1 %** par un porteur dont toutes les copies attendent, vers un voisin qui n'est pas une destination. Ces liens ne transportent rien (`decide` renvoie `IGNORE`) mais coûtent 12 s de mise en connexion aux deux bouts et une des 6 places de chacun, y compris chez les destinations.
- 99,8 % de l'énergie algo est celle des connexions.

---

## 3. Spécification

### 3.1 État par copie

`routing_state["copies_left"]`, comme la v1 (absent à la création : `L`). Aucun autre état.

### 3.2 Choix des liens (`select_links`)

```
si useful_links_only et copies_left(m) ≤ 1 pour tout m du buffer :
    candidats ← voisins dont l'id est la destination d'un message du buffer
choix de base sur les candidats : destinations d'abord, puis les plus proches,
au plus max_links
```

Buffer vide : aucun candidat, aucun lien (un porteur sans message n'a rien à envoyer). Un message tout juste créé porte `L` jetons : sa source est en spray et garde le choix de base.

### 3.3 Décision et partage

Ceux de la v1 (`docs/algorithmes/specs/SPRAY-WAIT.md`, §3.2 et §3.3).

### 3.4 Buffer et livraison

FIFO du moteur, aucune purge après livraison, pas d'acks (`uses_delivery_acks = False`).

---

## 4. Paramètres

| Paramètre | Défaut | Valeur v1 | Rôle |
|---|---|---|---|
| `initial_copies` (`L`) | 8 | 8 | budget de copies, ≥ 2 ; `--spray-initial-copies` dans `main.py` et les scripts (le registre le passe) |
| `useful_links_only` | `True` | `False` | un porteur en attente ne compose que vers ses destinations |

---

## 5. Implémentation dans le simulateur

- Hooks : `select_links` (surchargé), `decide` et `on_forward` hérités.
- Coût radio/énergie : aucun ajout ; la règle supprime des connexions.
- Oracle : aucun. Le filtre lit le buffer du porteur et l'identifiant des voisins, vu dans leurs annonces, exactement ce que la classe de base lit déjà ; l'ordre par distance (proxy RSSI) est inchangé.

---

## 6. Résultats de l'ablation

Scénario de réglage, graines 1 à 4 : `--size small --duration 3600 --adoption 0.25 --reply-probability 0.5 --followup-probability 0.3 --gps-fix-failure 0.1 --random-charge --schedule --churn --set 'ble.carry_loss_bins=((0.5,0.0),(0.35,5.0),(0.15,10.0))'` (4 000 festivaliers dont 1 000 avec l'appli, mobilité `group`). Scénario de réglage avec perte de port activée par `--set ble.carry_loss_bins=...`, sans changer les défauts du code.

Archive : `archives/2026-12-01_13-50-43_sweep_spray_wait_v2.csv` (+ `.json`), code `efd46c4`, 9 variantes × 4 graines. La ligne v1 redonne la baseline v1 (`archives/2026-11-30_12-08-26_comparaison_small.csv`) au dernier chiffre sur chaque graine.

Trois idées étaient candidates : H1 `useful_links_only`, H2 `delivery_acks` (acks de livraison du moteur), H3 `focus_min_gain_s` (focus de la dernière copie vers un contact qui a croisé la destination plus récemment, à 60 s ou 300 s). Moyenne ± IC95 :

| Variante | Livraison | ≤ 2 min | ≤ 10 min | Latence moy. / p95 | Overhead | Énergie algo |
|---|---|---|---|---|---|---|
| v1 | 91,39 ± 1,13 % | 21,6 % | 67,1 % | 433 s / 1 306 s | 10,10 | 43,21 mAh/tél. |
| **H1 (retenue)** | **95,95 ± 0,65 %** | **37,2 %** | **80,4 %** | **307 s / 1 068 s** | **9,32 (×0,92)** | **11,20 (×0,26)** |
| H1 + H2 | 95,80 % | 36,7 % | 79,1 % | 318 s | 7,22 (×0,71) | 7,58 (×0,18) |
| H1 + H3 60 s | 98,76 % | 51,9 % | 92,5 % | 193 s | 56,60 (×5,60) | 14,51 (×0,34) |
| H1 + H2 + H3 60 s | 98,43 % | 47,3 % | 91,1 % | 215 s | 29,21 (×2,89) | 8,08 (×0,19) |
| H1 + H2 + H3 300 s | 98,14 % | 44,0 % | 89,9 % | 230 s | ×2,06 | ×0,18 |

Gains de livraison par retrait (combinaison − combinaison sans l'idée, graines 1 2 3 4) :

- H2 dans H1+H2+H3 : −0,33 point (−0,47 −0,11 +0,12 −0,87) → rejetée.
- H1 dans H1+H3 : +2,49 points (+2,09 +3,02 +2,54 +2,33) ; H3 dans H1+H3 : +2,81 points (+2,19 +2,85 +2,72 +3,49).
- H1+H3 contre v1 : +7,37 points, mais overhead ×5,60, au-delà du garde-fou ×1,20 ; retirer H3 est ce qui l'abaisse le plus (H3 à 300 s reste à ×2,06 même avec les acks) → H3 rejetée sur le garde-fou.
- **H1 contre v1 : +4,56 points (+4,74 +4,97 +3,93 +4,60)**, overhead ×0,92, énergie algo ×0,26 → retenue.

Les idées rejetées ont été retirées du code.

---

## 7. Écarts et points d'attention

- **Aveugle** : comme la v1, aucune information de rencontre ; le gain vient seulement des places de connexion libérées.
- **Copies livrées** : sans acks, elles restent en buffer jusqu'au TTL et rappellent encore la destination. Les acks baissent l'énergie algo de 32 % de plus (×0,68 par rapport à H1 seule) sans gain de livraison.
- **Le focus (H3)** livre près de 3 points de plus sous H1 et réduit la latence, mais multiplie l'overhead par plus de 5 : à reconsidérer seulement si le garde-fou d'overhead change.
- **`L` fixe**, indépendant de la densité, comme la v1.
