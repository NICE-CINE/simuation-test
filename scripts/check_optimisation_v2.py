import csv
import json
import os
import statistics as st
import sys

A = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "archives", "")
T = {4: 3.182}  # Student 97.5 %, n-1 = 3
BASE_TUNE = A + "2026-11-30_12-08-26_comparaison_small.csv"
BASE_VAL = A + "2026-11-30_17-59-16_comparaison_small.csv"
SW_DASFV = A + "2026-12-01_12-11-10_sweep_dasfv_v2.csv"
SW_SPRAY = A + "2026-12-01_13-50-43_sweep_spray_wait_v2.csv"
VAL_DASFV = A + "2026-12-01_15-17-15_sweep_dasfv_v2.csv"
VAL_SPRAY = A + "2026-12-01_16-30-50_comparaison_small.csv"
M = ["delivery_ratio", "delivered_within_120s_ratio", "delivered_within_600s_ratio",
     "avg_latency_s", "overhead", "avg_algo_energy_consumed_mah", "avg_hops"]


def rows(path, key):
    out = {}
    for r in csv.DictReader(open(path)):
        out.setdefault(r[key], {})[int(r["seed"])] = r
    return out


def ci(xs):
    n = len(xs)
    return st.mean(xs), T[n] * st.stdev(xs) / n ** 0.5


def f(r, m):
    return float(r[m])


def summary(runs, seeds):
    s = {}
    for m in M:
        xs = [f(runs[g], m) for g in seeds]
        k = 100 if "ratio" in m else 1
        s[m] = tuple(v * k for v in ci(xs))
    return s


def fmt(s):
    d = s["delivery_ratio"]
    return (f"livr {d[0]:.2f}±{d[1]:.2f} | 2min {s['delivered_within_120s_ratio'][0]:.1f}±{s['delivered_within_120s_ratio'][1]:.1f}"
            f" | 10min {s['delivered_within_600s_ratio'][0]:.1f}±{s['delivered_within_600s_ratio'][1]:.1f}"
            f" | lat {s['avg_latency_s'][0]:.0f}±{s['avg_latency_s'][1]:.0f} | ovh {s['overhead'][0]:.2f}±{s['overhead'][1]:.2f}"
            f" | Ealgo {s['avg_algo_energy_consumed_mah'][0]:.2f}±{s['avg_algo_energy_consumed_mah'][1]:.2f}"
            f" | sauts {s['avg_hops'][0]:.2f}")


def compare(ref, new, seeds, label):
    d = [100 * (f(new[g], "delivery_ratio") - f(ref[g], "delivery_ratio")) for g in seeds]
    m, h = ci(d)
    ratio = {k: st.mean(f(new[g], k) for g in seeds) / st.mean(f(ref[g], k) for g in seeds)
             for k in ("overhead", "avg_algo_energy_consumed_mah")}
    gain_ok = m > 1 and all(x > 0 for x in d)
    guard_ok = ratio["overhead"] <= 1.2 and ratio["avg_algo_energy_consumed_mah"] <= 1.2
    print(f"  {label:28s} d={m:+.2f}±{h:.2f} [{' '.join(f'{x:+.2f}' for x in d)}]"
          f" ovh x{ratio['overhead']:.2f} Ealgo x{ratio['avg_algo_energy_consumed_mah']:.2f}"
          f" gain={'OK' if gain_ok else 'no'} guard={'OK' if guard_ok else 'no'}")
    return d


def same(a, b, seeds):
    keys = [k for k in a[seeds[0]] if k in b[seeds[0]] and k not in ("algorithm", "variant", "wall_s", "beacons")]
    return all(a[g][k] == b[g][k] for g in seeds for k in keys)


TUNE = [1, 2, 3, 4]
VAL = [42, 1, 2, 3]

print("=== Baseline v1 réglage (adoption 0,25, graines 1-4)")
bt = rows(BASE_TUNE, "algorithm")
for algo, r in bt.items():
    print(f"{algo:11s}", fmt(summary(r, TUNE)))
    dr = [100 * f(r[g], "delivery_ratio") for g in TUNE]
    print("   par graine", " ".join(f"{x:.2f}" for x in dr), "plafond", " ".join(f"{100 - x:.2f}" for x in dr),
          f"moy {100 - st.mean(dr):.2f} min {min(100 - x for x in dr):.2f}")
print("messages créés réglage", [bt["dasfv"][g]["messages_created"] for g in TUNE])

print("\n=== Baseline v1 validation (adoption 0,5, graines 42 1 2 3)")
bv = rows(BASE_VAL, "algorithm")
for algo, r in bv.items():
    print(f"{algo:11s}", fmt(summary(r, VAL)))
    print("   par graine", " ".join(f"{g}:{100 * f(r[g], 'delivery_ratio'):.2f}" for g in VAL))
print("messages créés validation", [bv["dasfv"][g]["messages_created"] for g in VAL])

print("\n=== Sweep dasfv_v2 (commit 943dc28 : défauts = H1+H2k4+H3)")
DL = {
    "V1": "hold_when_destination_seen=False;reinjection_schedule_s=None;k_min=2",
    "H1": "reinjection_schedule_s=None;k_min=2",
    "H2k4": "hold_when_destination_seen=False;reinjection_schedule_s=None",
    "H2k8": "hold_when_destination_seen=False;reinjection_schedule_s=None;k_min=8",
    "H3": "hold_when_destination_seen=False;k_min=2",
    "H1+H2k4 (C)": "reinjection_schedule_s=None",
    "H1+H3": "k_min=2",
    "H2k4+H3": "hold_when_destination_seen=False",
    "ALL": "defaults",
}
sd = rows(SW_DASFV, "variant")
print("V1 == baseline dasfv réglage :", same(sd[DL["V1"]], bt["dasfv"], TUNE))
for lab, v in DL.items():
    print(f"{lab:12s}", fmt(summary(sd[v], TUNE)))
for lab, v in DL.items():
    if lab != "V1":
        compare(sd[DL["V1"]], sd[v], TUNE, lab + " vs V1")
compare(sd[DL["H2k4"]], sd[DL["H1+H2k4 (C)"]], TUNE, "C vs C-H1 (H2k4)")
compare(sd[DL["H1"]], sd[DL["H1+H2k4 (C)"]], TUNE, "C vs C-H2 (H1)")
print("wall_s dasfv sweep : somme {:.0f} s, moy {:.0f}, max {:.0f}".format(
    *(lambda w: (sum(w), st.mean(w), max(w)))([float(r["wall_s"]) for v in sd.values() for r in v.values()])))

print("\n=== Sweep spray_wait_v2 (commit efd46c4 : défauts = H1+H2+H3@60)")
SL = {
    "V1": "useful_links_only=False;delivery_acks=False;focus_min_gain_s=None",
    "H1": "useful_links_only=True;delivery_acks=False;focus_min_gain_s=None",
    "H2": "useful_links_only=False;delivery_acks=True;focus_min_gain_s=None",
    "H3": "useful_links_only=False;delivery_acks=False;focus_min_gain_s=60.0",
    "H1+H2": "focus_min_gain_s=None",
    "H1+H3": "delivery_acks=False",
    "H2+H3": "useful_links_only=False",
    "ALL": "defaults",
    "ALL (H3 300 s)": "focus_min_gain_s=300.0",
}
ss = rows(SW_SPRAY, "variant")
print("V1 == baseline spray_wait réglage :", same(ss[SL["V1"]], bt["spray_wait"], TUNE))
for lab, v in SL.items():
    print(f"{lab:15s}", fmt(summary(ss[v], TUNE)))
for lab, v in SL.items():
    if lab != "V1":
        compare(ss[SL["V1"]], ss[v], TUNE, lab + " vs V1")
print(" retraits :")
compare(ss[SL["H1+H3"]], ss[SL["ALL"]], TUNE, "H2 dans ALL")
compare(ss[SL["H2+H3"]], ss[SL["ALL"]], TUNE, "H1 dans ALL")
compare(ss[SL["H1+H2"]], ss[SL["ALL"]], TUNE, "H3 dans ALL")
compare(ss[SL["H3"]], ss[SL["H1+H3"]], TUNE, "H1 dans H1+H3")
compare(ss[SL["H1"]], ss[SL["H1+H3"]], TUNE, "H3 dans H1+H3")
print(" H2 seule, énergie algo vs V1 :")
compare(ss[SL["V1"]], ss[SL["H2"]], TUNE, "H2 seule")
compare(ss[SL["H1"]], ss[SL["H1+H2"]], TUNE, "H2 ajoutée à H1")
print("wall_s spray sweep : somme {:.0f} s, moy {:.0f}, max {:.0f}".format(
    *(lambda w: (sum(w), st.mean(w), max(w)))([float(r["wall_s"]) for v in ss.values() for r in v.values()])))

print("\n=== Validation v2 contre v1 (adoption 0,5, graines 42 1 2 3)")
vd = rows(VAL_DASFV, "variant")["defaults"]
vs = rows(VAL_SPRAY, "algorithm")["spray_wait_v2"]
for name, v1, v2 in (("dasfv", bv["dasfv"], vd), ("spray_wait", bv["spray_wait"], vs)):
    print(name, "v1", fmt(summary(v1, VAL)))
    print(name, "v2", fmt(summary(v2, VAL)))
    print("   v2 par graine", " ".join(f"{g}:{100 * f(v2[g], 'delivery_ratio'):.2f}" for g in VAL))
    compare(v1, v2, VAL, name + " v2 vs v1")
    for m in M[1:]:
        k = 100 if "ratio" in m else 1
        d = [k * (f(v2[g], m) - f(v1[g], m)) for g in VAL]
        print(f"     écart {m}: {ci(d)[0]:+.2f}±{ci(d)[1]:.2f} [{' '.join(f'{x:+.2f}' for x in d)}]")
    print("   messages créés identiques :", all(v1[g]["messages_created"] == v2[g]["messages_created"] for g in VAL))
print("wall_s validation dasfv_v2 : {}".format([round(float(vd[g]["wall_s"])) for g in VAL]))

for algo in ("tide", "horizon"):
    cap = [100 - 100 * f(bv[algo][g], "delivery_ratio") for g in VAL]
    print(f"plafond validation {algo}: moy {st.mean(cap):.2f} min {min(cap):.2f}")
c = 100 * st.mean(f(sd[DL["H1+H2k4 (C)"]][g], "delivery_ratio") for g in TUNE)
for lab in ("H1+H3", "ALL"):
    print(f"{lab} au-dessus de dasfv_v2 (réglage): {100 * st.mean(f(sd[DL[lab]][g], 'delivery_ratio') for g in TUNE) - c:+.2f}")
print("Ealgo v1/v2 spray validation: x{:.2f}".format(
    st.mean(f(bv["spray_wait"][g], "avg_algo_energy_consumed_mah") for g in VAL)
    / st.mean(f(vs[g], "avg_algo_energy_consumed_mah") for g in VAL)))

print("\n=== Arbres propres des archives")
for p in (BASE_TUNE, BASE_VAL, SW_DASFV, SW_SPRAY, VAL_DASFV, VAL_SPRAY):
    j = json.load(open(p[:-4] + ".json"))
    c = j["config"]
    print(p.split("/")[-1], j["git"]["commit"][:7], "dirty", j["git"]["dirty"], "adoption", c.get("adoption_fraction"),
          "warmup", c.get("warmup_s"), "cooldown", c.get("cooldown_s"), "dur", c.get("duration_s"),
          "n", c.get("num_festivaliers"), "workers", j["cli"].get("workers"), "carry", c["ble"].get("carry_loss_bins"))
sys.exit(0)
