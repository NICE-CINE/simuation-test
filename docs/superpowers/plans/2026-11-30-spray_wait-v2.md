# `spray_wait_v2` — plan d'implémentation

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Créer `spray_wait_v2`, sous-classe de `SprayAndWaitRouting` dont trois idées (H1 liens utiles seulement, H2 acks de livraison, H3 focus de la dernière copie) sont chacune un paramètre de constructeur, puis ne garder, comme défauts, que celles qui passent l'ablation.

**Architecture:** Un module `routing/spray_wait_v2.py` (`SprayAndWaitV2Routing(SprayAndWaitRouting)`), enregistré dans `routing/registry.py`. Chaque idée désactivée redonne exactement la v1 (test d'équivalence sur un petit run). Les défauts de la v2 portent toutes les idées pendant le sweep ; l'orchestrateur lance `scripts/sweep_routing.py` sur la VM ; les idées rejetées sont ensuite retirées du code. `spray_wait` et tout le reste du dépôt sont intacts.

**Tech Stack:** Python 3.9, SimPy, pytest, ruff.

**Spec:** `docs/superpowers/specs/2026-11-30-spray_wait-v2-design.md` (diagnostic chiffré, baseline v1, justification de chaque idée et des idées écartées).

## Global Constraints

> ⚠️ **OOM KILLER.** La VM de calcul n'a que **48 Go de RAM**. Si les simulations la dépassent, le OOM killer de Linux tue un worker, et **tout le lancement s'arrête** (`BrokenProcessPool`). Il peut aussi tuer tmux ou sshd. Règles : on ne lance jamais de simulation lourde sans avoir mesuré le pic RAM d'un run de chaque algo sur le scénario concerné ; `workers = min(nproc, floor((48 Go × 0,75) / pic_RSS_max))`, au minimum 1, jamais `nproc` seul ; **un seul lancement lourd à la fois sur la VM** ; après un crash, on vérifie `dmesg -T | grep -i oom`, on baisse `workers` et on ne relance que ce qui manque.

> ⚠️ **AUCUNE SIMULATION LONGUE SUR LE MAC.** Les sweeps du 22 nov. lancés sur le Mac ont été tués après 14 h 36 sans qu'un seul run ne finisse (un run n'écrit sa ligne de CSV qu'à la fin). Tout calcul long se fait sur la VM, dans tmux, **lancé par l'orchestrateur**. Aucun sous-agent ne lance de simulation de lui-même. Sur le Mac, seulement `pytest -x` ciblé et `ruff check .`.

- Python 3.9 (`Optional`, `List`… ; pas de `X | Y`, pas de `match`). Pas de docstrings, commentaires seulement pour un « pourquoi » non évident.
- `pytest` et `ruff check .` verts à chaque commit. Commits conventionnels, une tâche = un commit, message terminé par les lignes d'attribution de la session. Les tests passent un `tmp_path` comme `--archive-dir`.
- **L'original reste intact** : la v2 est une sous-classe enregistrée sous son propre nom dans `routing/registry.py` (`_FACTORIES`, factory `(seed, spray_initial_copies)`). Aucun défaut de `SprayAndWaitRouting` ne change.
- Chaque idée d'optimisation = un paramètre de constructeur (désactivé = comportement v1), testé unitairement. Un test montre que la v2 avec toutes les idées désactivées se comporte exactement comme la v1 (même rapport sur un petit run déterministe). Une idée qui échoue à l'ablation est **retirée du code**, pas laissée désactivée.
- **Pas d'oracle** : tout ce que `decide` lit d'un contact est facturé via `connection_table_bytes` (ou passe par `control_broadcasts`) ; aucune connaissance globale de livraison (seulement les acks moteur, `uses_delivery_acks`) ; l'état qui suppose une copie arrivée va dans `on_forward`/`on_delivered`, pas dans `decide` ; `node.position` est un oracle (utiliser `gps_position()`/`gps_fix()`) ; pas d'itération sur un `set` d'objets nœuds.
- Docs en français, dans le style des fichiers existants.
- Toute simulation est archivée dans `archives/` (défaut des scripts). Un script doit être commité avant d'archiver des runs faits avec lui : la VM lance le sweep sur le commit de la Task 5, arbre propre.
- Hors périmètre : `network.py`, `SimulationConfig` (la perte de port reste un `--set`), les autres algorithmes, `SprayAndWaitRouting` et ses défauts, les scripts de sweep.

### Critères de décision

- Métrique principale : `delivery_ratio`. Garde-fous : `overhead` et énergie algo (`avg_algo_energy_consumed_mah`) ≤ +20 % par rapport à la v1 sur le même scénario.
- Une règle est retenue si le gain moyen dépasse **1 point** de livraison **et** que le gain est positif sur **chaque** graine de réglage.
- Graines de réglage 1 à 4. **La graine 42 n'est jamais utilisée pour régler**, seulement pour la validation finale.
- Rapporter aussi la latence par rapport aux objectifs NICE : `delivered_within_120s_ratio` (≤ 2 min, parfait) et `delivered_within_600s_ratio` (≤ 10 min, acceptable).

### Scénarios et baseline v1

- **Réglage** (graines 1 2 3 4) : `--size small --duration 3600 --adoption 0.25 --reply-probability 0.5 --followup-probability 0.3 --gps-fix-failure 0.1 --random-charge --schedule --churn --set 'ble.carry_loss_bins=((0.5,0.0),(0.35,5.0),(0.15,10.0))'` : 4 000 festivaliers dont 1 000 avec l'appli, mobilité `group`, warm-up 2 700 s, cooldown 1 800 s, radio de foule du CLI.
- **Validation** (graines 42 1 2 3) : le même avec `--adoption 0.5` (2 000 téléphones).
- La perte de port est activée par ce `--set`, sans changer les défauts du code.
- **Baseline v1 de réglage** (`archives/2026-11-30_12-08-26_comparaison_small.csv`, code `f3dafcc`, `docs/resultats/2026-11-30-baseline-v1.md`) : livraison 91,4 ± 1,1 % (g1 91,66 ; g2 90,67 ; g3 92,26 ; g4 90,98), ≤ 2 min 21,6 ± 1,3 %, ≤ 10 min 67,1 ± 2,2 %, overhead 10,10 ± 0,11, énergie algo 43,21 ± 0,87 mAh/tél. Garde-fous v2 : overhead ≤ 12,1, énergie algo ≤ 51,9.
- **Baseline v1 de validation** (finie et commitée : `archives/2026-11-30_17-59-16_comparaison_small.csv`) : `spray_wait` 90,31 ± 1,30 % (g42 90,85 ; g1 90,69 ; g2 89,09 ; g3 90,60), overhead 9,95, énergie algo 44,33 mAh/tél. ; 1 h 06 par run, pic RSS < 0,3 Go. Garde-fous de validation : overhead ≤ 11,94, énergie algo ≤ 53,2.

### Calcul VM

| Lancement | Runs | Workers | Durée d'un run | Temps |
|---|---|---|---|---|
| Sonde RSS (Task 6, step 1) | 1 | 1 | ~28 min (v1 seule : 1 674 s) | ~30 min |
| Sweep d'ablation (Task 6, step 2) | 9 variantes × 4 graines = **36** | 12 | 25 min (v1, ~10 processus en parallèle) à ~35 min (table de H3 en plus ; H1 ouvre moins de connexions) | ⌈36/12⌉ = 3 tours × 25-35 min = **1 h 15 à 1 h 45** (2 h si 40 min) |
| Confirmation (Task 9, si besoin) | 2 × 4 = 8 | 8 | ~30 min | ~30 min |
| Validation (Task 11) | `spray_wait_v2` × 4 graines = 4 | 4 | ~1 h à 1 h 30 (v1 : 1 h 06) | **~1 h 30** |

Pic RSS v1 : ≤ 0,6 Go au réglage, < 0,3 Go en validation. H3 ajoute une table de rencontres de ≤ N² entrées : ≤ 10⁶ au réglage (~100 à 150 Mo), ≤ 4 × 10⁶ en validation (~400 à 600 Mo). Même à 1,5 Go de pic, `floor(36 / 1,5) = 24` ≥ 12 workers ; la sonde reste obligatoire.

## Review Focus

1. **Équivalence v1** : `V1_KWARGS` grandit à chaque tâche ; le test `test_all_ideas_off_is_v1` doit rester vert jusqu'au bout.
2. **H3 déplace la copie dans `on_forward`** (jamais dans `decide`) : une copie perdue en route ne doit pas disparaître du porteur.
3. **Overhead de H3** : marge ~2 transmissions par livraison ; sur le petit run des tests, H3 seule fait +64 % d'overhead et toutes les idées +17 % : la variante à 300 s le borne.
4. **H3 sous H1** : avec H1, les seuls liens entre un porteur en attente et un non-destinataire sont ceux d'un porteur en spray (1,2 % des liens ouverts dans le diagnostic), donc le gain par retrait de H3 dans « toutes » est presque nul par construction ; la décision recalcule les gains après chaque rejet (Task 7).
5. **Déterminisme** : la ligne v1 du sweep doit redonner la baseline v1 graine par graine (Task 7, step 2).
6. **Registre** : quatre autres agents ajoutent leur v2 à `_FACTORIES` en même temps ; ajouter la ligne juste après `"spray_wait"` pour un conflit trivial.

---

## Partie A — implémentation (agent d'implémentation, worktree `feat/spray_wait-v2`)

### Task 0: Préparation

- [ ] **Step 1: Vérifier la branche et l'environnement**

```bash
git branch --show-current          # feat/spray_wait-v2
source .venv/bin/activate
pytest -x -q tests/test_routing_spray_and_wait.py tests/test_sweep_routing.py
ruff check .
```
Expected : tout PASS, `All checks passed!`.

---

### Task 1: Sous-classe, registre et test d'équivalence

**Files:**
- Create : `src/festival_ble_sim/routing/spray_wait_v2.py`
- Modify : `src/festival_ble_sim/routing/registry.py`
- Create : `tests/test_routing_spray_wait_v2.py`

**Interfaces:**
- Produces : `SprayAndWaitV2Routing(initial_copies: int = 8)` ; entrée de registre `"spray_wait_v2"` ; dans le test, `V1_KWARGS`, `_v2(**kw)`, `_config()`, `_node()`, `_msg()`, `_grid()`, `_contacts()`.

- [ ] **Step 1: Test qui échoue**

`tests/test_routing_spray_wait_v2.py` :
```python
from festival_ble_sim.config import AreaConfig, EnergyConfig, SimulationConfig, TrafficConfig
from festival_ble_sim.energy import EnergyModel
from festival_ble_sim.metrics import MetricsCollector
from festival_ble_sim.models import Message, Position
from festival_ble_sim.network import process_node_contacts
from festival_ble_sim.nodes import BaseNode
from festival_ble_sim.routing.registry import build_routing
from festival_ble_sim.routing.spray_and_wait import SprayAndWaitRouting
from festival_ble_sim.routing.spray_wait_v2 import SprayAndWaitV2Routing
from festival_ble_sim.simulation import run_simulation
from festival_ble_sim.spatial import SpatialGrid

# Every idea switched off: must be spray_wait exactly.
V1_KWARGS = {}


def _v2(**kwargs):
    return SprayAndWaitV2Routing(**{**V1_KWARGS, **kwargs})


def _config():
    return SimulationConfig(
        duration_s=300.0, num_festivaliers=40, random_seed=3, area=AreaConfig(width_m=60.0, height_m=60.0),
        traffic=TrafficConfig(messages_per_hour_range=(60.0, 120.0), payload_size_range_bytes=(20, 100)),
        energy=EnergyConfig(background_current_ma=36.0, phone_current_ma=0.0),
    )


def _node(node_id, x=0.0):
    return BaseNode(node_id=node_id, position=Position(x, 0.0), radio_range_m=50.0, buffer_capacity=10, battery_mah=100.0)


def _msg(msg_id=1, src_id=1, dst_id=99, copies_left=None):
    message = Message(msg_id=msg_id, src_id=src_id, dst_id=dst_id, size_bytes=10, creation_time=0.0, ttl_s=1800.0)
    if copies_left is not None:
        message.routing_state["copies_left"] = copies_left
    return message


def _grid(*nodes):
    grid = SpatialGrid(100.0, 100.0, cell_size_m=50.0)
    for node in nodes:
        grid.insert(node)
    return grid


def _contacts(algo, sender, grid, now=1.0):
    process_node_contacts(
        now=now, sender=sender, grid=grid, routing_algorithm=algo,
        energy_model=EnergyModel(EnergyConfig()), metrics=MetricsCollector(),
    )


def test_all_ideas_off_is_v1():
    v1 = run_simulation(_config(), routing_algorithm=SprayAndWaitRouting())
    assert v1.messages_delivered > 0
    assert run_simulation(_config(), routing_algorithm=_v2()) == v1


def test_registry_passes_the_spray_initial_copies():
    assert isinstance(build_routing("spray_wait_v2", 1), SprayAndWaitV2Routing)
    assert build_routing("spray_wait_v2", 1)._initial_copies == 8
    assert build_routing("spray_wait_v2", 1, 16)._initial_copies == 16
```
(`_grid`, `_contacts`, `_node`, `_msg` servent aux tâches suivantes. La Task 4 ajoute `from festival_ble_sim.routing.base import RoutingDecision`.)

- [ ] **Step 2: Vérifier l'échec**

Run : `pytest -x tests/test_routing_spray_wait_v2.py -v`
Expected : FAIL, `ModuleNotFoundError: No module named 'festival_ble_sim.routing.spray_wait_v2'`

- [ ] **Step 3: Implémenter**

`src/festival_ble_sim/routing/spray_wait_v2.py` :
```python
from __future__ import annotations
from .spray_and_wait import SprayAndWaitRouting


class SprayAndWaitV2Routing(SprayAndWaitRouting):
    def __init__(self, initial_copies: int = 8) -> None:
        super().__init__(initial_copies)
```
`routing/registry.py` : `from .spray_wait_v2 import SprayAndWaitV2Routing` (ordre alphabétique des imports), et dans `_FACTORIES`, juste après `"spray_wait"` :
```python
    "spray_wait_v2": lambda seed, copies: SprayAndWaitV2Routing(initial_copies=copies),
```
(Même comportement que `spray_wait` : `--spray-initial-copies`, 8 par défaut ; `sweep_routing.py` rappelle le constructeur sans `initial_copies`, donc avec son défaut, 8 aussi.)

- [ ] **Step 4: Vérifier**

Run : `pytest -x tests/test_routing_spray_wait_v2.py tests/test_main.py tests/test_compare_algorithms.py -q` puis `ruff check .`
Expected : PASS (les tests du registre et de `compare_algorithms` parcourent `ROUTING_NAMES`, donc couvrent `spray_wait_v2`).

- [ ] **Step 5: Commit**

```bash
git add src/festival_ble_sim/routing/spray_wait_v2.py src/festival_ble_sim/routing/registry.py tests/test_routing_spray_wait_v2.py
git commit -m "feat(spray_wait_v2): register a SprayAndWaitRouting subclass identical to v1"
```

---

### Task 2: H1 — liens utiles seulement (`useful_links_only`)

Cible (spec §2.3) : 92,1 % des liens sont ouverts par un porteur dont toutes les copies attendent ; 102 messages (5,32 points) sont perdus alors qu'un porteur est resté en moyenne 161 s à portée de la destination.

**Files:**
- Modify : `src/festival_ble_sim/routing/spray_wait_v2.py`
- Test : `tests/test_routing_spray_wait_v2.py`

**Interfaces:**
- Produces : paramètre `useful_links_only: bool = False` ; surcharge de `select_links`.

- [ ] **Step 1: Tests qui échouent**

Dans le test, `V1_KWARGS = {"useful_links_only": False}`, puis ajouter :
```python
def test_useful_links_only_dials_only_destinations_once_every_copy_waits():
    sender, near, dst = _node(1), _node(2, 1.0), _node(99, 20.0)
    sender.store_message(_msg(copies_left=1))
    algo = _v2(useful_links_only=True)
    assert algo.select_links(sender, [near, dst], 6) == [dst]
    assert algo.select_links(sender, [near], 6) == []
    assert _v2().select_links(sender, [near], 6) == [near]


def test_useful_links_only_keeps_the_base_order_while_spraying():
    sender, near, far = _node(1), _node(2, 1.0), _node(3, 20.0)
    sender.store_message(_msg(copies_left=1))
    sender.store_message(_msg(msg_id=2, copies_left=4))
    assert _v2(useful_links_only=True).select_links(sender, [far, near], 6) == [near, far]


def test_useful_links_only_counts_a_fresh_source_message_as_spraying():
    sender, near = _node(1), _node(2, 1.0)
    sender.store_message(_msg())
    assert _v2(useful_links_only=True).select_links(sender, [near], 6) == [near]


def test_useful_links_only_with_an_empty_buffer_dials_nobody():
    assert _v2(useful_links_only=True).select_links(_node(1), [_node(2, 1.0)], 6) == []
```
(Un message sans `copies_left` porte `initial_copies` = 8 jetons : la source est en spray.)

- [ ] **Step 2: Vérifier l'échec**

Run : `pytest -x tests/test_routing_spray_wait_v2.py -v`
Expected : FAIL, `TypeError: __init__() got an unexpected keyword argument 'useful_links_only'`

- [ ] **Step 3: Implémenter**

```python
from __future__ import annotations
from typing import List, TYPE_CHECKING
from .spray_and_wait import SprayAndWaitRouting

if TYPE_CHECKING:
    from ..nodes import BaseNode


class SprayAndWaitV2Routing(SprayAndWaitRouting):
    def __init__(self, initial_copies: int = 8, useful_links_only: bool = False) -> None:
        super().__init__(initial_copies)
        self._useful_links_only = useful_links_only

    def select_links(self, sender: "BaseNode", neighbors: List["BaseNode"], max_links: int) -> List["BaseNode"]:
        if self._useful_links_only and all(self._copies_left(m) <= 1 for m in sender.buffer.values()):
            # Only the destination can take a waiting copy: a link to anyone
            # else costs a 12 s setup on both ends and holds a slot on each.
            dst_ids = {m.dst_id for m in sender.buffer.values()}
            neighbors = [n for n in neighbors if n.id in dst_ids]
        return super().select_links(sender, neighbors, max_links)
```

- [ ] **Step 4: Vérifier**

Run : `pytest -x tests/test_routing_spray_wait_v2.py -v` puis `ruff check .`
Expected : PASS (dont `test_all_ideas_off_is_v1`).

- [ ] **Step 5: Commit**

```bash
git add src/festival_ble_sim/routing/spray_wait_v2.py tests/test_routing_spray_wait_v2.py
git commit -m "feat(spray_wait_v2): useful_links_only, waiting holders dial destinations only"
```

---

### Task 3: H2 — acks de livraison (`delivery_acks`)

Cible (spec §2.3) : les copies restent ~90 % de leur temps de vie en buffer après la livraison ; ≥ 87 % des 23 302 liens vers une destination ne livrent rien ; 0,77 transmission par livraison sert un message déjà livré.

**Files:**
- Modify : `src/festival_ble_sim/routing/spray_wait_v2.py`
- Test : `tests/test_routing_spray_wait_v2.py`

**Interfaces:**
- Produces : paramètre `delivery_acks: bool = False`, recopié dans l'attribut d'instance `uses_delivery_acks` que lit le moteur.

- [ ] **Step 1: Test qui échoue**

`V1_KWARGS = {"useful_links_only": False, "delivery_acks": False}`, puis :
```python
def test_delivery_acks_purge_the_delivering_holders_copy():
    for acks in (True, False):
        sender, dst = _node(1), _node(99, 5.0)
        sender.store_message(_msg(copies_left=1))
        algo = _v2(delivery_acks=acks)
        assert algo.uses_delivery_acks is acks
        _contacts(algo, sender, _grid(sender, dst))
        assert dst.has_message(1)
        assert (1 in sender.buffer) is not acks
        assert (1 in sender.acked) is acks
```

- [ ] **Step 2: Vérifier l'échec**

Run : `pytest -x tests/test_routing_spray_wait_v2.py::test_delivery_acks_purge_the_delivering_holders_copy -v`
Expected : FAIL, `TypeError: ... unexpected keyword argument 'delivery_acks'`

- [ ] **Step 3: Implémenter**

Signature : `def __init__(self, initial_copies: int = 8, useful_links_only: bool = False, delivery_acks: bool = False) -> None:` ; corps, après `self._useful_links_only = ...` :
```python
        self.uses_delivery_acks = delivery_acks
```

- [ ] **Step 4: Vérifier**

Run : `pytest -x tests/test_routing_spray_wait_v2.py -v` puis `ruff check .` → PASS.

- [ ] **Step 5: Commit**

```bash
git add src/festival_ble_sim/routing/spray_wait_v2.py tests/test_routing_spray_wait_v2.py
git commit -m "feat(spray_wait_v2): delivery_acks, engine acks purge delivered copies"
```

---

### Task 4: H3 — focus de la dernière copie (`focus_min_gain_s`)

Cible (spec §2.3) : 20 messages jamais à portée d'un porteur alors que la destination est présente, 14 à portée moins de 13 s (1,0 à 1,8 point) ; ≤ 2 min à 21,6 %.

**Files:**
- Modify : `src/festival_ble_sim/routing/spray_wait_v2.py`
- Test : `tests/test_routing_spray_wait_v2.py`

**Interfaces:**
- Produces : paramètre `focus_min_gain_s: Optional[float] = None` ; `self._last_seen: Dict[int, Dict[int, float]]` (nœud → autre nœud → dernière date à portée), rempli dans `on_tick` ; surcharges de `on_tick`, `connection_table_bytes`, `decide`, `on_forward`.

- [ ] **Step 1: Tests qui échouent**

Ajouter l'import `from festival_ble_sim.routing.base import RoutingDecision`, passer à `V1_KWARGS = {"useful_links_only": False, "delivery_acks": False, "focus_min_gain_s": None}`, puis :
```python
def test_focus_forwards_the_last_copy_to_a_contact_that_met_the_destination_later():
    holder, contact, dst = _node(1), _node(2, 5.0), _node(99, 40.0)
    msg = _msg(copies_left=1)
    holder.store_message(msg)
    algo = _v2(focus_min_gain_s=60.0)
    algo.on_tick(30.0, {1: [dst], 99: [holder]})
    algo.on_tick(100.0, {2: [dst], 99: [contact]})
    assert algo.decide(msg, holder, contact, 101.0) is RoutingDecision.FORWARD
    assert _v2().decide(msg, holder, contact, 101.0) is RoutingDecision.IGNORE

    close = _v2(focus_min_gain_s=60.0)
    close.on_tick(50.0, {1: [dst], 99: [holder]})
    close.on_tick(100.0, {2: [dst], 99: [contact]})
    assert close.decide(msg, holder, contact, 101.0) is RoutingDecision.IGNORE

    contact.store_message(_msg(copies_left=1))
    assert algo.decide(msg, holder, contact, 101.0) is RoutingDecision.IGNORE


def test_focus_forward_without_on_forward_keeps_the_holders_copy():
    holder, contact, dst = _node(1), _node(2, 5.0), _node(99, 40.0)
    msg = _msg(copies_left=1)
    holder.store_message(msg)
    algo = _v2(focus_min_gain_s=60.0)
    algo.on_tick(100.0, {2: [dst], 99: [contact]})
    # FORWARD is only an intention: a copy the engine drops gets no on_forward.
    assert algo.decide(msg, holder, contact, 101.0) is RoutingDecision.FORWARD
    assert holder.buffer[1] is msg and msg.routing_state["copies_left"] == 1
    assert not contact.has_message(1)


def test_focus_moves_the_copy_only_once_it_arrived():
    holder, contact, dst = _node(1), _node(2, 5.0), _node(99, 90.0)
    holder.store_message(_msg(copies_left=1))
    algo = _v2(focus_min_gain_s=60.0)
    algo.on_tick(100.0, {2: [dst], 99: [contact]})
    _contacts(algo, holder, _grid(holder, contact), now=101.0)
    assert 1 not in holder.buffer
    assert contact.buffer[1].routing_state["copies_left"] == 1


def test_spraying_copies_still_split_with_focus_on():
    holder, contact = _node(1), _node(2, 5.0)
    holder.store_message(_msg(copies_left=8))
    _contacts(_v2(focus_min_gain_s=60.0), holder, _grid(holder, contact))
    assert holder.buffer[1].routing_state["copies_left"] == 4
    assert contact.buffer[1].routing_state["copies_left"] == 4


def test_focus_bills_the_encounter_table_per_connection():
    node, peer = _node(1), _node(2)
    for msg_id, dst_id in ((1, 7), (2, 7), (3, 8)):
        peer.store_message(_msg(msg_id=msg_id, dst_id=dst_id))
    assert _v2(focus_min_gain_s=60.0).connection_table_bytes(node, peer) == 16
    assert _v2().connection_table_bytes(node, peer) == 0
```

- [ ] **Step 2: Vérifier l'échec**

Run : `pytest -x tests/test_routing_spray_wait_v2.py -v`
Expected : FAIL, `TypeError: ... unexpected keyword argument 'focus_min_gain_s'`

- [ ] **Step 3: Implémenter**

En tête : `import math`, `from typing import Dict, List, Optional, TYPE_CHECKING`, `from ..models import Message`, `from .base import RoutingDecision, per_destination_table_bytes`. Signature : ajouter `focus_min_gain_s: Optional[float] = None,` ; corps :
```python
        self._focus_min_gain = focus_min_gain_s
        self._last_seen: Dict[int, Dict[int, float]] = {}
```
Méthodes :
```python
    def on_tick(self, now: float, neighbors_by_node: Dict[int, List["BaseNode"]]) -> None:
        if self._focus_min_gain is not None:
            for node_id, neighbors in neighbors_by_node.items():
                row = self._last_seen.setdefault(node_id, {})
                for n in neighbors:
                    row[n.id] = now

    def connection_table_bytes(self, node: "BaseNode", peer: "BaseNode") -> int:
        # When node last met each destination the peer carries messages for:
        # what decide() reads about the contact.
        return 0 if self._focus_min_gain is None else per_destination_table_bytes(peer)

    def _seen(self, node_id: int, other_id: int) -> float:
        return self._last_seen.get(node_id, {}).get(other_id, -math.inf)

    def decide(self, message: Message, holder: "BaseNode", contact: "BaseNode", now: float) -> RoutingDecision:
        decision = super().decide(message, holder, contact, now)
        if (
            decision is RoutingDecision.IGNORE
            and self._focus_min_gain is not None
            and not contact.has_message(message.msg_id)
            and self._seen(contact.id, message.dst_id) > self._seen(holder.id, message.dst_id) + self._focus_min_gain
        ):
            return RoutingDecision.FORWARD
        return decision

    def on_forward(self, message: Message, holder: "BaseNode", contact: "BaseNode", forwarded_copy: Message) -> None:
        if self._copies_left(message) > 1:
            super().on_forward(message, holder, contact, forwarded_copy)
            return
        # Focus handoff: the single copy moves rather than splitting.
        forwarded_copy.routing_state["copies_left"] = 1
        holder.buffer.pop(message.msg_id, None)
```
(`on_forward` n'est appelé à 1 jeton que par le focus : la v1 ne transmet jamais une copie en attente.)

- [ ] **Step 4: Vérifier**

Run : `pytest -x tests/test_routing_spray_wait_v2.py tests/test_routing_spray_and_wait.py -v` puis `ruff check .` → PASS.

- [ ] **Step 5: Commit**

```bash
git add src/festival_ble_sim/routing/spray_wait_v2.py tests/test_routing_spray_wait_v2.py
git commit -m "feat(spray_wait_v2): focus_min_gain_s, hand the last copy to a fresher contact"
```

---

### Task 5: Défauts candidats (toutes les idées actives) pour le sweep

**Files:**
- Modify : `src/festival_ble_sim/routing/spray_wait_v2.py` (signature)
- Test : `tests/test_routing_spray_wait_v2.py`

- [ ] **Step 1: Tests qui échouent**

```python
def test_candidate_defaults_enable_every_idea():
    algo = SprayAndWaitV2Routing()
    assert algo._useful_links_only and algo.uses_delivery_acks and algo._focus_min_gain == 60.0


def test_v2_defaults_change_the_run():
    v1 = run_simulation(_config(), routing_algorithm=SprayAndWaitRouting())
    assert run_simulation(_config(), routing_algorithm=SprayAndWaitV2Routing()) != v1
```

- [ ] **Step 2: Vérifier l'échec**

Run : `pytest -x tests/test_routing_spray_wait_v2.py::test_candidate_defaults_enable_every_idea -v` → FAIL.

- [ ] **Step 3: Implémenter**

Signature finale :
```python
    def __init__(
        self,
        initial_copies: int = 8,
        useful_links_only: bool = True,
        delivery_acks: bool = True,
        focus_min_gain_s: Optional[float] = 60.0,
    ) -> None:
```

- [ ] **Step 4: Vérifier**

```bash
pytest -x tests/test_routing_spray_wait_v2.py -v
pytest -x -q
ruff check .
python -c "
import sys; sys.path.insert(0, 'scripts'); import sweep_routing as s
OFF = 'useful_links_only=False;delivery_acks=False;focus_min_gain_s=None'
for v in ['', OFF,
          'useful_links_only=True;delivery_acks=False;focus_min_gain_s=None',
          'useful_links_only=False;delivery_acks=True;focus_min_gain_s=None',
          'useful_links_only=False;delivery_acks=False;focus_min_gain_s=60.0',
          'useful_links_only=False', 'delivery_acks=False', 'focus_min_gain_s=None', 'focus_min_gain_s=300.0']:
    s.build_variant('spray_wait_v2', v, 0)
print('9 variantes OK')"
```
Expected : PASS, `All checks passed!`, `9 variantes OK`. (`pytest -x -q` complet tourne quelques minutes : c'est la seule suite autorisée sur le Mac, pas une simulation longue.)

- [ ] **Step 5: Commit et remise à l'orchestrateur**

```bash
git add src/festival_ble_sim/routing/spray_wait_v2.py tests/test_routing_spray_wait_v2.py
git commit -m "feat(spray_wait_v2): enable every idea by default for the ablation sweep"
git rev-parse HEAD
```
Remettre à l'orchestrateur le hash du commit et les commandes de la Task 6, **puis s'arrêter** : pas de push ni de lancement de son propre chef.

---

## Partie B — sweep (orchestrateur, VM)

### Task 6: Sonde RAM et sweep d'ablation

À lancer **seulement quand aucun autre lancement lourd ne tourne sur la VM**.

- [ ] **Step 1: Sonde RSS (un run, toutes idées actives, ~30 min)**

Sur la VM, dans le dépôt au commit de la Task 5, arbre propre, venv actif :
```bash
tmux new -d -s sw2probe "/usr/bin/time -v python scripts/sweep_routing.py --algorithm spray_wait_v2 \
  --variant '' --seeds 1 --workers 1 \
  --size small --duration 3600 --adoption 0.25 --reply-probability 0.5 --followup-probability 0.3 \
  --gps-fix-failure 0.1 --random-charge --schedule --churn \
  --set 'ble.carry_loss_bins=((0.5,0.0),(0.35,5.0),(0.15,10.0))' 2>&1 | tee sw2_probe.log"
```
Lire `Maximum resident set size` (Ko) et `wall_s` : `workers = min(12, floor(36 Go / pic))`. Attendu ≤ 0,8 Go → 12. La sonde est archivée comme tout run (`archives/<stamp>_sweep_spray_wait_v2.*`, une ligne).

- [ ] **Step 2: Sweep (9 variantes × graines 1 à 4 = 36 runs, 3 tours, ~1 h 15 à 1 h 45)**

```bash
tmux new -d -s sw2 "python scripts/sweep_routing.py --algorithm spray_wait_v2 --seeds 1 2 3 4 --workers 12 \
  --size small --duration 3600 --adoption 0.25 --reply-probability 0.5 --followup-probability 0.3 \
  --gps-fix-failure 0.1 --random-charge --schedule --churn \
  --set 'ble.carry_loss_bins=((0.5,0.0),(0.35,5.0),(0.15,10.0))' \
  --variant '' \
  --variant 'useful_links_only=False;delivery_acks=False;focus_min_gain_s=None' \
  --variant 'useful_links_only=True;delivery_acks=False;focus_min_gain_s=None' \
  --variant 'useful_links_only=False;delivery_acks=True;focus_min_gain_s=None' \
  --variant 'useful_links_only=False;delivery_acks=False;focus_min_gain_s=60.0' \
  --variant 'useful_links_only=False' \
  --variant 'delivery_acks=False' \
  --variant 'focus_min_gain_s=None' \
  --variant 'focus_min_gain_s=300.0' \
  2>&1 | tee sweep_spray_wait_v2.log"
```
Ligne par ligne : toutes actives ; v1 ; H1 seule ; H2 seule ; H3 seule ; toutes sauf H1 ; sauf H2 ; sauf H3 ; H3 à 300 s.
Produit : `archives/<stamp>_sweep_spray_wait_v2.csv` + `.json`. Après un crash : `dmesg -T | grep -i oom`, baisser `--workers`, ne relancer que les couples (variante, graine) absents du CSV.

---

## Partie C — décision et finition (agent d'implémentation, avec le CSV)

### Task 7: Décision

**Files:**
- Create (hors dépôt) : `$SCRATCH/decide_spray_wait_v2.py` (`$SCRATCH` = le dossier scratchpad de la session)

- [ ] **Step 1: Écrire le script de décision**

```python
import csv
import statistics
import sys
from collections import defaultdict

OFF = "useful_links_only=False;delivery_acks=False;focus_min_gain_s=None"
ALL = "defaults"
F300 = "focus_min_gain_s=300.0"
NAMES = ("H1", "H2", "H3")
# The 8 rows of the full H1 x H2 x H3(60 s) factorial in the sweep.
COMBO = {
    (0, 0, 0): OFF,
    (1, 0, 0): "useful_links_only=True;delivery_acks=False;focus_min_gain_s=None",
    (0, 1, 0): "useful_links_only=False;delivery_acks=True;focus_min_gain_s=None",
    (0, 0, 1): "useful_links_only=False;delivery_acks=False;focus_min_gain_s=60.0",
    (0, 1, 1): "useful_links_only=False",
    (1, 0, 1): "delivery_acks=False",
    (1, 1, 0): "focus_min_gain_s=None",
    (1, 1, 1): ALL,
}
EXPECTED_V1 = {1: 0.91658, 2: 0.90665, 3: 0.92259, 4: 0.90983}

rows = defaultdict(dict)
with open(sys.argv[1]) as f:
    for r in csv.DictReader(f):
        rows[r["variant"]][int(r["seed"])] = r
seeds = sorted(rows[OFF])


def mean(v, k):
    return statistics.mean(float(rows[v][s][k]) for s in seeds)


def deltas(a, b):
    return [100 * (float(rows[a][s]["delivery_ratio"]) - float(rows[b][s]["delivery_ratio"])) for s in seeds]


def passes(d):
    return statistics.mean(d) > 1.0 and all(x > 0 for x in d)


def show(label, d):
    print(f"{label:34s} {statistics.mean(d):+6.2f} pts  {' '.join('%+.2f' % x for x in d)}  {'PASS' if passes(d) else 'fail'}")


def guard(v):
    ovh = mean(v, "overhead") / mean(OFF, "overhead")
    energy = mean(v, "avg_algo_energy_consumed_mah") / mean(OFF, "avg_algo_energy_consumed_mah")
    return ovh, energy, ovh <= 1.20 and energy <= 1.20


print("Controle de determinisme (ligne v1 contre la baseline v1) :")
with open(sys.argv[2]) as f:
    base = {int(r["seed"]): r for r in csv.DictReader(f) if r["algorithm"] == "spray_wait"}
same = True
for s in seeds:
    for k in ("delivery_ratio", "overhead", "avg_algo_energy_consumed_mah"):
        if float(rows[OFF][s][k]) != float(base[s][k]):
            same = False
            print(f"  graine {s} : {k} {rows[OFF][s][k]} != {base[s][k]}")
    print(f"  graine {s} : livraison {float(rows[OFF][s]['delivery_ratio']):.5f} (attendu {EXPECTED_V1[s]})")
if not same:
    sys.exit("ARRET : la ligne v1 ne redonne pas la baseline, ne rien decider")

print("\nvariante | livraison | <=2 min | <=10 min | latence s | overhead/v1 | E algo/v1 | min/run")
for v in rows:
    print(f"{v} | {mean(v, 'delivery_ratio'):.4f} | {mean(v, 'delivered_within_120s_ratio'):.3f} | "
          f"{mean(v, 'delivered_within_600s_ratio'):.3f} | {mean(v, 'avg_latency_s'):.0f} | "
          f"{guard(v)[0]:.2f} | {guard(v)[1]:.2f} | {mean(v, 'wall_s') / 60:.0f}")

print("\nSeules contre v1 (diagnostic) :")
for i, name in enumerate(NAMES):
    show(f"{name} seule", deltas(COMBO[tuple(int(j == i) for j in range(3))], OFF))

print("\nValeur de H3 dans la combinaison complete :")
show("H3 60 s par retrait", deltas(ALL, COMBO[(1, 1, 0)]))
show("H3 300 s par retrait", deltas(F300, COMBO[(1, 1, 0)]))
show("H3 300 s contre 60 s", deltas(F300, ALL))

print("\nRetraits iteres (H3 a 60 s) :")
kept = [0, 1, 2]
while kept:
    combo = tuple(int(i in kept) for i in range(3))
    failing = []
    for i in kept:
        d = deltas(COMBO[combo], COMBO[tuple(0 if j == i else combo[j] for j in range(3))])
        show(f"{NAMES[i]} dans {'+'.join(NAMES[j] for j in kept)}", d)
        if not passes(d):
            failing.append((statistics.mean(d), i))
    if not failing:
        break
    weakest = min(failing)[1]
    kept.remove(weakest)
    print(f"  -> {NAMES[weakest]} rejetee, recalcul dans la combinaison restante")
print(f"\nIdees gardees (H3 a 60 s) : {[NAMES[i] for i in kept] or 'aucune'}")
if kept:
    final = COMBO[tuple(int(i in kept) for i in range(3))]
    show("combinaison finale contre v1", deltas(final, OFF))
    print("garde-fous (overhead/v1, E algo/v1, ok) :", guard(final))
```

- [ ] **Step 2: Lancer et contrôler le déterminisme (lecture de CSV, autorisée sur le Mac)**

Run : `python $SCRATCH/decide_spray_wait_v2.py archives/<stamp>_sweep_spray_wait_v2.csv archives/2026-11-30_12-08-26_comparaison_small.csv` (le CSV du sweep, pas celui de la sonde).

**Contrôle de déterminisme** : la variante `useful_links_only=False;delivery_acks=False;focus_min_gain_s=None` doit redonner, graine par graine 1 à 4, les lignes `spray_wait` de la baseline (`delivery_ratio`, `overhead`, `avg_algo_energy_consumed_mah` identiques ; livraison attendue 0,91658 / 0,90665 / 0,92259 / 0,90983). Sinon le script s'arrête : **ne rien décider**, rapporter l'écart à l'orchestrateur (moteur ou configuration qui a dérivé).

- [ ] **Step 3: Appliquer la règle (fixe)**

1. **Retraits itérés** (ce qu'imprime le script) : partir de « toutes » (H1+H2+H3 à 60 s) ; calculer le gain par retrait de chaque idée gardée dans la combinaison courante ; s'il y a des `fail`, rejeter la plus faible, puis recalculer le gain des idées restantes **dans la combinaison restante**, à partir des 8 lignes factorielles déjà dans le sweep, jusqu'à stabilité. Exemples : H1 rejetée → H2 = `useful_links_only=False` − « H3 seule », H3 = `useful_links_only=False` − « H2 seule » ; H2 rejetée → H1 = `delivery_acks=False` − « H3 seule », H3 = `delivery_acks=False` − « H1 seule ». **Sous H1, le gain par retrait de H3 est presque nul par construction** (seuls les porteurs en spray, 1,2 % des liens ouverts, relient encore un porteur en attente à un non-destinataire) : un rejet de H3 dans « toutes » n'est pas un verdict sur H3 sans H1, d'où le recalcul.
2. **Valeur de H3** :
   - si H3 reste avec H1 et H2 (seul contexte où la ligne à 300 s existe) : une seule des lignes « H3 60 s par retrait » / « H3 300 s par retrait » en `PASS` → cette valeur ; les deux → 60 s, sauf si « H3 300 s contre 60 s » est `PASS`, ou si l'overhead de `defaults` dépasse ×1,20 alors que celui de `focus_min_gain_s=300.0` ne le dépasse pas ;
   - si H3 a été rejetée à 60 s alors que « H3 300 s par retrait » est `PASS` : H3 à 300 s revient comme candidate dans la combinaison finale, qui n'est alors plus une ligne du sweep (confirmation obligatoire, Task 9) ;
   - sinon, 60 s.
3. **Combinaison finale contre v1** : gain moyen > 1 point **et** > 0 sur chaque graine, **et** garde-fous (overhead/v1 ≤ 1,20, E algo/v1 ≤ 1,20). Si elle est une ligne du sweep (une des 8 combinaisons, ou `focus_min_gain_s=300.0` pour les trois avec H3 à 300 s), lire cette ligne ; sinon, la Task 9 le mesure.
   - Échec sur un garde-fou : retirer l'idée dont le retrait abaisse le plus la métrique fautive, puis revérifier.
   - Échec sur la livraison : retirer l'idée gardée au plus faible gain par retrait, puis revérifier sur la ligne correspondante.
4. **Aucune idée retenue** : supprimer `spray_wait_v2` (module, ligne du registre, tests), committer l'archive seule (`chore(archives): spray_wait_v2 ablation, no idea kept`) et rapporter les chiffres. Fin du plan.
5. **Idée rejetée qui baisse l'énergie algo de plus de 20 %** (H1 ou H2, attendu) : la retirer quand même, mais le signaler à l'utilisateur dans le rapport (le critère est la livraison seule, il ne change pas).

Noter pour le rapport : livraison, parts ≤ 2 min et ≤ 10 min, latence, overhead et énergie algo de `defaults`, de v1 et de la combinaison retenue, à côté de la baseline v1 (91,4 % ; 21,6 % ; 67,1 % ; 433 s ; 10,10 ; 43,21 mAh), et toutes les lignes « par retrait » imprimées.

---

### Task 8: Retrait des idées rejetées, défauts finaux

**Files:**
- Modify : `src/festival_ble_sim/routing/spray_wait_v2.py`, `tests/test_routing_spray_wait_v2.py`
- Add : `archives/<stamp>_sweep_spray_wait_v2.csv`, `.json` (sweep et sonde, copiés de la VM par l'orchestrateur)

- [ ] **Step 1: Retirer chaque idée rejetée**

- **H1** : paramètre `useful_links_only`, `self._useful_links_only`, `select_links`, l'import `List` s'il ne sert plus ; tests `test_useful_links_only_*` ; clé de `V1_KWARGS`.
- **H2** : paramètre `delivery_acks`, la ligne `self.uses_delivery_acks = ...` ; test `test_delivery_acks_*` ; clé de `V1_KWARGS`.
- **H3** : paramètre `focus_min_gain_s`, `_focus_min_gain`, `_last_seen`, `_seen`, `on_tick`, `connection_table_bytes`, `decide`, `on_forward`, imports devenus inutiles (`math`, `Dict`, `Optional`, `Message`, `RoutingDecision`, `per_destination_table_bytes`) ; tests `test_focus_*`, `test_spraying_copies_still_split_with_focus_on`, l'import `RoutingDecision` du test ; clé de `V1_KWARGS`.

- [ ] **Step 2: Défauts finaux**

Les idées retenues gardent leur défaut actif ; si 300 s est choisi pour H3, il devient le défaut. Renommer `test_candidate_defaults_enable_every_idea` en `test_defaults_enable_the_kept_ideas` et n'y garder que les idées retenues avec leurs valeurs.

- [ ] **Step 3: Vérifier**

```bash
pytest -x tests/test_routing_spray_wait_v2.py -v
pytest -x -q
ruff check .
```
Expected : PASS ; `test_all_ideas_off_is_v1` et `test_v2_defaults_change_the_run` toujours verts. (Si le second échoue avec H2 seule retenue, le petit run n'a peut-être aucune copie à purger : le remplacer par une assertion sur `uses_delivery_acks`, sans toucher au test d'équivalence.)

- [ ] **Step 4: Commit**

```bash
git add src/festival_ble_sim/routing/spray_wait_v2.py tests/test_routing_spray_wait_v2.py archives/*_sweep_spray_wait_v2.*
git commit -m "perf(spray_wait_v2): keep <idées retenues> by default, drop <idées rejetées> after ablation"
```
Dans le corps : pour chaque idée, la ligne « par retrait » du script de décision.

---

### Task 9: Confirmation (orchestrateur, seulement si la combinaison retenue n'est pas une ligne du sweep)

Cas concernés : H3 à 300 s gardée sans H1 ou sans H2, ou seule. À lancer **seulement quand aucun autre lancement lourd ne tourne sur la VM**.

- [ ] **Step 1: Lancer (8 runs, un tour, ~30 min)**

Après la Task 8, le code ne porte plus que les idées retenues, avec leurs défauts : `--variant ''` est la combinaison retenue, et la variante v1 ne nomme que les paramètres **restants** (un paramètre retiré ferait échouer `--variant` dès le départ). Exemple, H1 et H3 à 300 s restent :
```bash
tmux new -d -s sw2c "python scripts/sweep_routing.py --algorithm spray_wait_v2 --seeds 1 2 3 4 --workers 8 \
  --size small --duration 3600 --adoption 0.25 --reply-probability 0.5 --followup-probability 0.3 \
  --gps-fix-failure 0.1 --random-charge --schedule --churn \
  --set 'ble.carry_loss_bins=((0.5,0.0),(0.35,5.0),(0.15,10.0))' \
  --variant '' --variant 'useful_links_only=False;focus_min_gain_s=None' 2>&1 | tee sweep_spray_wait_v2_confirm.log"
```
Si seule H3 à 300 s est retenue, la ligne « H3 à 300 s seule » est `--variant ''`, contre `--variant 'focus_min_gain_s=None'`. Dans tous les cas, la ligne v1 doit encore redonner la baseline graine par graine (même contrôle qu'à la Task 7, step 2).

- [ ] **Step 2: Décider**

`defaults` contre la variante v1 : gain moyen > 1 point **et** > 0 sur chaque graine, **et** garde-fous ≤ 1,20.
- **Échec sur la livraison** : revenir à la meilleure combinaison qui est une ligne du sweep et passe la Task 7, step 3, point 3 (la même avec H3 à 60 s si elle y passait, sinon la même sans H3) ; refaire la Task 8 pour cette combinaison ; si aucune ne passe, chemin « aucune idée retenue » (Task 7, step 3, point 4).
- **Échec sur un garde-fou** : retirer l'idée dont le retrait abaisse le plus la métrique fautive (en pratique H3 à 300 s pour l'overhead), refaire la Task 8, et confirmer à nouveau si la nouvelle combinaison n'est toujours pas une ligne du sweep.

Commit de l'archive : `chore(archives): spray_wait_v2 confirmation run`.

---

### Task 10: Documentation

**Files:**
- Create : `docs/algorithmes/spray_wait_v2.md`, `docs/algorithmes/specs/SPRAY-WAIT-V2.md`
- Modify : `README.md` (§« Algorithmes de routage disponibles », liste `--routing`, ligne `--spray-initial-copies`), `CLAUDE.md` (liste « Implemented »)

Ne décrire que les idées retenues, avec leurs valeurs finales.

- [ ] **Step 1: Fiche courte** `docs/algorithmes/spray_wait_v2.md`, au format de `docs/algorithmes/spray_wait.md` : en-tête (fichier, spec), **Principe**, **Diagramme** (mermaid : la décision de `spray_wait` plus les branches retenues : liens utiles, acks, focus), **Forces**, **Faiblesses**, **Références** (Spray and Focus 2007 et FRESH 2003 si H3 ; Haas et Small 2006 si H2 ; « propre au projet » pour H1 ; l'article d'origine de Spray and Wait).

- [ ] **Step 2: Spec** `docs/algorithmes/specs/SPRAY-WAIT-V2.md`, au format de `docs/algorithmes/specs/SPRAY-WAIT.md` (bandeau de statut « spec rédigée à partir du code », principe, état par copie, décision, partage, paramètres avec défauts, implémentation, écarts, points d'attention). Y mettre le diagnostic qui motive chaque idée retenue (spec de design §2.3), les chiffres du sweep (v1, `defaults`, combinaison retenue, archive citée) et la phrase : « scénario de réglage avec perte de port activée par `--set ble.carry_loss_bins=...`, sans changer les défauts du code ».

- [ ] **Step 3: README** — changements minimaux :
  - après l'entrée `spray_wait` de §« Algorithmes de routage disponibles » :
    `- \`spray_wait_v2\` (\`routing/spray_wait_v2.py\`) — \`spray_wait\` plus <idées retenues en une ligne> ; chaque idée est un parametre du constructeur.`
  - liste `--routing` : ajouter `spray_wait_v2` après `spray_wait` ;
  - `--spray-initial-copies` : « propre a `spray_wait` et `spray_wait_v2` (defaut 8) ».

- [ ] **Step 4: CLAUDE.md** — dans « Implemented », après `` `spray_wait` `` : `` `spray_wait_v2` (`SprayAndWaitRouting` subclass, each idea a constructor flag whose off value is v1: <idées retenues, une demi-ligne chacune, avec ce qui est facturé>; spec in `docs/algorithmes/specs/SPRAY-WAIT-V2.md`) ``.

- [ ] **Step 5: Vérifier et committer**

```bash
pytest -x -q && ruff check .
graphify update .        # graphify-out/ n'est pas suivi par git : rien à committer
git add docs/algorithmes/spray_wait_v2.md docs/algorithmes/specs/SPRAY-WAIT-V2.md README.md CLAUDE.md
git commit -m "docs(spray_wait_v2): algorithm page, spec, README and CLAUDE.md entries"
```

---

### Task 11: Validation finale (orchestrateur, VM)

La baseline v1 de validation est finie et commitée (`archives/2026-11-30_17-59-16_comparaison_small.csv` : `spray_wait` 90,31 ± 1,30 % ; g42 90,85, g1 90,69, g2 89,09, g3 90,60 ; overhead 9,95 ; énergie algo 44,33 mAh/tél.) : seuls les 4 runs de `spray_wait_v2` sont à lancer, avec la même commande. À lancer **seulement quand aucun autre lancement lourd ne tourne sur la VM**.

- [ ] **Step 1: Sonde RSS à 2 000 téléphones (si H3 est retenue)**

La table de H3 peut atteindre 400 à 600 Mo par processus (v1 < 0,3 Go) : mesurer un run de `spray_wait_v2` avec `/usr/bin/time -v`, comme à la Task 6, step 1, avec `--adoption 0.5`. `workers = min(12, floor(36 Go / pic))` ; 4 suffisent.

- [ ] **Step 2: Lancer (4 runs, un tour, ~1 h 30)**

```bash
tmux new -d -s sw2v "python scripts/compare_algorithms.py --algorithms spray_wait_v2 \
  --seeds 42 1 2 3 --workers 4 \
  --size small --duration 3600 --adoption 0.5 --reply-probability 0.5 --followup-probability 0.3 \
  --gps-fix-failure 0.1 --random-charge --schedule --churn \
  --set 'ble.carry_loss_bins=((0.5,0.0),(0.35,5.0),(0.15,10.0))' 2>&1 | tee validation_spray_wait_v2.log"
```
(Si l'orchestrateur lance la validation des cinq v2 ensemble, ajouter `spray_wait_v2` à cette liste suffit.)

- [ ] **Step 3: Rapporter et archiver**

Critère commun à la mission : moyenne ± IC95 de `spray_wait_v2` et écart apparié avec `spray_wait`, graine par graine (graine 42 mise en avant), pour la livraison, les parts ≤ 2 min et ≤ 10 min, l'overhead et l'énergie algo. Garde-fous de validation : overhead ≤ 11,94, énergie algo ≤ 53,2 mAh/tél. La décision a été prise au réglage : si l'écart moyen de livraison est négatif, le résultat est rapporté « non confirmé en validation », **sans retoucher le code**. Commit dans tous les cas : `chore(archives): spray_wait_v2 validation (seeds 42 1 2 3, adoption 0.5)`, avec la conclusion (confirmé ou non) dans le corps.
