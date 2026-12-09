from __future__ import annotations
import argparse
import ast
import inspect
import sys
from functools import partial
from typing import Any, Dict, List, Optional
from compare_algorithms import RunsFailed, add_run_arguments, build_config, run_config_kwargs
from sweep_band_fanout import print_summary, run_sweep, summarize
from festival_ble_sim.archive import DEFAULT_ARCHIVE_DIR, archive_stem, write_params
from festival_ble_sim.presets import MOBILITY_MODELS, SITE_PRESETS, resolve_cli_args
from festival_ble_sim.routing.base import RoutingAlgorithm
from festival_ble_sim.routing.registry import ROUTING_NAMES, build_routing


def parse_variant(text: str) -> Dict[str, Any]:
    params: Dict[str, Any] = {}
    for item in filter(None, (part.strip() for part in text.split(";"))):
        key, sep, value = item.partition("=")
        if not sep:
            raise ValueError(f"malformed variant item {item!r}, expected key=value")
        params[key.strip()] = ast.literal_eval(value.strip())
    return params


def build_variant(algorithm: str, variant: str, seed: int) -> RoutingAlgorithm:
    # The registry only gives the class here: its constructor is called again
    # with the variant's keyword arguments, plus the seed when it takes one.
    cls = type(build_routing(algorithm, seed))
    params = parse_variant(variant)
    if "seed" in inspect.signature(cls).parameters:
        params = {"seed": seed, **params}
    try:
        return cls(**params)
    except TypeError as exc:
        raise ValueError(str(exc)) from exc


def main(argv: Optional[List[str]] = None) -> None:
    parser = argparse.ArgumentParser(description="Balayage des parametres du constructeur d'un algorithme de routage")
    parser.add_argument("--algorithm", choices=ROUTING_NAMES, required=True)
    parser.add_argument(
        "--variant", action="append", default=None,
        help="Arguments du constructeur 'cle=val;cle=val' (valeurs Python : 4, 0.2, None, (90, 180, 600)) ; "
        "repetable, '' = defauts (defaut : les defauts seuls)",
    )
    parser.add_argument("--seeds", type=int, nargs="+", default=[1, 2, 3], help="Seeds, memes pour chaque variante (defaut 1 2 3)")
    parser.add_argument("--duration", type=float, default=3600.0, help="Duree mesuree de chaque run en secondes (defaut 3600)")
    parser.add_argument("--num-festivaliers", type=int, default=None, help="200 par defaut, fixe par --size")
    parser.add_argument("--size", choices=sorted(SITE_PRESETS), default=None, help="Preset de site, comme compare_algorithms.py")
    parser.add_argument("--beacon-count", type=int, default=0, help="Nombre de bornes (defaut 0)")
    parser.add_argument("--mobility", choices=sorted(MOBILITY_MODELS), default=None, help="random_waypoint par defaut, group avec --size")
    parser.add_argument("--reply-probability", type=float, default=0.0, help="Probabilite de reponse a un message livre (defaut 0)")
    parser.add_argument("--workers", type=int, default=2, help="Nombre de simulations lancees en parallele (defaut 2)")
    parser.add_argument("--archive-dir", default=DEFAULT_ARCHIVE_DIR, help="Dossier d'archive du CSV et de son .json (defaut archives)")
    add_run_arguments(parser)
    args = parser.parse_args(argv)
    resolve_cli_args(args, 200, parser.error)
    if args.workers < 1:
        parser.error("--workers doit etre >= 1")
    args.variant = list(dict.fromkeys(args.variant or [""]))
    for text in args.variant:
        try:
            build_variant(args.algorithm, text, seed=0)
        except (ValueError, SyntaxError) as exc:
            parser.error(f"--variant {text!r}: {exc}")
    run_kwargs = run_config_kwargs(args, parser.error)
    try:
        config = build_config(
            args.beacon_count, args.seeds[0], args.duration, args.num_festivaliers, args.mobility, args.reply_probability,
            size=args.size, **run_kwargs,
        )
    except ValueError as error:
        parser.error(str(error))

    stem = archive_stem(args.archive_dir, f"sweep_{args.algorithm}")
    archive_csv = str(stem.with_suffix(".csv"))
    # The algorithm and its variants aren't part of SimulationConfig: they live in the CLI args.
    write_params(stem.with_suffix(".json"), vars(args), config)
    failures: List[str] = []
    try:
        rows = run_sweep(
            args.variant, args.seeds, args.duration, args.num_festivaliers, args.beacon_count,
            mobility=args.mobility, reply_probability=args.reply_probability, workers=args.workers, show_progress=True,
            csv_path=archive_csv, config_kwargs=run_kwargs, build=partial(build_variant, args.algorithm), size=args.size,
            worker_memory_gb=args.worker_memory_gb,
        )
    except RunsFailed as error:
        rows, failures = error.rows, error.failures
    if rows:
        print_summary(summarize(rows))
        print(f"\nArchive ecrite dans {archive_csv} / .json")
    if failures:
        sys.exit(f"\nRuns en echec : {', '.join(failures)}")


if __name__ == "__main__":
    main()
