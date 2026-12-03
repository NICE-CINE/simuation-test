# TIDE v2 — Spécification

TIDE dont les porteurs passifs et les porteurs à 3 liens ne composent plus que vers leurs destinataires, avec une réinjection de la source plus précoce.

> **Statut** : implémenté dans `src/festival_ble_sim/routing/tide_v2.py` (`--routing tide_v2`), 7 tests dans `tests/test_routing_tide_v2.py` ; spec écrite à partir du code ; base : `docs/algorithmes/specs/TIDE.md`. Design et ablation : `docs/superpowers/specs/2026-11-30-tide-v2-design.md`, plan : `docs/superpowers/plans/2026-11-30-tide-v2.md`. Fiche courte : `docs/algorithmes/tide_v2.md`. `TideRouting`, `tide_g` et `tide_g2` sont inchangés. Validée sur le scénario à adoption 0,5 (graines 42 1 2 3) : verdict CONFIRMÉ, voir Critère ci-dessous.

---

## 1. Principe

`TideV2Routing` est une sous-classe de `TideRouting` ; tout ce que la spec TIDE décrit reste vrai (utilité, jetons, îlots, élection, budget de synchronisation de 5 pairs par minute, purge par ACK). Trois réglages changent :

1. **Porteurs passifs** (`passive_dst_links_only`).
2. **Plafond de liens composés** (`dial_link_cap`).
3. **Réinjection plus tôt** (`reinjection_schedule_s`).

---

## 2. Ce qui change par rapport à TIDE

### 2.1 Porteurs passifs (`passive_dst_links_only`, défaut `True`, v1 `False`)

Une copie est passive si elle a 0 jeton (copie d'îlot, fantôme de la source), sauf si c'est la copie de la source et que sa prochaine réinjection est due (âge supérieur au prochain palier de `reinjection_schedule_s`). Si toutes les copies du porteur sont passives, `select_links` ne garde que les candidats destinataires de ses messages. Les liens que d'autres ouvrent vers lui restent utilisables. Les liens écartés ne sont pas tous inutiles : `TideRouting.decide` applique la règle d'îlot avant le compte de jetons, donc une copie à 0 jeton peut encore passer à un contact qui voit la destination ; mais savoir avant la connexion qu'un voisin la voit est la vue à 2 sauts (oracle hérité de la v1) et filtrer dessus l'étendrait. La règle abandonne donc aussi des liens composés à l'aveugle qui auraient servi à l'îlot (il ne se fait plus que sur les liens que d'autres ouvrent), et elle gagne quand même (§4). L'heure du tick vient de `on_tick` (`_tick_now`), `select_links` n'ayant pas de `now`.

- Facturation : rien de nouveau, moins de `connection_setup_mah`.
- Oracle : aucun, le porteur lit son buffer et l'identité annoncée de ses voisins.

### 2.2 Plafond de liens composés (`dial_link_cap`, défaut `3`, v1 `None`)

Dans `select_links`, après le choix de `TideRouting`, un porteur ne garde des non-destinataires que tant qu'il tient moins de `dial_link_cap` liens ; les destinataires de ses messages restent, sans autre plafond que celui du moteur. Les liens tenus se déduisent de `max_concurrent_links` (reçu par `on_ble_config`) moins `max_links`, les créneaux libres que `network._update_connections` passe à `select_links`. Sans `on_ble_config` (tests unitaires), ou avec `max_concurrent_links=None`, la règle ne fait rien. Les liens entrants ne sont pas limités : le plafond ne réserve aucun créneau.

- Facturation : rien de nouveau, moins d'ouvertures et de liens tenus.
- Oracle : aucun.

### 2.3 Réinjection plus tôt (`reinjection_schedule_s`, défaut `(60.0, 120.0, 600.0)`, v1 `(180.0, 360.0, 1200.0)`)

Même mécanisme que TIDE (§2.5 de sa spec) : la source d'un message sans ACK rajoute des jetons à ses trois paliers ; deux paliers tombent désormais avant 2 min. Passé à `TideRouting.__init__`, dont le défaut ne change pas.

---

## 3. Paramètres ajoutés

| Paramètre | Défaut v2 | Valeur v1 |
|---|---|---|
| `passive_dst_links_only` | `True` | `False` |
| `dial_link_cap` | `3` | `None` |
| `reinjection_schedule_s` | `(60.0, 120.0, 600.0)` | `(180.0, 360.0, 1200.0)` |

`seed` est déclaré explicitement (`scripts/sweep_routing.py` ne le passe que s'il figure dans la signature). Le budget de synchronisation (`max_syncs_per_minute`) garde la valeur de TIDE (5).

---

## 4. Résultats

Scénario de réglage, graines 1 2 3 4, appariés contre la v1 (détail et tableaux : design §4.2 ; archives `archives/2026-12-02_18-24-59_sweep_tide_v2.csv` et `archives/2026-12-02_22-24-02_sweep_tide_v2.csv` ; verdict : `scripts/verdict_tide_v2.py`) :

| Métrique | v1 | v2 | Écart |
|---|---|---|---|
| livraison | 99,27 % | 99,41 % | +0,14 point |
| ≤ 2 min | 53,25 % | 54,72 % | +1,47 point |
| ≤ 10 min | 95,87 % | 97,00 % | +1,12 point |
| latence moyenne | 166,4 s | 149,6 s | −16,8 s |
| latence p95 | 525,4 s | 444,5 s | x0,85 |
| overhead | 99,19 | 77,75 | x0,78 |
| énergie algo (mAh/tel.) | 38,80 | 18,83 | x0,485, baisse 4/4 |

Critère retenu : **E** (énergie algo en baisse de plus de 10 % en moyenne, < 0,90 x v1, et en baisse sur chaque graine), garde-fous respectés, pas d'alerte de latence. Validation (adoption 0,5, graines 42 1 2 3) : **validée**, verdict CONFIRMÉ (archive `archives/2026-12-03_09-04-24_comparaison_small.csv`) ; livraison +0,30 point, ≤ 2 min +3,82 points, overhead ×0,64, énergie algo ×0,459 (baisse 4/4 graines), latence moyenne −32 s. Détail et IC dans `docs/superpowers/specs/2026-11-30-tide-v2-design.md` §4.3.

Idée rejetée : H4 (`max_syncs_per_minute=None`), +1,11 point sur la part ≤ 2 min par retrait, ni L ni E.

---

## 5. Écarts et points d'attention

- Découverte parfaite des voisins (limite n° 2 de `docs/revue/2026-11-12-realisme.md`) : les gains sont des bornes hautes.
- Énergie de connexion estimée (`docs/energie/consommation.md`) : le gain d'énergie en hérite.
- `reinjection_schedule_s` doit avoir 3 entrées : `TideRouting` tronque silencieusement toute autre longueur (v1 inchangée).
- Les idées n'agissent que sur le choix des liens et le calendrier de réinjection : la décision par message est celle de TIDE.
