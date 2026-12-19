# Milliquad real-to-sim (IROS 2026) replication image -- CPU only, MuJoCo + CMA-ES, no GPU needed.
#
# Build:
#   docker build --progress=plain -t osrr/robomechanics__milliquad_real-to-sim:demo .
# Default demo (Table I check, CMA-ES smoke generation, jittered validation of the three
# canonical parameter sets, paper Fig. 3 / Fig. 7 regenerated, numbers compared to the paper):
#   docker run --rm --cpus=3 --name osrr_milliquad -e NVIDIA_VISIBLE_DEVICES=void \
#     -v "$PWD/out:/out" -e DEMO_OUT=/out osrr/robomechanics__milliquad_real-to-sim:demo
# Quick plumbing check (1 jittered trial per condition, no smoke run; prints RESULT: FAIL because
# the paper picks the 3 (flat/step) or 5 (rough) of 10 trials closest to the experiment):
#   ... -e DEMO_TRIALS=1 -e DEMO_SKIP_SMOKE=1 osrr/robomechanics__milliquad_real-to-sim:demo
# Upstream commands (README) run from /workspace/milliquad/milliquad_opt, e.g.:
#   docker run --rm -e NVIDIA_VISIBLE_DEVICES=void osrr/robomechanics__milliquad_real-to-sim:demo \
#     bash -c "cd milliquad_opt && python optimizer.py --terrain flat_tg --n-calls 16 --scenes scene1 --freqs 10 --suffix smoke_flat"
FROM python:3.12-slim-bookworm

RUN apt-get update && apt-get install -y --no-install-recommends \
        libegl1 libegl-mesa0 libgl1 libgl1-mesa-dri libglib2.0-0 fonts-texgyre \
    && rm -rf /var/lib/apt/lists/* \
    && mkdir -p /usr/share/fonts/opentype/tex-gyre \
    && ln -s /usr/share/texmf/fonts/opentype/public/tex-gyre/*.otf /usr/share/fonts/opentype/tex-gyre/
COPY --from=ghcr.io/astral-sh/uv:0.8.17 /uv /usr/local/bin/uv

ENV UV_PROJECT_ENVIRONMENT=/opt/venv UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never \
    PATH=/opt/venv/bin:$PATH PYTHONUNBUFFERED=1 MPLBACKEND=Agg MUJOCO_GL=egl \
    OMP_NUM_THREADS=1 MAKEFLAGS=-j3
WORKDIR /workspace/milliquad
# dependencies first (cached layer), from the upstream lock file
COPY pyproject.toml uv.lock README.md .python-version ./
RUN uv sync --frozen --no-install-project --no-dev
COPY . .
RUN python -c "import mujoco, cma, scipy, matplotlib; print('mujoco', mujoco.__version__, 'cma', cma.__version__)"

# rough-terrain scenes reference their heightfield PNGs by the authors' absolute path
RUN mkdir -p /home/sman/Work/CMU/Research \
    && ln -s /workspace/milliquad /home/sman/Work/CMU/Research/LEGO-milliquad-mujoco
RUN useradd -m -u 1000 demo && chown -R demo:demo /workspace/milliquad
USER demo
CMD ["bash", "docker/run_demo.sh"]
