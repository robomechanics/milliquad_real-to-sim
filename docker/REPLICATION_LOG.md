---
venue: IROS
year: 2026
repo: robomechanics__milliquad_real-to-sim
url: https://github.com/robomechanics/milliquad_real-to-sim
commit: 9468457
paper: "Tiny Legs or Tiny Wheels? Comparing locomotion morphologies for 100 mg quadrupeds using real-to-sim system identification"
languages: Python
ros: none
upstream_docker: none
replication_files: Dockerfile, .dockerignore, docker/run_demo.sh, docker/summarize.py
base_image: python:3.12-slim-bookworm
gpu_required: "no"
data: bundled (experimental trial CSVs, 3 canonical CMA-ES runs, MJCF/STL models)
demo: CMA-ES smoke generation (16 evals) + 10 jittered MuJoCo validation trials per condition for the flat/step/rough parameter sets, paper Fig. 3 and Fig. 7 regenerated, Table I / velocity error / COT compared with the paper
run_command: docker build --progress=plain -t osrr/robomechanics__milliquad_real-to-sim:demo . && docker run --rm --cpus=3 -e NVIDIA_VISIBLE_DEVICES=void -v $PWD/out:/out -e DEMO_OUT=/out osrr/robomechanics__milliquad_real-to-sim:demo
result: success
result_detail: "Table I 48/48 params match (max dev 0.33%); 400 validation trials, 0 crashes, seeds/jitter 400/400 identical to bundled CSVs; mean sim-vs-exp velocity error flat 6.4% (paper 6.1%), steps 12.5% (paper 11.8%); WR flat 30 Hz COT 0.448 (paper 0.45); Fig. 3 regenerated matches paper; CMA-ES smoke 16 evals OK"
fixes: rough-terrain MJCFs load heightfield PNGs from the authors' absolute /home/sman/... path -> symlinked in the image; optimizer renders mp4 of the best candidates -> Mesa EGL (MUJOCO_GL=egl) on CPU; TeX Gyre Pagella font made visible to matplotlib (symlink from texmf to /usr/share/fonts); NPZ trajectories are git-ignored -> regenerated with analysis.validate_params using 10 trials (bundled CSVs, not the script default of 5)
image_size: 1.5 GB
build_minutes: 3
work_minutes: 95
date: "2026-12-19"
---

## Summary

The repository is a pure-Python MuJoCo and CMA-ES system-identification pipeline for four
magnetically driven 100 mg quadrupeds (L1, L2, L4, WR) on three terrains. It builds from the
upstream `uv.lock` on `python:3.12-slim-bookworm` and runs CPU-only (no neural networks).

The default demo runs the README CMA-ES smoke test. It then re-runs the jittered validation of
the three canonical parameter sets (400 MuJoCo rollouts), regenerates the paper's Fig. 3 and
Fig. 7, and compares the numbers with the paper:
- **Table I:** all 48 parameter values match the stored best points.
- **Mean velocity error:** 6.4 % on flat (paper 6.1 %) and 12.5 % on steps (paper 11.8 %).
- **WR flat 30 Hz COT:** 0.448 (paper 0.45).
- **Fig. 3:** the regenerated figure matches the paper's Fig. 3 closely. It differs only in a
  few simulated failure counts.

Two fixes were needed:
- The rough-terrain scenes load their heightfield PNGs from the authors' absolute home path.
  The image symlinks that path to the repo.
- The optimizer records an mp4, so Mesa EGL is installed for headless rendering on CPU.

## Repository

- `milliquad_opt/`: `config*.py` (16-parameter search space, per-terrain cost and reference speeds),
  `simulation.py` (MuJoCo rollout with magnetic torques, RK4 at 2 kHz), `optimizer.py` (CMA-ES,
  population 16, multiprocessing pool), `analysis/` (validation, gating, trial selection, COT, figures),
  `robots/` (MJCF + STL), `results/` (the three canonical runs from the paper: CMA-ES logs, best
  points, validation trial CSVs; the validation trajectory NPZs are git-ignored).
- `experimental_data/`: raw tracked trial CSVs and the extractors that give experimental speed and pitch.
- No Dockerfile, no tests. The README documents `uv sync`, the figure commands, the full pipeline and a
  CMA-ES smoke test.

## Steps

1. Read the README, `pyproject.toml`, `uv.lock` and the paper PDF (bundled). Everything is CPU-only and
   non-NN. CMA-ES is a derivative-free parameter optimiser, so a short smoke run is in scope.
2. Dockerfile: `python:3.12-slim-bookworm` with uv 0.8.17 copied in. `uv sync --frozen --no-dev`
   from the upstream lock installed mujoco 3.4.0, cma 4.4.2, scipy, matplotlib and scikit-optimize.
   The build is about 3 min. A non-root `demo` user is set before `CMD`.
3. First check: `analysis.validate_params` with 1 trial on the flat run took 27 s. The figure
   scripts need `*_validation_trajectories.npz`, which are not tracked. The demo therefore
   re-runs validation into copies of the run dirs under `DEMO_OUT`.
4. The first full demo run failed in the CMA-ES smoke step. With `MUJOCO_GL=disable`, the
   optimizer's video recording of the best rollouts crashed:
   `AttributeError: module 'mujoco.gl_context' has no attribute 'GLContext'`.
   Fix: install `libegl1 libegl-mesa0 libgl1-mesa-dri` and set `MUJOCO_GL=egl`. Mesa then renders
   on CPU, and the smoke run writes `rank_01_scene1_f10.mp4`.
5. The second run reached PASS on flat and steps, but all 60 rough trials "crashed":
   `Error opening file '/home/sman/Work/CMU/Research/LEGO-milliquad-mujoco/milliquad_opt/robots/quad/scene_1_rough.png'`.
   All four `*_rough.xml` files hard-code the authors' absolute path to the heightfield PNG.
   Fix, without touching tracked files: the image symlinks
   `/home/sman/Work/CMU/Research/LEGO-milliquad-mujoco -> /workspace/milliquad`. After that,
   120 rough trials ran with 0 crashes.
6. With the script default of 5 trials per condition, the mean errors were 7.5 % (flat) and
   16.3 % (steps). The bundled validation CSVs have 10 trials per condition (160/120/120 rows).
   The paper's figure scripts keep the 3 (flat, steps) or 5 (rough) of those that are closest to
   the experiment. With 10 trials the errors became 6.4 % and 12.5 %, close to the paper's 6.1 %
   and 11.8 %. The demo default is therefore `DEMO_TRIALS=10`.
7. `docker/summarize.py` imports the upstream figure modules and reuses their NPZ recompute,
   gating and trial-selection code. It prints:
   - the Table I check against `optimization_bests.csv` and `multi_optimization_results.csv`;
   - a comparison of seeds and jitter with the bundled CSVs;
   - per-condition experimental vs. simulated speeds with the mean relative error;
   - the COT table.

   PASS requires all of the following:
   - Table I matches within 1 %.
   - The flat and step errors are at most twice the paper's values.
   - The WR flat 30 Hz COT is within 0.1 of 0.45.
   - The rough-terrain simulation produces valid trials.
8. Cosmetic fix: the figures use "TeX Gyre Pagella". Debian's `fonts-texgyre` installs it under
   `/usr/share/texmf`, which matplotlib does not scan. The `.otf` files are symlinked into
   `/usr/share/fonts/opentype/tex-gyre`. Directory symlinks are not followed, so each file is
   linked.
9. The final image was rebuilt and the full demo re-run (17-18 min under `--cpus=3`). All
   containers ran with `--cpus=3` and `-e NVIDIA_VISIBLE_DEVICES=void`. `MAKEFLAGS=-j3` is set,
   though nothing is compiled. The optimizer sizes its pool from `os.cpu_count()` (16 here), so
   the CPU limit comes from the `--cpus=3` quota.

## Result

Final run (`docker run --rm --cpus=3 ... -v out:/out -e DEMO_OUT=/out`, 18 m 03 s, final image; identical numbers to the previous run):

```
[demo] smoke run results/20261218T232321_demo_smoke_flat: 16 evaluations logged
Done: 160 trials, 0 crashes, 160 valid      (flat_tg)
Done: 120 trials, 0 crashes, 120 valid      (step_065)
Done: 120 trials, 0 crashes, 120 valid      (rough_tg)
--- Table I: best CMA-ES parameters stored in the canonical runs ---
  16 params x 3 terrains compared; worst relative deviation 0.33% -> MATCH
--- Regenerated validation trials vs. bundled upstream CSV ---
  [flat] 160 trials regenerated (0 crashed), bundled CSV has 160; identical seed+jitter: 160/160
  [step] 120 trials regenerated (0 crashed), bundled CSV has 120; identical seed+jitter: 120/120
  [rough] 120 trials regenerated (0 crashed), bundled CSV has 120; identical seed+jitter: 120/120
  [flat]  robot  freq   exp_mean   sim_mean   rel_err
           L2     30Hz     179.6      177.2     1.3%
           WR     30Hz     450.3      389.6    13.5%
  [flat] mean velocity error over 15 conditions: 6.4%  (paper: 6.1%)
  [flat] experimental WR @30 Hz = 450.3 mm/s (paper: 449.3)
  [step] mean velocity error over 10 conditions: 12.5%  (paper: 11.8%)
  [step] experimental L2 @30 Hz = 109.8 mm/s (paper: 160.8)
  [rough] mean velocity error over 12 conditions: 26.8%
  [rough] experimental L2 @30 Hz = 128.9 +- 0.27 mm/s (paper: 128.9 +- 0.27)
--- Fig. 7 cost of transport (simulation, selected trials, mean) ---
  [flat ] L1  10Hz=0.89  20Hz=1.14  30Hz=1.66  50Hz=2.73
  [flat ] L2  10Hz=0.88  20Hz=0.92  30Hz=0.96  50Hz=1.59
  [flat ] L4  10Hz=0.49  20Hz=0.60  30Hz=0.65  50Hz=1.04
  [flat ] WR  10Hz=0.17  20Hz=0.29  30Hz=0.45
  WR flat @30 Hz COT = 0.448  (paper: 0.45)
--- Checks ---
  Table I parameters match:                  True
  mean vel. error flat/step within 2x paper:  True (6.4% / 12.5% vs 6.1% / 11.8%)
  WR flat 30 Hz COT within 0.1 of 0.45:       True (0.448)
  rough terrain simulated (valid trials):     True (mean vel. error 26.8%, not stated in the paper)
[demo] RESULT: PASS
```

The paper's trends are reproduced. On flat ground COT rises with frequency and falls with spoke
count, and WR has the lowest COT. On steps, L2 has the best speed-to-COT trade-off.

`fig3_megacomposite_nocot_065.png` was compared by eye with Fig. 3 on page 5 of the bundled PDF:
- All velocity and pitch panels have the same shapes and magnitudes. Flat WR peaks at about
  390 mm/s at 30 Hz in simulation; flat pitch for L1 grows to about 12 degrees.
- Simulated failure counts differ slightly:
  - steps WR: 2 and 3 failures at 10 and 20 Hz here, vs. 3 and 2 in the paper;
  - rough WR at 30 Hz: 2 here, vs. 1 in the paper;
  - rough L4 at 50 Hz: no failure here, vs. 1 in the paper.

The figure `milliquad_opt/plots/20260303_megacomposite_nocot_065.png` tracked in the repo is an
older version: its flat WR 50 Hz reaches about 700 mm/s. It does not match the paper. The
regenerated figure does.

## How to reproduce

```bash
git clone -b osrr-replication https://github.com/OpenSourceRoboticsRepos/robomechanics__milliquad_real-to-sim.git
cd robomechanics__milliquad_real-to-sim
docker build --progress=plain -t osrr/robomechanics__milliquad_real-to-sim:demo .
mkdir -p out && chmod 777 out
docker run --rm --cpus=3 -e NVIDIA_VISIBLE_DEVICES=void -v "$PWD/out:/out" -e DEMO_OUT=/out \
  osrr/robomechanics__milliquad_real-to-sim:demo
# outputs: out/plots/fig3_megacomposite_nocot_065.png, out/plots/fig7_cot_065.png,
#          out/results/<run>/<ts>_validation_{trajectories.npz,trials.csv}, out/results/<ts>_demo_smoke_flat/
```

Options:
- `-e DEMO_SKIP_SMOKE=1` skips the CMA-ES smoke run.
- `-e DEMO_TRIALS=1` is a 2-minute plumbing check. It prints RESULT: FAIL by design, because the
  paper's closest-to-experiment trial selection needs 10 trials.

## Limitations / notes

- The full CMA-ES optimisation (4800 evaluations per terrain, hours each) was not re-run. Only one
  16-evaluation generation was run. The demo validates the paper's stored best parameters, and
  those reproduce the figures.
- The paper's mean velocity errors are computed after keeping the simulated trials closest to the
  experiment: 3 of 10 for flat and steps, 5 of 10 for rough. This selection is described in the
  paper and implemented in the figure scripts, and the demo applies it the same way. Without it,
  the errors are larger (7.5 % and 16.3 % with 5 trials).
- `validate_params` defaults to `--n-trials 5`, while the bundled CSVs (and the paper) use 10.
  Running the README command as written gives slightly worse agreement.
- The text says the experimental L2 step speed reaches 160.8 mm/s at 30 Hz. The repo's step
  extractors give 109.8 mm/s (`extract_step_q60`, used for Fig. 3) or 134.1 mm/s
  (`extract_step`). The Fig. 3(e) points also peak near 130 mm/s, so this number could not be
  traced to the bundled data. The other quoted experimental numbers match the extractors:
  - flat WR 30 Hz: 450.3 vs. 449.3 mm/s;
  - rough L2 30 Hz: 128.9 +- 0.27 mm/s.
- No rough-terrain velocity error is stated in the paper. Here it is 26.8 %, which fits the
  paper's remark that the largest discrepancies occur on rough terrain.
- Upstream issues worth reporting:
  - the `*_rough.xml` heightfield `file=` attributes hold absolute author paths (relative
    `file="scene_1_rough.png"` would work);
  - `validate_params` defaults to 5 trials, while the bundled results use 10;
  - the tracked megacomposite PNG is stale.
- The simulation is deterministic: two runs with the same trial count gave identical numbers.

## Reviewer note (2026-12-19)
Verified against the final run log: the trial lines (400/400 regenerated trials, 0 crashed, seeds+jitter identical to bundled CSVs), the error lines (velocity error 6.4% flat, 12.5% steps), the COT line (WR flat 30 Hz COT 0.448), and the closing `[demo] RESULT: PASS`. Paper values checked in the bundled Milliquad_Paper_Final.pdf (pdftotext): abstract "COT = 0.45", conclusion "mean velocity error of 6.1 % on flat terrain and 11.8 % on steps", and "reaching a maximum speed of 160.8 mm s−1 at 30 Hz" for L2 on steps, which the repo's step data (109.8 or 134.1 mm/s) does not reproduce. Hard-coded `/home/sman/...` heightfield paths confirmed in all four `*_rough.xml`. Success stands, with this scope: the paper's sim-vs-real validation was re-simulated from the stored CMA-ES best parameters; the full 4800-evaluation CMA-ES optimisation was not re-run (smoke generation only), analogous to evaluating pretrained weights.
