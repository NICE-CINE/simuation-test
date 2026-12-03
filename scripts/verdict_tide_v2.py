import argparse
import ast
import csv
import json
import os
import statistics
import sys
from collections import defaultdict

# Critere du 1er dec. 2026 (latence OU energie), plan docs/superpowers/plans/2026-11-30-tide-v2.md.
#   python scripts/verdict_tide_v2.py ablation <sweep_tide_v2.csv> [<confirmation.csv> ...] \
#       --baseline archives/2026-11-30_12-08-26_comparaison_small.csv
#   python scripts/verdict_tide_v2.py validation <v2.csv> archives/2026-11-30_17-59-16_comparaison_small.csv --retained L|E|LE

# ATTENTION : la ligne `defaults` des sweeps correspond ici a H2+H3+H4+H5, ce qui n'est vrai que pour les
# archives 2026-12-02_18-24-59 et 2026-12-02_22-24-02 (commit 5d14c7c, avant le retrait de H4 de tide_v2).
# Un nouveau sweep doit passer H4 en variante explicite ; le mode ablation s'arrete si le .json donne un autre commit.
ABLATION_COMMIT = "5d14c7c"

# idee -> (parametre, valeur v1, valeur v2)
IDEAS = {
    "H2": ("passive_dst_links_only", False, True),
    "H3": ("reinjection_schedule_s", (180.0, 360.0, 1200.0), (60.0, 120.0, 600.0)),
    "H4": ("max_syncs_per_minute", 5, None),
    "H5": ("dial_link_cap", None, 3),
}
ORDER = ("H2", "H3", "H4", "H5")
H4_ALT = 10
TUNING_SEEDS = (1, 2, 3, 4)
T95 = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571}
L_MIN_PTS, E_MAX_RATIO = 2.0, 0.90
DR_MIN_PTS, OVH_MAX, E_MAX = -0.2, 1.20, 1.20
# Orchestrator's rule (the criterion has no latency guard): an E-only pass that
# loses more than 2 points on the <=2 min share, or raises the p95 latency by
# more than 20 %, stops before the defaults change; the user decides.
LATENCY_ALERT_PTS, P95_ALERT_RATIO = -2.0, 1.20
LE2, LE10, E, DR, OVH = (
    "delivered_within_120s_ratio", "delivered_within_600s_ratio", "avg_algo_energy_consumed_mah",
    "delivery_ratio", "overhead",
)


def parse_variant(label):
    params = {}
    if label in ("", "defaults"):
        return params
    for item in filter(None, (p.strip() for p in label.split(";"))):
        key, _, value = item.partition("=")
        params[key.strip()] = ast.literal_eval(value.strip())
    return params


def config(kept, h4=None):
    values = {}
    for idea in ORDER:
        param, v1, v2 = IDEAS[idea]
        values[param] = (h4 if idea == "H4" else v2) if idea in kept else v1
    return tuple(values[IDEAS[i][0]] for i in ORDER)


def config_of_label(label):
    values = {IDEAS[i][0]: IDEAS[i][2] for i in ORDER}
    params = parse_variant(label)
    unknown = set(params) - set(values)
    if unknown:
        sys.exit(f"ARRET : parametre inconnu {unknown} dans la variante {label!r}")
    values.update(params)
    return tuple(values[IDEAS[i][0]] for i in ORDER)


def variant_string(kept, h4=None):
    items = []
    for idea in ORDER:
        param, v1, _ = IDEAS[idea]
        if idea not in kept:
            items.append(f"{param}={v1!r}")
        elif idea == "H4" and h4 is not None:
            items.append(f"{param}={h4!r}")
    return ";".join(items)


def name(kept, h4=None):
    if not kept:
        return "v1"
    return "+".join(i + ("@10" if i == "H4" and h4 is not None else "") for i in ORDER if i in kept)


def ci(values):
    if len(values) < 2:
        return 0.0
    return T95.get(len(values) - 1, 1.96) * statistics.stdev(values) / len(values) ** 0.5


class Table:
    def __init__(self, rows_by_key, seeds):
        self.rows, self.seeds = rows_by_key, seeds

    def has(self, key):
        return key in self.rows and all(s in self.rows[key] for s in self.seeds)

    def per_seed(self, key, k):
        return [float(self.rows[key][s][k]) for s in self.seeds]

    def mean(self, key, k):
        return statistics.mean(self.per_seed(key, k))

    def compare(self, a, b):
        d_le2 = [100 * (x - y) for x, y in zip(self.per_seed(a, LE2), self.per_seed(b, LE2))]
        e_a, e_b = self.per_seed(a, E), self.per_seed(b, E)
        e_ratio = statistics.mean(e_a) / statistics.mean(e_b)
        ok_l = statistics.mean(d_le2) > L_MIN_PTS and all(x > 0 for x in d_le2)
        ok_e = e_ratio < E_MAX_RATIO and all(x < y for x, y in zip(e_a, e_b))
        # Fraction of each threshold reached; used to pick the weakest idea.
        score = max(statistics.mean(d_le2) / L_MIN_PTS, (1 - e_ratio) / (1 - E_MAX_RATIO))
        p95_ratio = self.mean(a, "p95_latency_s") / self.mean(b, "p95_latency_s")
        return {"d_le2": d_le2, "e_ratio": e_ratio, "p95_ratio": p95_ratio, "e_down": [x < y for x, y in zip(e_a, e_b)],
                "L": ok_l, "E": ok_e, "score": score}

    def guards(self, a, ref):
        d_dr = 100 * (self.mean(a, DR) - self.mean(ref, DR))
        ovh = self.mean(a, OVH) / self.mean(ref, OVH)
        e = self.mean(a, E) / self.mean(ref, E)
        return {"d_dr": d_dr, "ovh": ovh, "e": e, "ok": d_dr >= DR_MIN_PTS and ovh <= OVH_MAX and e <= E_MAX}


def fmt_cmp(label, c, g=None):
    verdict = ("L" if c["L"] else "") + ("E" if c["E"] else "")
    line = (f"{label:28s} <=2min {statistics.mean(c['d_le2']):+6.2f} pts [{' '.join('%+.2f' % x for x in c['d_le2'])}]"
            f"  E x{c['e_ratio']:.3f} (baisse {sum(c['e_down'])}/{len(c['e_down'])})  -> {verdict or 'aucun critere'}")
    if g is not None:
        line += (f"  | garde-fous : livraison {g['d_dr']:+.2f} pt, ovh x{g['ovh']:.2f}, E x{g['e']:.2f}"
                 f" {'ok' if g['ok'] else 'ECHEC'}")
    return line


def latency_alert(c, stop=False):
    mean_d = statistics.mean(c["d_le2"])
    if c["E"] and not c["L"] and (mean_d < LATENCY_ALERT_PTS or c["p95_ratio"] > P95_ALERT_RATIO):
        print(f"ALERTE LATENCE : retenu sur E seulement, part <=2 min {mean_d:+.2f} pts (seuil {LATENCY_ALERT_PTS:+.1f}),"
              f" p95 x{c['p95_ratio']:.2f} (seuil x{P95_ALERT_RATIO:.2f}). ARRET avant le passage en defauts :"
              " rapporter a l'utilisateur, qui decide.")
        if stop:
            print("ARRET : rapporter a l'utilisateur")
            sys.exit(3)


def read_rows(path):
    with open(path) as f:
        return list(csv.DictReader(f))


def ablation(sweep_paths, baseline_path):
    by_key = defaultdict(dict)
    labels = {}
    for p in sweep_paths:
        with open(os.path.splitext(p)[0] + ".json") as f:
            commit = json.load(f)["git"]["commit"]
        if not commit.startswith(ABLATION_COMMIT):
            sys.exit(f"ARRET : {p} date du commit {commit[:7]}, la ligne defaults n'y vaut H2+H3+H4+H5 qu'a {ABLATION_COMMIT}")
    all_rows = [r for p in sweep_paths for r in read_rows(p)]
    if any(int(r["seed"]) == 42 for r in all_rows):
        sys.exit("ARRET : la graine 42 apparait dans le sweep, elle ne sert jamais au reglage")
    for r in all_rows:
        key = config_of_label(r["variant"])
        if key in labels and labels[key] != r["variant"]:
            sys.exit(f"ARRET : {labels[key]!r} et {r['variant']!r} donnent la meme config")
        labels[key] = r["variant"]
        by_key[key][int(r["seed"])] = r
    v1 = config(())
    if v1 not in by_key:
        sys.exit("ARRET : pas de ligne v1 dans le sweep")
    seeds = sorted(by_key[v1])
    if tuple(seeds) != TUNING_SEEDS:
        sys.exit(f"ARRET : graines {seeds}, le reglage se fait sur {TUNING_SEEDS}")
    t = Table(by_key, seeds)

    print("Controle de determinisme (ligne v1 du sweep contre la baseline tide) :")
    base = {int(r["seed"]): r for r in read_rows(baseline_path) if r["algorithm"] == "tide"}
    same = True
    missing = [s for s in seeds if s not in base]
    if missing:
        sys.exit(f"ARRET : la baseline n'a pas de ligne tide pour les graines {missing}")
    for s in seeds:
        for k in (DR, OVH, E, LE2, "messages_created"):
            if float(by_key[v1][s][k]) != float(base[s][k]):
                same = False
                print(f"  graine {s} : {k} {by_key[v1][s][k]} != {base[s][k]}")
    if not same:
        sys.exit("ARRET : la ligne v1 ne redonne pas la baseline, ne rien decider")
    print("  identique sur les graines", seeds)

    print("\nvariante | livraison | <=2 min | <=10 min | latence s | p95 s | ovh/v1 | E algo/v1 | connexions/E | min/run")
    for key, label in labels.items():
        if not t.has(key):
            print(f"{label or 'defaults'} | graines manquantes {sorted(set(seeds) - set(by_key[key]))}")
            continue
        conn = statistics.mean(float(by_key[key][s]["total_connection_energy_consumed_mah"])
                               / float(by_key[key][s]["total_algo_energy_consumed_mah"]) for s in seeds)
        wall = (f"{t.mean(key, 'wall_s') / 60:.0f}" if "wall_s" in by_key[key][seeds[0]] else "-")
        print(f"{label or 'defaults'} | {100 * t.mean(key, DR):.2f} +- {100 * ci(t.per_seed(key, DR)):.2f} | "
              f"{100 * t.mean(key, LE2):.1f} | {100 * t.mean(key, LE10):.1f} | {t.mean(key, 'avg_latency_s'):.0f} | "
              f"{t.mean(key, 'p95_latency_s'):.0f} | {t.mean(key, OVH) / t.mean(v1, OVH):.2f} | "
              f"{t.mean(key, E) / t.mean(v1, E):.3f} | {100 * conn:.1f} % | {wall}")

    print("\nChaque idee seule contre v1 (diagnostic, pas de decision) :")
    for idea in ORDER:
        key = config((idea,))
        if t.has(key):
            print(fmt_cmp(f"{idea} seule", t.compare(key, v1), t.guards(key, v1)))
    alt_alone = config(("H4",), H4_ALT)
    if t.has(alt_alone):
        print(fmt_cmp("H4@10 seule", t.compare(alt_alone, v1), t.guards(alt_alone, v1)))

    # H4's level: None unless it alone breaks a guard and 10 alone doesn't.
    h4 = None
    if t.has(config(("H4",))) and not t.guards(config(("H4",)), v1)["ok"] \
            and t.has(alt_alone) and t.guards(alt_alone, v1)["ok"]:
        h4 = H4_ALT
    print(f"\nNiveau de H4 : max_syncs_per_minute={h4!r}")

    kept = list(ORDER)
    while kept:
        current = config(kept, h4)
        needed = [variant_string(kept, h4)] if not t.has(current) else []
        for idea in kept:
            rest = [i for i in kept if i != idea]
            if not t.has(config(rest, h4)):
                needed.append(variant_string(rest, h4))
        if needed:
            print(f"\nCONFIRMATION NECESSAIRE pour juger {name(kept, h4)} : lancer ces variantes (graines 1 2 3 4) puis"
                  " relancer ce script avec les deux CSV (sweep puis confirmation) :")
            for v in needed:
                print(f'  --variant "{v}"')
            sys.exit(2)
        print(f"\nEnsemble {name(kept, h4)} : chaque idee par retrait")
        scores, failing = {}, []
        for idea in kept:
            c = t.compare(current, config([i for i in kept if i != idea], h4))
            print("  " + fmt_cmp(f"{idea} dans {name(kept, h4)}", c))
            scores[idea] = c["score"]
            if not (c["L"] or c["E"]):
                failing.append(idea)
        if failing:
            weakest = min(failing, key=lambda i: scores[i])
            kept.remove(weakest)
            print(f"  -> {weakest} rejetee (critere par retrait), on recommence sans elle")
            continue
        c, g = t.compare(current, v1), t.guards(current, v1)
        print("  " + fmt_cmp(f"{name(kept, h4)} contre v1", c, g))
        if (c["L"] or c["E"]) and g["ok"]:
            break
        if g["ok"]:
            weakest = min(kept, key=lambda i: scores[i])
            print(f"  -> l'ensemble ne passe pas le critere contre v1 : {weakest} rejetee (score le plus bas)")
        else:
            # Only the first broken guard (delivery, then overhead, then
            # energy) steers the removal; the loop re-checks the others.
            def fix(idea):
                rg = t.guards(config([i for i in kept if i != idea], h4), v1)
                if g["d_dr"] < DR_MIN_PTS:
                    return -rg["d_dr"]
                return rg["ovh"] if g["ovh"] > OVH_MAX else rg["e"]
            weakest = min(kept, key=fix)
            print(f"  -> garde-fou en echec : {weakest} rejetee (son retrait corrige le plus le garde-fou)")
        kept.remove(weakest)

    if not kept:
        print("\nAUCUNE IDEE RETENUE : Task 6, branche 'aucune idee retenue'.")
        return
    c = t.compare(config(kept, h4), v1)
    print(f"\nIDEES RETENUES : {name(kept, h4)} (critere {'L' if c['L'] else ''}{'E' if c['E'] else ''})")
    print(f"Rejetees : {[i for i in ORDER if i not in kept] or 'aucune'}")
    print(f'Variante de l\'ensemble retenu : "{variant_string(kept, h4)}"')
    latency_alert(c)


def validation(v2_path, base_path, retained):
    v2_rows = read_rows(v2_path)
    if "algorithm" in v2_rows[0]:
        v2 = {int(r["seed"]): r for r in v2_rows if r["algorithm"] == "tide_v2"}
    else:
        v2 = {int(r["seed"]): r for r in v2_rows if r["variant"] in ("", "defaults")}
    base = {int(r["seed"]): r for r in read_rows(base_path) if r["algorithm"] == "tide"}
    seeds = [s for s in (42, 1, 2, 3) if s in v2 and s in base]
    if 42 not in seeds:
        sys.exit(f"ARRET : graine 42 absente (graines communes : {seeds})")
    for s in seeds:
        if v2[s]["messages_created"] != base[s]["messages_created"]:
            sys.exit(f"ARRET : graine {s}, messages_created {v2[s]['messages_created']} != {base[s]['messages_created']}")
    t = Table({"v2": v2, "v1": base}, seeds)

    print(f"Graines {seeds} | v1 -> v2, moyenne +- IC95")
    for k, scale, unit in ((DR, 100, "%"), (LE2, 100, "%"), (LE10, 100, "%"), ("avg_latency_s", 1, "s"),
                           ("p95_latency_s", 1, "s"), (OVH, 1, ""), (E, 1, "mAh")):
        a, b = [scale * x for x in t.per_seed("v1", k)], [scale * x for x in t.per_seed("v2", k)]
        d = [y - x for x, y in zip(a, b)]
        print(f"  {k:30s} {statistics.mean(a):9.2f} +- {ci(a):6.2f} -> {statistics.mean(b):9.2f} +- {ci(b):6.2f} {unit:3s}"
              f" | ecart {statistics.mean(d):+8.2f} +- {ci(d):6.2f} [{' '.join('%+.2f' % x for x in d)}]")
    c, g = t.compare("v2", "v1"), t.guards("v2", "v1")
    print(fmt_cmp("v2 contre v1", c, g))
    print(f"Graine 42 seule : <=2 min {c['d_le2'][0]:+.2f} pts, E algo "
          f"{float(v2[42][E]) / float(base[42][E]):.3f} x v1, livraison {100 * (float(v2[42][DR]) - float(base[42][DR])):+.2f} pt")
    latency_alert(c, stop=True)
    full = ("L" in retained and c["L"]) or ("E" in retained and c["E"])
    sign = ("L" in retained and statistics.mean(c["d_le2"]) > 0) or ("E" in retained and c["e_ratio"] < 1)
    if not g["ok"]:
        print("NON CONFIRME (garde-fou)")
    elif full:
        print("CONFIRME (critere complet, graine par graine)")
    elif sign:
        print("CONFIRME EN SIGNE seulement (gain dans le bon sens, sous la marge ou pas sur chaque graine)")
    else:
        print("NON CONFIRME (pas de gain sur la metrique retenue)")


def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="mode", required=True)
    a = sub.add_parser("ablation")
    a.add_argument("sweep", nargs="+")
    a.add_argument("--baseline", required=True)
    v = sub.add_parser("validation")
    v.add_argument("v2")
    v.add_argument("baseline")
    v.add_argument("--retained", required=True, choices=("L", "E", "LE"))
    args = parser.parse_args()
    if args.mode == "ablation":
        ablation(args.sweep, args.baseline)
    else:
        validation(args.v2, args.baseline, args.retained)


if __name__ == "__main__":
    main()
