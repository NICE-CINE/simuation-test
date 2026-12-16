from __future__ import annotations
import argparse
import csv
import math
import multiprocessing
import shutil
import statistics
import sys
import time
from concurrent.futures import FIRST_COMPLETED, Future, ProcessPoolExecutor, wait
from pathlib import Path
from typing import Any, Callable, Dict, List, MutableMapping, Optional, Sequence, Tuple
from festival_ble_sim.archive import DEFAULT_ARCHIVE_DIR, archive_stem, write_params
from festival_ble_sim.config import BeaconConfig, GpsConfig, SimulationConfig, TrafficConfig
from festival_ble_sim.metrics import SimulationReport
from festival_ble_sim.overrides import add_override_arguments, apply_cli_overrides, collect_overrides, override_paths
from festival_ble_sim.presets import MOBILITY_MODELS, mobility_factory
from festival_ble_sim.presets import (
    DEFAULT_WARMUP_S, SITE_PRESETS, WARMUP_HELP, add_random_charge_argument, add_schedule_argument,
    add_social_arguments, build_site, energy_config, resolve_cli_args, social_config, with_schedule,
)
from festival_ble_sim.progress import MINI_BAR_WIDTH, format_duration, render_bar
from festival_ble_sim.routing.registry import ROUTING_NAMES, build_routing
from festival_ble_sim.simulation import run_simulation

ALGORITHMS = ROUTING_NAMES

REPORT_FIELDS = [
    "messages_created",
    "delivery_ratio",
    "avg_latency_s",
    "p95_latency_s",
    "delivered_within_120s_ratio",
    "delivered_within_180s_ratio",
    "delivered_within_600s_ratio",
    "avg_hops",
    "overhead",
    "overhead_bytes",
    "retransmitted_bytes",
    "total_energy_consumed_mah",
    "total_mesh_energy_consumed_mah",
    "total_algo_energy_consumed_mah",
    "avg_algo_energy_consumed_mah",
    "total_connection_energy_consumed_mah",
    "buffer_eviction_count",
    "packet_loss_count",
    "backhaul_transmissions",
    "replies_created",
    "reply_delivery_ratio",
]

HEADERS = ["algorithm", "beacons", "seed"] + REPORT_FIELDS
SUMMARY_HEADERS = ["algorithm", "beacons", "runs"] + [
    name for field in REPORT_FIELDS for name in (field, f"{field}_ci95")
]
# Two-sided 95 % Student t quantiles by degrees of freedom; a missing df
# takes the next lower one (wider interval), 1.96 past 30.
_T95 = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447, 7: 2.365, 8: 2.306, 9: 2.262,
        10: 2.228, 15: 2.131, 20: 2.086, 25: 2.060, 30: 2.042}

STATUS_REFRESH_S = 0.5


def run_label(algo_name: str, beacon_count: int, seed: int) -> str:
    return f"{algo_name} ({'avec' if beacon_count > 0 else 'sans'} bornes) s={seed}"


def render_status(
    running: List[str],
    progress: MutableMapping[str, float],
    done_count: int,
    total_runs: int,
    wall_elapsed: float,
) -> str:
    parts = []
    for label in running:
        fraction = progress.get(label, 0.0)
        parts.append(f"{label} {render_bar(fraction, MINI_BAR_WIDTH)} {fraction * 100:3.0f}%")
    line = f"{done_count}/{total_runs} terminés | {format_duration(wall_elapsed)} | " + " | ".join(parts)
    width = shutil.get_terminal_size((120, 20)).columns - 1
    return "\r" + line[:width].ljust(width)


def append_csv_row(row: dict, path: str, write_header: bool, headers: Optional[List[str]] = None) -> None:
    headers = headers or HEADERS
    with open(path, "w" if write_header else "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=headers)
        if write_header:
            writer.writeheader()
        writer.writerow(row)


def build_config(
    beacon_count: int,
    seed: int,
    duration_s: float,
    num_festivaliers: int,
    mobility: str = "random_waypoint",
    reply_probability: float = 0.0,
    followup_probability: float = 0.0,
    gps_fix_failure: float = 0.0,
    size: Optional[str] = None,
    cooldown_s: Optional[float] = None,
    random_charge: bool = False,
    warmup_s: Optional[float] = None,
    no_outside_friends: bool = False,
    no_lost_messages: bool = False,
    schedule: bool = False,
    overrides: Sequence[str] = (),
) -> SimulationConfig:
    num_festivaliers, area, mobility_config = build_site(size, num_festivaliers, mobility)
    traffic = TrafficConfig(
        reply_probability=reply_probability,
        followup_probability=followup_probability,
        lost_messages_per_hour=0.0 if no_lost_messages else TrafficConfig.lost_messages_per_hour,
    )
    config = SimulationConfig(
        duration_s=duration_s,
        # Default: the message TTL, so every counted message gets its full lifetime.
        cooldown_s=cooldown_s if cooldown_s is not None else traffic.message_ttl_s,
        warmup_s=warmup_s if warmup_s is not None else DEFAULT_WARMUP_S,
        num_festivaliers=num_festivaliers,
        random_seed=seed,
        area=area,
        mobility=with_schedule(mobility_config, schedule),
        beacons=BeaconConfig(count=beacon_count),
        traffic=traffic,
        gps=GpsConfig(fix_failure_probability=gps_fix_failure),
        energy=energy_config(random_charge),
        social=social_config(no_outside_friends),
    )
    return apply_cli_overrides(config, overrides, cooldown_s)


_worker_progress: Optional[MutableMapping[str, float]] = None


def _init_worker(progress: Optional[MutableMapping[str, float]]) -> None:
    # The Manager proxy is handed over once per worker, not per task: a
    # per-task proxy copy being garbage-collected closes the worker's
    # shared Manager connection under the next task's proxy.
    global _worker_progress
    _worker_progress = progress


class RunsFailed(Exception):
    # Raised once every run is over, so the rows of the runs that did finish are kept.
    def __init__(self, rows: List[dict], failures: List[str]) -> None:
        super().__init__(f"{len(failures)} run(s) en echec : {', '.join(failures)}")
        self.rows = rows
        self.failures = failures


def report_failure(label: str, error: Exception, done_count: int, total: int) -> None:
    sys.stderr.write(f"\r\033[K✗ [{done_count}/{total}] {label} en echec : {type(error).__name__}: {error}\n")


def _init_pool(
    initializer: Callable[[Optional[MutableMapping[str, float]]], None],
    progress: Optional[MutableMapping[str, float]],
    memory_gb: Optional[float],
) -> None:
    if memory_gb is not None:
        # A run past the cap raises MemoryError in its own worker instead of
        # pushing the whole launch into the kernel/systemd OOM kill.
        import resource  # Unix only; run_config_kwargs refuses the option off Linux

        limit = int(memory_gb * 2**30)
        resource.setrlimit(resource.RLIMIT_AS, (limit, limit))
    initializer(progress)


def make_executor(
    workers: int, initializer: Callable[[Optional[MutableMapping[str, float]]], None],
    progress: Optional[MutableMapping[str, float]], memory_gb: Optional[float] = None,
) -> ProcessPoolExecutor:
    # A worker that ran a medium-size run keeps its memory until the pool shuts down
    # (CPython doesn't hand it back), so from 3.11 each one is replaced after its run.
    # This switches the pool to the "spawn" start method: tasks and initargs must pickle.
    recycle: Dict[str, Any] = {"max_tasks_per_child": 1} if sys.version_info >= (3, 11) else {}
    return ProcessPoolExecutor(
        max_workers=workers, initializer=_init_pool, initargs=(initializer, progress, memory_gb), **recycle,
    )


def _run_one(
    algo_name: str,
    beacon_count: int,
    seed: int,
    duration_s: float,
    num_festivaliers: int,
    mobility: str = "random_waypoint",
    reply_probability: float = 0.0,
    followup_probability: float = 0.0,
    gps_fix_failure: float = 0.0,
    size: Optional[str] = None,
    cooldown_s: Optional[float] = None,
    random_charge: bool = False,
    warmup_s: Optional[float] = None,
    no_outside_friends: bool = False,
    no_lost_messages: bool = False,
    schedule: bool = False,
    overrides: Sequence[str] = (),
) -> Tuple[dict, float]:
    progress = _worker_progress
    config = build_config(
        beacon_count, seed, duration_s, num_festivaliers, mobility, reply_probability,
        followup_probability, gps_fix_failure, size, cooldown_s, random_charge, warmup_s, no_outside_friends,
        no_lost_messages, schedule, overrides,
    )
    total_s = config.total_s
    label = run_label(algo_name, beacon_count, seed)
    progress_callback = None
    if progress is not None:
        progress[label] = 0.0

        def progress_callback(sim_now: float) -> None:
            progress[label] = min(sim_now / total_s, 1.0) if total_s > 0 else 1.0

    start = time.monotonic()
    report: SimulationReport = run_simulation(
        config,
        routing_algorithm=build_routing(algo_name, seed),
        mobility_factory=mobility_factory(mobility, config.mobility),
        progress_callback=progress_callback,
        progress_interval_s=max(total_s / 1000, 1.0),
    )
    row: Dict[str, Any] = {"algorithm": algo_name, "beacons": beacon_count}
    row.update({field: getattr(report, field) for field in REPORT_FIELDS})
    return row, time.monotonic() - start


def run_matrix(
    seeds: Tuple[int, ...] = (42,),
    duration_s: float = 3600.0,
    num_festivaliers: int = 200,
    beacon_count: int = 6,
    with_beacons: bool = False,
    workers: int = 1,
    show_progress: bool = False,
    csv_path: Optional[str] = None,
    mobility: str = "random_waypoint",
    reply_probability: float = 0.0,
    followup_probability: float = 0.0,
    gps_fix_failure: float = 0.0,
    size: Optional[str] = None,
    cooldown_s: Optional[float] = None,
    algorithms: Optional[List[str]] = None,
    random_charge: bool = False,
    warmup_s: Optional[float] = None,
    no_outside_friends: bool = False,
    no_lost_messages: bool = False,
    schedule: bool = False,
    overrides: Sequence[str] = (),
    worker_memory_gb: Optional[float] = None,
) -> List[dict]:
    names = list(ALGORITHMS) if algorithms is None else algorithms
    # Every algorithm runs on the same seeds, so runs are paired by seed.
    counts = (0, beacon_count) if with_beacons else (0,)
    tasks = [(algo_name, count, seed) for seed in seeds for algo_name in names for count in counts]
    results: Dict[int, dict] = {}
    failures: List[str] = []
    matrix_start = time.monotonic()
    manager = multiprocessing.Manager() if show_progress else None
    progress = manager.dict() if manager is not None else None
    executor = make_executor(workers, _init_worker, progress, worker_memory_gb)
    try:
        futures: Dict[Future, int] = {
            executor.submit(
                _run_one, algo_name, count, seed, duration_s, num_festivaliers, mobility, reply_probability,
                followup_probability, gps_fix_failure, size, cooldown_s, random_charge, warmup_s, no_outside_friends,
                no_lost_messages, schedule, tuple(overrides),
            ): index
            for index, (algo_name, count, seed) in enumerate(tasks)
        }
        pending = set(futures)
        while pending:
            finished, pending = wait(pending, timeout=STATUS_REFRESH_S, return_when=FIRST_COMPLETED)
            for future in finished:
                index = futures[future]
                label = run_label(*tasks[index])
                try:
                    row, run_elapsed = future.result()
                except Exception as error:
                    failures.append(label)
                    report_failure(label, error, len(results) + len(failures), len(tasks))
                    if progress is not None:
                        progress.pop(label, None)
                    continue
                row = {"seed": tasks[index][2], **row}
                results[index] = row
                if csv_path:
                    append_csv_row(row, csv_path, write_header=len(results) == 1)
                if progress is not None:
                    progress.pop(label, None)
                    sys.stderr.write(
                        f"\r\033[K✓ [{len(results) + len(failures)}/{len(tasks)}] {label} terminé en {format_duration(run_elapsed)} "
                        f"(delivery_ratio={row['delivery_ratio']:.3f}) — total écoulé "
                        f"{format_duration(time.monotonic() - matrix_start)}\n"
                    )
            if progress is not None:
                running = sorted(progress.keys())
                sys.stderr.write(
                    render_status(running, progress, len(results) + len(failures), len(tasks), time.monotonic() - matrix_start)
                )
                sys.stderr.flush()
    except KeyboardInterrupt:
        executor.shutdown(wait=False, cancel_futures=True)
        raise
    finally:
        executor.shutdown(wait=True)
        if manager is not None:
            manager.shutdown()
    if progress is not None:
        sys.stderr.write("\r\033[K")
    rows = [results[index] for index in sorted(results)]
    if failures:
        raise RunsFailed(rows, failures)
    return rows


def summarize(rows: List[dict]) -> List[dict]:
    groups: Dict[Tuple[str, int], List[dict]] = {}
    for row in rows:
        groups.setdefault((row["algorithm"], row["beacons"]), []).append(row)
    summary = []
    for (algo_name, beacons), group in groups.items():
        entry: Dict[str, Any] = {"algorithm": algo_name, "beacons": beacons, "runs": len(group)}
        n = len(group)
        t = _T95[max(df for df in _T95 if df <= n - 1)] if 1 < n <= 31 else 1.96
        for field in REPORT_FIELDS:
            values = [float(row[field]) for row in group]
            entry[field] = statistics.mean(values)
            entry[f"{field}_ci95"] = t * statistics.stdev(values) / math.sqrt(n) if n > 1 else 0.0
        summary.append(entry)
    return summary


def print_table(rows: List[dict], headers: Optional[List[str]] = None) -> None:
    headers = headers or HEADERS
    widths = {h: max(len(h), *(len(f"{row[h]:.3f}" if isinstance(row[h], float) else str(row[h])) for row in rows)) for h in headers}

    def fmt_cell(value) -> str:
        return f"{value:.3f}" if isinstance(value, float) else str(value)

    print(" | ".join(h.ljust(widths[h]) for h in headers))
    print("-+-".join("-" * widths[h] for h in headers))
    for row in rows:
        print(" | ".join(fmt_cell(row[h]).ljust(widths[h]) for h in headers))


def write_csv(rows: List[dict], path: str, headers: Optional[List[str]] = None) -> None:
    headers = headers or HEADERS
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=headers)
        writer.writeheader()
        writer.writerows(rows)


def add_run_arguments(parser: argparse.ArgumentParser) -> None:
    # Shared by this script and the two sweeps, so they accept the same runs.
    parser.add_argument("--cooldown", type=float, default=None, help="Secondes simulees en plus apres --duration pour laisser arriver les messages crees pendant --duration (seuls eux sont comptes). Defaut : le TTL des messages (1800 s) ; 0 = coupure seche")
    parser.add_argument("--warmup", type=float, default=None, help=WARMUP_HELP)
    parser.add_argument(
        "--followup-probability", type=float, default=0.0,
        help="Probabilite qu'un message spontane soit suivi d'une relance au meme destinataire (0 = pas de rafales)",
    )
    parser.add_argument(
        "--gps-fix-failure", type=float, default=0.0,
        help="Probabilite qu'un fix GPS echoue (0 = fix toujours reussi)",
    )
    add_random_charge_argument(parser)
    add_social_arguments(parser)
    add_schedule_argument(parser)
    parser.add_argument(
        "--churn", action="store_true",
        help="Arrivees/departs echelonnes des festivaliers (fenetres : --set churn.arrival_window_s=LO,HI "
        "et churn.session_duration_range_s=LO,HI)",
    )
    add_override_arguments(parser)
    parser.add_argument(
        "--worker-memory-gb", type=float, default=None,
        help="Memoire max de chaque simulation en Go (2^30 octets), Linux seulement : un run qui la depasse echoue "
        "seul (MemoryError) au lieu de faire tuer tout le lancement. Defaut : pas de limite ; ~6 en medium",
    )


def run_config_kwargs(args: argparse.Namespace, error: Callable[[str], None]) -> Dict[str, Any]:
    # build_config's keyword arguments for the options of add_run_arguments.
    overrides = (["churn.enabled=True"] if args.churn else []) + collect_overrides(args)
    if "beacons.count" in override_paths(overrides):
        error("--set beacons.count : le nombre de bornes se regle avec --beacon-count")
    if args.worker_memory_gb is not None and (args.worker_memory_gb <= 0 or sys.platform != "linux"):
        error("--worker-memory-gb doit etre > 0, et n'est appliquee que sous Linux")
    return dict(
        followup_probability=args.followup_probability,
        gps_fix_failure=args.gps_fix_failure,
        cooldown_s=args.cooldown,
        random_charge=args.random_charge,
        warmup_s=args.warmup,
        no_outside_friends=args.no_outside_friends,
        no_lost_messages=args.no_lost_messages,
        schedule=args.schedule,
        overrides=tuple(overrides),
    )


def main(argv: Optional[List[str]] = None) -> None:
    parser = argparse.ArgumentParser(description="Compare les algos de routing (sans bornes, ou avec et sans)")
    parser.add_argument(
        "--seeds", "--seed", dest="seeds", type=int, nargs="+", default=[42],
        help="Une ou plusieurs seeds ; avec plusieurs, un resume moyenne +/- IC 95 %% par algo x bornes",
    )
    parser.add_argument("--duration", type=float, default=3600.0, help="Duree mesuree de chaque run en secondes (defaut 3600)")
    parser.add_argument("--num-festivaliers", type=int, default=None, help="200 par defaut, fixe par --size")
    parser.add_argument(
        "--beacon-count", type=int, default=6,
        help="Nombre de bornes des runs \"avec bornes\" (defaut 6), lances seulement avec --with-beacons",
    )
    parser.add_argument(
        "--with-beacons", action="store_true",
        help="Lance chaque algo avec --beacon-count bornes en plus du run sans bornes (defaut : sans bornes seulement)",
    )
    parser.add_argument(
        "--mobility", choices=sorted(MOBILITY_MODELS), default=None, help="random_waypoint par defaut, group avec --size",
    )
    parser.add_argument(
        "--size", choices=sorted(SITE_PRESETS), nargs="+", default=None,
        help="Un ou plusieurs presets de site (festivaliers, surface a 3 m2/pers., 70%% du public sur 15%% de la "
        "surface) ; avec plusieurs, une comparaison (CSV + resume) par taille, l'une apres l'autre",
    )
    parser.add_argument(
        "--reply-probability", type=float, default=0.0,
        help="Probabilite qu'un message livre recoive une reponse du destinataire (0 = pas de reponses)",
    )
    add_run_arguments(parser)
    parser.add_argument(
        "--algorithms", nargs="+", choices=sorted(ALGORITHMS), default=None,
        help="Sous-ensemble d'algos a lancer (defaut : tous)",
    )
    parser.add_argument("--workers", type=int, default=2, help="Nombre de simulations lancees en parallele")
    parser.add_argument("--csv", default=None, help="Copie optionnelle du CSV, en plus de l'archive")
    parser.add_argument(
        "--archive-dir", default=DEFAULT_ARCHIVE_DIR,
        help="Dossier ou chaque comparaison ecrit <date>_comparaison.csv et .json (parametres)",
    )
    args = parser.parse_args(argv)
    if args.workers < 1:
        parser.error("--workers doit etre >= 1")
    run_kwargs = run_config_kwargs(args, parser.error)
    sizes = args.size or [None]
    # Every size's config is built before any archive is reserved, so a bad
    # option leaves no .json behind.
    comparisons = []
    for size in sizes:
        size_args = argparse.Namespace(**{**vars(args), "size": size})
        if args.csv and len(sizes) > 1:
            csv_path = Path(args.csv)
            size_args.csv = str(csv_path.with_name(f"{csv_path.stem}_{size}{csv_path.suffix}"))
        resolve_cli_args(size_args, 200, parser.error)
        # With --with-beacons the beacon count varies per row (0 or --beacon-count);
        # the archived config is the "with beacons" one, the CSV's `beacons` column
        # says which applied.
        try:
            config = build_config(
                size_args.beacon_count if size_args.with_beacons else 0, size_args.seeds[0], size_args.duration, size_args.num_festivaliers,
                size_args.mobility, size_args.reply_probability, size=size, **run_kwargs,
            )
        except ValueError as error:
            parser.error(str(error))
        comparisons.append((size_args, config))
    failures: List[str] = []
    for size_args, config in comparisons:
        failures += run_comparison(size_args, config, run_kwargs)
    if failures:
        sys.exit(f"\nRuns en echec : {', '.join(failures)}")


def run_comparison(args: argparse.Namespace, config: SimulationConfig, run_kwargs: Dict[str, Any]) -> List[str]:
    if args.size is not None:
        print(f"\n=== --size {args.size} ({args.num_festivaliers} festivaliers) ===")
    stem = archive_stem(args.archive_dir, f"comparaison_{args.size}" if args.size else "comparaison")
    archive_csv = str(stem.with_suffix(".csv"))
    write_params(stem.with_suffix(".json"), vars(args), config)
    failures: List[str] = []
    try:
        rows = run_matrix(
            seeds=args.seeds,
            duration_s=args.duration,
            num_festivaliers=args.num_festivaliers,
            beacon_count=args.beacon_count,
            with_beacons=args.with_beacons,
            workers=args.workers,
            show_progress=True,
            csv_path=archive_csv,
            mobility=args.mobility,
            reply_probability=args.reply_probability,
            size=args.size,
            algorithms=args.algorithms,
            worker_memory_gb=args.worker_memory_gb,
            **run_kwargs,
        )
    except RunsFailed as error:
        rows, failures = error.rows, error.failures
    if not rows:
        return failures
    write_csv(rows, archive_csv)
    if args.csv:
        write_csv(rows, args.csv)
    print_table(rows)
    if len(args.seeds) > 1:
        summary = summarize(rows)
        summary_csv = str(stem.parent / f"{stem.name}_resume.csv")
        write_csv(summary, summary_csv, SUMMARY_HEADERS)
        print("\nMoyenne +/- IC 95 % sur les seeds :")
        print_table(summary, ["algorithm", "beacons", "runs", "delivery_ratio", "delivery_ratio_ci95",
                              "avg_latency_s", "avg_latency_s_ci95", "overhead", "overhead_ci95",
                              "total_energy_consumed_mah", "total_energy_consumed_mah_ci95"])
        print(f"\nResume ecrit dans {summary_csv}")
    print(f"\nArchive ecrite dans {archive_csv} / .json")
    if args.csv:
        print(f"\nExporte vers {args.csv}")
    return failures


if __name__ == "__main__":
    main()
