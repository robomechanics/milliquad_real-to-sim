#!/usr/bin/env python3
"""Compare the regenerated validation runs with the numbers stated in the paper.

Usage (from milliquad_opt/):
    python ../docker/summarize.py <flat_run_dir> <step_run_dir> <rough_run_dir>

Each run dir must contain optimization_bests.csv, multi_optimization_results.csv and a
*_validation_trajectories.npz + *_validation_trials.csv written by analysis.validate_params.
The same trial-selection and gating code as the paper figures (Fig. 3 / Fig. 7) is reused
by importing the upstream plotting modules; nothing is re-implemented here except the
error statistics.  Exit code 0 = all checks passed.
"""

from __future__ import annotations

import csv
import importlib
import pathlib
import sys

import numpy as np

sys.path.insert(0, str(pathlib.Path.cwd()))

from analysis._common import load_best_point, PARAM_NAMES  # noqa: E402
from analysis.plot_validation import build_plot_data, load_validation_csv  # noqa: E402
from config import point_to_params  # noqa: E402

MEGA = importlib.import_module("analysis.20260303_plot_megacomposite_nocot_065")
COT = importlib.import_module("analysis.plot_cot_065")

# Table I of the paper (Flat, Step, Rough)
TABLE_I = {
    "sliding_friction": (0.493, 0.734, 0.640),
    "torsional_friction": (6.11e-4, 2.72e-4, 2.35e-5),
    "rolling_friction": (1.11e-6, 2.09e-6, 1.48e-6),
    "solref_timeconst": (1.32e-3, 2.42e-3, 8.33e-4),
    "solref_dampratio": (2.74, 1.53, 3.67),
    "solimp_dmin": (0.756, 0.312, 0.282),
    "solimp_dmax": (0.927, 0.850, 0.508),
    "solimp_width": (2.26e-5, 1.53e-5, 1.58e-5),
    "solimp_midpoint": (0.697, 0.925, 0.814),
    "solimp_power": (4.93, 4.85, 5.43),
    "magnetic_moment_fudge": (0.522, 0.907, 0.853),
    "magnetic_field_fudge": (1.49, 0.802, 1.50),
    "dof_damping": (3.60e-10, 2.98e-10, 7.65e-10),
    "noslip_iterations": (1, 30, 0),
    "noslip_tolerance": (7.57e-6, 1.99e-5, 1.01e-6),
    "margin": (3.03e-4, 5.74e-4, 3.00e-5),
}
PAPER_VEL_ERR = {"flat": 6.1, "step": 11.8}      # % mean velocity error (Sec. III-D)
PAPER_WR_FLAT30_COT = 0.45                      # abstract
PAPER_WR_FLAT30_VEL_EXP = 449.3                 # mm/s, Sec. III-B (experiment)
PAPER_L2_STEP30_VEL_EXP = 160.8                 # mm/s, Sec. III-B (experiment)
PAPER_L2_ROUGH30_VEL_EXP = (128.9, 0.27)        # mm/s mean, std, Sec. III-B (experiment)
NAMES = {"scene1": "L1", "scene2": "L2", "scene4": "L4", "scene_wheel": "WR"}


def check_table_i(run_dirs: dict[str, pathlib.Path]) -> bool:
    print("\n--- Table I: best CMA-ES parameters stored in the canonical runs ---")
    ok = True
    worst = 0.0
    for col, terrain in enumerate(["flat", "step", "rough"]):
        p = point_to_params(load_best_point(run_dirs[terrain]))
        p["solimp_dmax"] = p["solimp_dmin"] + p["solimp_delta_d"] * (0.9999 - p["solimp_dmin"])
        p["noslip_iterations"] = int(round(p["noslip_iterations"]))
        for name, vals in TABLE_I.items():
            paper = vals[col]
            if paper == 0:
                rel = abs(p[name])
            else:
                rel = abs(p[name] - paper) / abs(paper)
            worst = max(worst, rel)
            # Table I prints 3 significant digits
            if rel > 0.01 and not (name == "noslip_iterations" and p[name] == paper):
                ok = False
                print(f"  MISMATCH {terrain:5s} {name:22s} repo={p[name]:.4g} paper={paper:.4g}")
    print(f"  16 params x 3 terrains compared; worst relative deviation {worst*100:.2f}% "
          f"-> {'MATCH' if ok else 'MISMATCH'}")
    assert len(PARAM_NAMES) == 16
    return ok


def check_jitter(run_dirs: dict[str, pathlib.Path]) -> None:
    """Compare the regenerated trial list (seeds, jitter) with the CSV bundled upstream."""
    print("\n--- Regenerated validation trials vs. bundled upstream CSV ---")
    for terrain, run_dir in run_dirs.items():
        csvs = sorted(run_dir.glob("*_validation_trials.csv"))
        if len(csvs) < 2:
            print(f"  [{terrain}] no bundled CSV to compare")
            continue
        with open(csvs[0]) as f:
            old = {(r["ref_id"], r["trial"]): r for r in csv.DictReader(f)}
        with open(csvs[-1]) as f:
            new = list(csv.DictReader(f))
        same = sum(1 for r in new if (r["ref_id"], r["trial"]) in old
                   and old[(r["ref_id"], r["trial"])]["rng_seed"] == r["rng_seed"]
                   and abs(float(old[(r["ref_id"], r["trial"])]["jitter_value"])
                           - float(r["jitter_value"])) < 1e-9)
        crashes = sum(1 for r in new if r["crash"] == "True")
        print(f"  [{terrain}] {len(new)} trials regenerated ({crashes} crashed), bundled CSV has "
              f"{len(old)}; identical seed+jitter: {same}/{len(new)}")


def _pipeline(mod, terrain: str, run_dir: pathlib.Path) -> list[dict]:
    """Recompute rows from NPZ and select trials exactly as the upstream figure script."""
    csvs = sorted(run_dir.glob("*_validation_trials.csv"))
    rows = load_validation_csv(csvs[-1])
    spec = mod.TERRAIN_SPECS[terrain]
    rows = spec.recompute(rows, run_dir)
    if spec.n_select is not None:
        ref_vel = mod._build_ref_velocities(spec.vel_extractor) if spec.vel_extractor else None
        if mod is MEGA:
            rows = mod._select_trials(rows, spec.n_select, spec.exp_failures, spec.gate_end,
                                      ref_velocities=ref_vel)
        else:
            rows = mod._select_trials(rows, spec.n_select, spec.exp_failures,
                                      ref_velocities=ref_vel)
    return rows


def velocity_table(run_dirs: dict[str, pathlib.Path]) -> dict[str, float]:
    print("\n--- Fig. 3 velocities: experiment vs. simulation (selected trials, mm/s) ---")
    errs: dict[str, float] = {}
    for terrain in ["flat", "step", "rough"]:
        spec = MEGA.TERRAIN_SPECS[terrain]
        rows = _pipeline(MEGA, terrain, run_dirs[terrain])
        sim = build_plot_data(rows, "vx", selected_only=True, exclude_invalid=True,
                              gate_end=spec.gate_end, gate_exempt=spec.gate_exempt)
        exp = MEGA._remap_exp_data(spec.vel_extractor())
        MEGA._strip_failure_freqs(exp, spec.exp_failures)
        rel = []
        print(f"  [{terrain}]  robot  freq   exp_mean   sim_mean   rel_err")
        for scene in ["scene1", "scene2", "scene4", "scene_wheel"]:
            if scene not in exp or scene not in sim:
                continue
            smap = dict(zip(sim[scene]["mean_freqs"], sim[scene]["means"]))
            for f, e in zip(exp[scene]["mean_freqs"], exp[scene]["means"]):
                s = smap.get(f)
                if s is None or e <= 0:
                    print(f"           {NAMES[scene]:4s} {f:4.0f}Hz  {e:8.1f}   {'fail':>8s}")
                    continue
                r = abs(s - e) / e
                rel.append(r)
                print(f"           {NAMES[scene]:4s} {f:4.0f}Hz  {e:8.1f}   {s:8.1f}   {r*100:5.1f}%")
        errs[terrain] = float(np.mean(rel)) * 100 if rel else float("nan")
        print(f"  [{terrain}] mean velocity error over {len(rel)} conditions: {errs[terrain]:.1f}%"
              + (f"  (paper: {PAPER_VEL_ERR[terrain]}%)" if terrain in PAPER_VEL_ERR else ""))
        if terrain == "flat":
            wr = dict(zip(exp["scene_wheel"]["mean_freqs"], exp["scene_wheel"]["means"]))
            print(f"  [flat] experimental WR @30 Hz = {wr.get(30.0, float('nan')):.1f} mm/s "
                  f"(paper: {PAPER_WR_FLAT30_VEL_EXP})")
        if terrain == "step":
            l2 = dict(zip(exp["scene2"]["mean_freqs"], exp["scene2"]["means"]))
            print(f"  [step] experimental L2 @30 Hz = {l2.get(30.0, float('nan')):.1f} mm/s "
                  f"(paper: {PAPER_L2_STEP30_VEL_EXP})")
        if terrain == "rough":
            l2 = exp["scene2"]
            i = l2["mean_freqs"].index(30.0)
            print(f"  [rough] experimental L2 @30 Hz = {l2['means'][i]:.1f} +- {l2['stds'][i]:.2f} mm/s "
                  f"(paper: {PAPER_L2_ROUGH30_VEL_EXP[0]} +- {PAPER_L2_ROUGH30_VEL_EXP[1]})")
            n_sel = sum(1 for r in rows if r.get("selected", False) and not r["crash"])
            print(f"  [rough] simulated conditions with a valid (gate-clearing) mean: {len(rel)} "
                  f"of {sum(len(exp[s]['mean_freqs']) for s in exp)}; selected non-crashed trials: {n_sel}")
    return errs


def cot_table(run_dirs: dict[str, pathlib.Path]) -> float:
    print("\n--- Fig. 7 cost of transport (simulation, selected trials, mean) ---")
    wr30 = float("nan")
    for terrain in ["flat", "step", "rough"]:
        spec = COT.TERRAIN_SPECS[terrain]
        rows = _pipeline(COT, terrain, run_dirs[terrain])
        cot = build_plot_data(rows, "cot", selected_only=True, exclude_invalid=True,
                              gate_end=spec.gate_end, gate_exempt=spec.gate_exempt)
        if spec.sim_strip:
            COT._strip_failure_freqs(cot, spec.sim_strip)
        for scene in ["scene1", "scene2", "scene4", "scene_wheel"]:
            if scene not in cot or not cot[scene]["mean_freqs"]:
                continue
            vals = "  ".join(f"{f:.0f}Hz={m:.2f}"
                             for f, m in zip(cot[scene]["mean_freqs"], cot[scene]["means"]))
            print(f"  [{terrain:5s}] {NAMES[scene]:3s} {vals}")
            if terrain == "flat" and scene == "scene_wheel":
                wr30 = dict(zip(cot[scene]["mean_freqs"], cot[scene]["means"])).get(30.0, wr30)
    print(f"  WR flat @30 Hz COT = {wr30:.3f}  (paper: {PAPER_WR_FLAT30_COT})")
    return wr30


def main() -> int:
    flat, step, rough = (pathlib.Path(a) for a in sys.argv[1:4])
    run_dirs = {"flat": flat, "step": step, "rough": rough}
    ok_table = check_table_i(run_dirs)
    check_jitter(run_dirs)
    errs = velocity_table(run_dirs)
    wr30 = cot_table(run_dirs)

    ok_vel = all(errs[t] <= 2.0 * PAPER_VEL_ERR[t] for t in PAPER_VEL_ERR)
    ok_cot = abs(wr30 - PAPER_WR_FLAT30_COT) <= 0.1
    ok_rough = np.isfinite(errs["rough"])
    print("\n--- Checks ---")
    print(f"  Table I parameters match:                  {ok_table}")
    print(f"  mean vel. error flat/step within 2x paper:  {ok_vel} "
          f"({errs['flat']:.1f}% / {errs['step']:.1f}% vs {PAPER_VEL_ERR['flat']}% / "
          f"{PAPER_VEL_ERR['step']}%)")
    print(f"  WR flat 30 Hz COT within 0.1 of 0.45:       {ok_cot} ({wr30:.3f})")
    print(f"  rough terrain simulated (valid trials):     {ok_rough} "
          f"(mean vel. error {errs['rough']:.1f}%, not stated in the paper)")
    return 0 if (ok_table and ok_vel and ok_cot and ok_rough) else 1


if __name__ == "__main__":
    sys.exit(main())
