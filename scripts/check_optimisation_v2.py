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

print("\n=================== VAGUE 2 (gossip_a, tide, horizon)")
SW_H = A + "2026-12-02_14-29-42_sweep_horizon_v2.csv"
SW_T = A + "2026-12-02_18-24-59_sweep_tide_v2.csv"
SW_T2 = A + "2026-12-02_22-24-02_sweep_tide_v2.csv"
SW_G = A + "2026-12-02_20-26-50_sweep_gossip_a_v2.csv"
VAL_H = A + "2026-12-02_23-50-32_comparaison_small.csv"
VAL_T = A + "2026-12-03_09-04-24_comparaison_small.csv"
VAL_G = A + "2026-12-02_22-56-29_comparaison_small.csv"
M2 = M + ["p95_latency_s"]


def pct(m):
    return 100 if "ratio" in m else 1


def mean_ci(runs, seeds, m):
    xs = [pct(m) * f(runs[g], m) for g in seeds]
    return ci(xs) if len(xs) > 1 else (xs[0], None)


def pm(x, d):
    return f"{x[0]:.{d}f}" + (f" ± {x[1]:.{d}f}" if x[1] is not None else "")


def row(runs, seeds):
    c = {m: mean_ci(runs, seeds, m) for m in M2}
    return (f"{pm(c['delivery_ratio'], 2)} | {pm(c['delivered_within_120s_ratio'], 1)} | {pm(c['delivered_within_600s_ratio'], 1)}"
            f" | {pm(c['avg_latency_s'], 0)} | {pm(c['p95_latency_s'], 0)} | {pm(c['overhead'], 2)}"
            f" | {pm(c['avg_algo_energy_consumed_mah'], 2)}")


def dif(ref, new, seeds):
    d2 = [100 * (f(new[g], "delivered_within_120s_ratio") - f(ref[g], "delivered_within_120s_ratio")) for g in seeds]
    de = [f(new[g], "avg_algo_energy_consumed_mah") / f(ref[g], "avg_algo_energy_consumed_mah") for g in seeds]
    mn = lambda r, k: st.mean(f(r[g], k) for g in seeds)
    dl = 100 * (mn(new, "delivery_ratio") - mn(ref, "delivery_ratio"))
    r = lambda k: mn(new, k) / mn(ref, k)
    return (f"liv {dl:+.2f} | 2min {st.mean(d2):+.2f} ({' / '.join(f'{x:+.2f}' for x in d2)}) | ovh x{r('overhead'):.2f}"
            f" | Ealgo x{r('avg_algo_energy_consumed_mah'):.2f} (baisse {sum(x < 1 for x in de)}/{len(seeds)})"
            f" | p95 x{r('p95_latency_s'):.2f}")


def table(sw, labels, ref, seeds=TUNE):
    print("| Variante | Livraison | ≤ 2 min | ≤ 10 min | Latence | p95 | Overhead | Énergie algo |")
    for lab, v in labels.items():
        print(f"| {lab} | {row(sw[v], seeds)} |")
    for lab, v in labels.items():
        if v != ref:
            print(f"   vs v1 {lab:30s} {dif(sw[ref], sw[v], seeds)}")



def mtable(name, sw, labels, ref, decisions, seeds=TUNE):
    print(f"<<<{name}")
    print("| Variante | Livraison | ≤ 2 min | Écart ≤ 2 min (par graine) | ≤ 10 min | Latence | p95 | Overhead | Énergie algo | Décision |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    for lab, v in labels.items():
        c = {m: mean_ci(sw[v], seeds, m) for m in M2}
        if v == ref:
            ec, ro, re = "—", "", ""
        else:
            d2 = [100 * (f(sw[v][g], "delivered_within_120s_ratio") - f(sw[ref][g], "delivered_within_120s_ratio")) for g in seeds]
            ec = f"{st.mean(d2):+.2f} ({' / '.join(f'{x:+.2f}' for x in d2)})"
            ro = f" (×{st.mean(f(sw[v][g], 'overhead') for g in seeds) / st.mean(f(sw[ref][g], 'overhead') for g in seeds):.2f})"
            re = f" (×{st.mean(f(sw[v][g], 'avg_algo_energy_consumed_mah') for g in seeds) / st.mean(f(sw[ref][g], 'avg_algo_energy_consumed_mah') for g in seeds):.2f})"
        print(f"| {lab} | {pm(c['delivery_ratio'], 2)} | {pm(c['delivered_within_120s_ratio'], 1)} | {ec} | {pm(c['delivered_within_600s_ratio'], 1)}"
              f" | {pm(c['avg_latency_s'], 0)} | {pm(c['p95_latency_s'], 0)} | {pm(c['overhead'], 2)}{ro} | {pm(c['avg_algo_energy_consumed_mah'], 2)}{re} | {decisions.get(lab, '')} |")
    print(">>>")


def hours(sw):
    return sum(float(r["wall_s"]) for v in sw.values() for r in v.values()) / 3600


print("\n--- gossip_a (ablation, réglage)")
sg = rows(SW_G, "variant")
GV1 = 'reserved_dst_slots=0;link_choice="nearest"'
GL = {"v1": GV1, "B4=1 (gossip_a_v2)": 'reserved_dst_slots=1;link_choice="nearest"',
      "B4=3": 'link_choice="nearest"', "B1": "reserved_dst_slots=0",
      "B4=1 + B1": "reserved_dst_slots=1", "B4=3 + B1 (gossip_a_v2_eco)": "defaults"}
print("v1 == baseline gossip_a réglage :", same(sg[GV1], bt["gossip_a"], TUNE))
table(sg, GL, GV1)
mtable("gossip", sg, GL, GV1, {"B4=1 (gossip_a_v2)": "passe L : `gossip_a_v2`", "B4=3": "passe E, ALERTE LATENCE",
       "B1": "aucun gain", "B4=1 + B1": "B1 ajoutée à B4=1 : +0,60 point, échec",
       "B4=3 + B1 (gossip_a_v2_eco)": "passe E : `gossip_a_v2_eco`"})
print("   retrait de B1 dans eco (eco contre B4=3):", dif(sg['link_choice="nearest"'], sg["defaults"], TUNE))
print("   eco contre gossip_a_v2:", dif(sg['reserved_dst_slots=1;link_choice="nearest"'], sg["defaults"], TUNE))
print("   wall_s ablation gossip : somme {:.1f} h".format(hours(sg)))

print("\n--- tide (ablation + confirmation, réglage)")
st1 = rows(SW_T, "variant")
st2 = rows(SW_T2, "variant")
st_all = dict(st1)
st_all.update(st2)
R, T3, MS, DC = "reinjection_schedule_s=(180.0, 360.0, 1200.0)", "passive_dst_links_only=False", "max_syncs_per_minute=5", "dial_link_cap=None"
TV1 = f"{T3};{R};{MS};{DC}"
TL = {"v1": TV1, "H2 seule": f"{R};{MS};{DC}", "H3 seule": f"{T3};{MS};{DC}",
      "H4 seule": f"{T3};{R};{DC}", "H5 seule": f"{T3};{R};{MS}",
      "H4 (10/min) seule": f"{T3};{R};max_syncs_per_minute=10;{DC}",
      "H2+H3+H4+H5": "defaults", "**H2+H3+H5 (retenue)**": MS,
      "H3+H5 (sans H2)": f"{T3};{MS}", "H2+H5 (sans H3)": f"{R};{MS}", "H2+H3 (sans H5)": f"{MS};{DC}",
      "H3+H4+H5 (sans H2)": T3, "H2+H4+H5 (sans H3)": R, "H2+H3+H5 + H4 à 10": "max_syncs_per_minute=10",
      "H2+H3+H4 (sans H5)": DC}
print("v1 == baseline tide réglage :", same(st_all[TV1], bt["tide"], TUNE))
table(st_all, TL, TV1)
mtable("tide", st_all, TL, TV1, {"H2 seule": "aucun critère", "H3 seule": "aucun critère", "H4 seule": "aucun critère",
       "H5 seule": "passe E", "H4 (10/min) seule": "aucun critère", "H2+H3+H4+H5": "H4 rejetée par retrait",
       "**H2+H3+H5 (retenue)**": "**retenue (E)**"})
for lab in ("H3+H5 (sans H2)", "H2+H5 (sans H3)", "H2+H3 (sans H5)"):
    print("   retrait", lab, ":", dif(st_all[TL[lab]], st_all[MS], TUNE))
for lab, v in (("H2", T3), ("H3", R), ("H4", MS), ("H5", DC)):
    print("   retrait dans H2+H3+H4+H5 de", lab, ":", dif(st_all[v], st_all["defaults"], TUNE))
print("   wall_s tide : ablation {:.1f} h, confirmation {:.1f} h".format(hours(st1), hours(st2)))

print("\n--- horizon (ablation, réglage)")
sh = rows(SW_H, "variant")
HU, HA, HF = "useful_links_only=True", "announce_load_share=0.1", "fair_truncation=True"
HL = {"v1": "defaults", "**H6 `useful_links_only`**": HU, "H2 `announce_load_share`": HA,
      "H3 `fair_truncation`": HF, "H6 + H3": f"{HF};{HU}", "H6 + H2": f"{HA};{HU}", "H2 + H3": f"{HA};{HF}",
      "H6 + H2 + H3": f"{HA};{HF};{HU}"}
print("v1 == baseline horizon réglage :", same(sh["defaults"], bt["horizon"], TUNE))
table(sh, HL, "defaults")
mtable("horizon", sh, HL, "defaults", {"**H6 `useful_links_only`**": "**retenue (L+E)**", "H2 `announce_load_share`": "rejetée (garde-fou livraison)",
       "H3 `fair_truncation`": "rejetée (garde-fou livraison)", "H6 + H3": "H3 non retenue", "H6 + H2": "H2 non retenue",
       "H2 + H3": "rejetées", "H6 + H2 + H3": "H2 et H3 non retenues"})
for lab, v in (("H6", HL["H2 + H3"]), ("H2", HL["H6 + H3"]), ("H3", HL["H6 + H2"])):
    print("   retrait dans H6+H2+H3 de", lab, ":", dif(sh[v], sh[HL["H6 + H2 + H3"]], TUNE))
print("   wall_s ablation horizon : somme {:.1f} h".format(hours(sh)))

print("\n--- validation vague 2")
vh = rows(VAL_H, "algorithm")["horizon_v2"]
vt = rows(VAL_T, "algorithm")["tide_v2"]
vg = rows(VAL_G, "algorithm")
VALS = {"dasfv_v2": (bv["dasfv"], vd, VAL), "spray_wait_v2": (bv["spray_wait"], vs, VAL),
        "gossip_a_v2": (vg["gossip_a"], vg["gossip_a_v2"], [42]),
        "gossip_a_v2_eco": (vg["gossip_a"], vg["gossip_a_v2_eco"], [42]),
        "tide_v2": (bv["tide"], vt, VAL), "horizon_v2": (bv["horizon"], vh, VAL)}
for name, (v1, v2, seeds) in VALS.items():
    print(f"| {name} | v1 | {row(v1, seeds)} |")
    print(f"| {name} | v2 | {row(v2, seeds)} |")
    print("   écart", dif(v1, v2, seeds))
    print("   messages créés identiques :", all(v1[g]["messages_created"] == v2[g]["messages_created"] for g in seeds))
    for m in M2[:3] + ["avg_latency_s", "p95_latency_s", "overhead", "avg_algo_energy_consumed_mah"]:
        d = [pct(m) * (f(v2[g], m) - f(v1[g], m)) for g in seeds]
        print(f"     écart {m}: {st.mean(d):+.2f}" + (f"±{ci(d)[1]:.2f}" if len(d) > 1 else "") + f" [{' '.join(f'{x:+.2f}' for x in d)}]")

print("\n--- données des graphiques (validation ; gossip : graine 42, scénario de réglage)")
for k, i in (("≤ 2 min, %", "delivered_within_120s_ratio"), ("énergie algo, mAh/tél.", "avg_algo_energy_consumed_mah")):
    print(k)
    for name, (v1, v2, seeds) in VALS.items():
        print(f"  {name:16s} v1 {mean_ci(v1, seeds, i)[0]:.1f}  v2 {mean_ci(v2, seeds, i)[0]:.1f}")

print("\n--- temps VM vague 2 (horodatages des archives)")
SPANS = [("ablation horizon", 14, 29, 18, 24), ("ablation tide", 18, 24, 20, 26), ("ablation gossip_a", 20, 26, 22, 24),
         ("confirmation tide", 22, 24, 22, 56), ("validation gossip_a", 22, 56, 23, 50),
         ("validation horizon", 23, 50, 28, 3), ("validation tide", 9, 4, 10, 13)]
tot = 0
for n, h1, m1, h2, m2 in SPANS:
    d = (h2 * 60 + m2) - (h1 * 60 + m1)
    tot += d
    print(f"  {n:20s} {d // 60} h {d % 60:02d}")
print(f"  total {tot // 60} h {tot % 60:02d}")

print("\n--- arbres propres des archives de la vague 2")
for p in (SW_H, SW_T, SW_T2, SW_G, VAL_H, VAL_T, VAL_G):
    j = json.load(open(p[:-4] + ".json"))
    c = j["config"]
    print(p.split("/")[-1], j["git"]["commit"][:7], "dirty", j["git"]["dirty"], "adoption", c.get("adoption_fraction"),
          "warmup", c.get("warmup_s"), "cooldown", c.get("cooldown_s"), "dur", c.get("duration_s"), "carry", c["ble"].get("carry_loss_bins"))

print("\n=== Arbres propres des archives")
for p in (BASE_TUNE, BASE_VAL, SW_DASFV, SW_SPRAY, VAL_DASFV, VAL_SPRAY):
    j = json.load(open(p[:-4] + ".json"))
    c = j["config"]
    print(p.split("/")[-1], j["git"]["commit"][:7], "dirty", j["git"]["dirty"], "adoption", c.get("adoption_fraction"),
          "warmup", c.get("warmup_s"), "cooldown", c.get("cooldown_s"), "dur", c.get("duration_s"),
          "n", c.get("num_festivaliers"), "workers", j["cli"].get("workers"), "carry", c["ble"].get("carry_loss_bins"))
sys.exit(0)
