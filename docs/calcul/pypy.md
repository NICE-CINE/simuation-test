# Passage à PyPy

> Statut : décision du 16 déc. 2026, pour la campagne v2/v3. Chiffres mesurés sur un Mac (petits runs) ; à confirmer sur la VM avant la campagne (voir §5).

## 1. Pourquoi

Le simulateur est du Python pur : sa seule dépendance est SimPy, sans NumPy. Chaque run tourne sur **un seul cœur** ; ajouter des cœurs ne fait que lancer plus de runs en même temps, et un GPU n'aide pas, car le temps passe dans des décisions au cas par cas, pas dans des calculs sur des tableaux.

[PyPy](https://pypy.org) est un autre interpréteur Python. Il exécute **le même code**, toujours sur le CPU, mais compile à la volée les boucles chaudes en code machine. C'est le seul moyen d'accélérer un run sans réécrire le simulateur ni changer de machine.

## 2. Ce qui a été mesuré

Même commande pour les deux interpréteurs (1 000 personnes, `--mobility group`, 900 s mesurées, 300 s de warm-up, 300 s de cooldown, graine 1, mêmes options que la campagne medium du 3 déc. : réponses 0,5, followups 0,3, échec GPS 0,1, charge aléatoire, programme, churn, adoption 0,5, pertes de port).

| Run | CPython 3.9 | PyPy 8.0 (Python 3.11) | Gain |
|---|---|---|---|
| `tide_v3` | 27,1 s, 41 Mo | 11,3 s, 138 Mo | ×2,4 |
| `gossip_a_v3` | 33,1 s, 58 Mo | 12,4 s, 144 Mo | ×2,7 |

- **Mémoire** : environ +100 Mo par run, surtout le coût fixe de PyPy. Ce que ça donne sur un run de plusieurs Go (gossip_a en medium : 4 à 4,5 Go en CPython) n'est pas mesuré.
- **Gain à grande échelle** : non mesuré. Sur un run de plusieurs jours, la part du démarrage disparaît ; le gain peut être un peu meilleur ou du même ordre.
- **Tests** : la suite complète passe sous PyPy, et la CI la lance maintenant aussi sous `pypy3.11`.
- `scripts/compare_algorithms.py` et les sweeps marchent sous PyPy, pool de processus inclus.

## 3. Ce qui change dans les résultats

**Pour une même graine, PyPy ne donne pas le même run que CPython.** Le trafic est identique (mêmes 125 messages créés), puis les runs divergent :

| Run | CPython : livrés | PyPy : livrés |
|---|---|---|
| `tide_v3` | 73,6 % | 61,6 % |
| `gossip_a_v3` | 84,8 % | 76,8 % |

Chaque interpréteur reste **déterministe** : deux lancements PyPy redonnent le même rapport, et CPython aussi, même avec un autre `PYTHONHASHSEED`. La différence vient donc de l'interpréteur, pas du hasard. Cause la plus probable, non localisée : un parcours de `set` d'entiers quelque part, car PyPy ne range pas ses `set` dans le même ordre que CPython. Aucun des deux n'est « faux » : ce sont deux tirages différents, et l'écart sur un si petit run montre surtout la variance d'une seule graine.

Conséquences :

- **Ne jamais comparer une archive PyPy à une archive CPython.** Chaque `.json` d'archive porte maintenant un champ `"python": {"implementation": "PyPy" | "CPython", "version": ...}` ; les archives d'avant ce changement sont toutes CPython.
- Une campagne PyPy relance **aussi** les versions de référence (v1/v2) sous PyPy. Pour la campagne v2/v3, c'était déjà nécessaire : l'archive medium du 3 déc. n'a pas la colonne « ≤ 3 min ».
- Les chiffres de `docs/resultats/` restent valables : ils comparent des runs CPython entre eux.

## 4. Installer et lancer

Avec [uv](https://docs.astral.sh/uv/) (il télécharge PyPy lui-même, sans droits administrateur) :

```bash
uv venv --python pypy3.11 .venv-pypy
uv pip install --python .venv-pypy/bin/python -e ".[dev]"

.venv-pypy/bin/python -m pytest -q          # vérifier
.venv-pypy/bin/python scripts/compare_algorithms.py --size medium --seeds 1 2 3 --workers 9 ...
```

Sur la VM, si `uv` n'y est pas : `pip install --user uv` (ou `curl -LsSf https://astral.sh/uv/install.sh | sh`), puis les mêmes commandes dans `~/simuation-test`. `.venv-pypy/` est ignoré par git. Le `.venv` CPython reste en place : rien n'empêche de relancer une ancienne campagne à l'identique.

## 5. À faire avant la campagne

1. Sur la VM, lancer **un** run gossip_a medium sous PyPy pendant environ 1 h avec `~/tools/measure.py` : son rythme donne le vrai gain, et sa mémoire le nombre de workers possible (44 Go ÷ mémoire d'un run). Si PyPy prend nettement plus de mémoire que les 4 à 4,5 Go de CPython, baisser `--workers`.
2. Ajouter `--worker-memory-gb` aux commandes : un run qui dépasse échoue seul, au lieu de faire manquer de mémoire toute la VM.
3. Lancer v2 **et** v3 sous PyPy, dans la même campagne.

## 6. Ce que PyPy ne change pas

- gossip_a en large reste hors budget : à ×2,5, un run passe de plusieurs mois à plusieurs semaines.
- Le besoin de RAM de la campagne medium (environ 55 Go pour 12 runs gossip_a d'un coup) reste à confirmer sous PyPy (point 1 du §5).
