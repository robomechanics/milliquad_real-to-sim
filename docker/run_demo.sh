#!/usr/bin/env bash
# Headless, CPU-only demo of the Milliquad real-to-sim pipeline.
#  1. CMA-ES smoke generation (README "Smoke test": 16 evaluations, scene1 @ 10 Hz, flat terrain).
#  2. Jittered validation of the three canonical parameter sets (paper Table I) with
#     analysis.validate_params -> trajectories NPZ + trial CSV (the NPZs are not tracked upstream).
#  3. Paper Fig. 3 (velocity + pitch) and Fig. 7 (COT) regenerated from those NPZs.
#  4. docker/summarize.py compares Table I, velocity errors and COT with the paper.
# Env: DEMO_OUT (output dir, default: a new temp dir), DEMO_TRIALS (jittered trials per
# condition, default 10 as in the bundled validation CSVs), DEMO_SKIP_SMOKE=1 to skip step 1.
set -euo pipefail
cd "$(dirname "$0")/../milliquad_opt"

OUT="${DEMO_OUT:-$(mktemp -d -t milliquad_demo.XXXXXX)}"
TRIALS="${DEMO_TRIALS:-10}"
mkdir -p "$OUT/results" "$OUT/plots"
echo "[demo] output dir: $OUT  (trials per condition: $TRIALS)"
python -c "import mujoco, cma; print('[demo] mujoco', mujoco.__version__, '| cma', cma.__version__)"

FLAT=20260303T192801_flat_tg
STEP=20260303T151416_step_065gate
ROUGH=20260303T224229_rough_tg

status=0
if [ "${DEMO_SKIP_SMOKE:-0}" != "1" ]; then
    echo "[demo] === 1. CMA-ES smoke generation (flat_tg, scene1 @ 10 Hz, 16 evals) ==="
    before=$(ls results)
    python optimizer.py --terrain flat_tg --n-calls 16 --scenes scene1 --freqs 10 \
        --suffix demo_smoke_flat 2>&1 | grep -v findfont | tail -n 15
    new=$(comm -13 <(echo "$before") <(ls results) | head -n 1)
    if [ -n "$new" ] && [ -s "results/$new/optimization_bests.csv" ]; then
        n=$(($(wc -l < "results/$new/multi_optimization_results.csv") - 1))
        echo "[demo] smoke run results/$new: $n evaluations logged"
        mv "results/$new" "$OUT/results/"
    else
        echo "[demo] smoke run produced no results"; status=1
    fi
fi

echo "[demo] === 2. Jittered validation of the canonical parameter sets ==="
for spec in "$FLAT:flat_tg" "$STEP:step_065" "$ROUGH:rough_tg"; do
    dir=${spec%%:*}; terrain=${spec##*:}
    rm -rf "${OUT:?}/results/$dir"
    cp -r "results/$dir" "$OUT/results/$dir"
    python -m analysis.validate_params "$OUT/results/$dir" --terrain "$terrain" \
        --n-trials "$TRIALS" --csv 2>&1 | grep -v findfont | grep -E "Validating|Terrain|Done:|Trajectories|CSV"
done

echo "[demo] === 3. Paper figures ==="
python -m analysis.20260303_plot_megacomposite_nocot_065 --no-show \
    --output "$OUT/plots/fig3_megacomposite_nocot_065.png" \
    "$OUT/results/$FLAT" "$OUT/results/$STEP" "$OUT/results/$ROUGH" 2>&1 | grep -v findfont
python -m analysis.plot_cot_065 --no-show --output "$OUT/plots/fig7_cot_065.png" \
    "$OUT/results/$FLAT" "$OUT/results/$STEP" "$OUT/results/$ROUGH" 2>&1 | grep -v findfont

echo "[demo] === 4. Comparison with the paper ==="
python ../docker/summarize.py "$OUT/results/$FLAT" "$OUT/results/$STEP" "$OUT/results/$ROUGH" \
    2>&1 | grep -v findfont || status=1

ls -1 "$OUT/plots"
if [ "$status" -eq 0 ]; then echo "[demo] RESULT: PASS"; else echo "[demo] RESULT: FAIL"; fi
exit "$status"
