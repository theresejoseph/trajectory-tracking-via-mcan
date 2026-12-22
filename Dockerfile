# Replication image for "Trajectory Tracking via Multiscale Continuous Attractor
# Networks" (IROS 2023). CPU only, no display needed.
#
# Build:
#   docker build -t mcan:demo .
# Run Table I (all 47 trajectories, single-scale and multiscale; about an hour):
#   docker run --rm mcan:demo
# Only one row of Table I (a few minutes):
#   docker run --rm mcan:demo python docker/run_demo.py table1 Tokyo
# Other stages (see docker/run_demo.py):
#   docker run --rm mcan:demo python docker/run_demo.py bundled
#   docker run --rm mcan:demo python docker/run_demo.py sweep
#   docker run --rm mcan:demo python docker/run_demo.py simulator
#   docker run --rm mcan:demo python docker/run_demo.py ga
# Keep the simulated trajectories and the plots:
#   mkdir -p out && chmod 777 out
#   docker run --rm -v "$PWD/out:/out" -e DEMO_OUT=/out mcan:demo
FROM python:3.10-slim-bookworm

COPY docker/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt

WORKDIR /mcan
COPY Scripts/*.py Scripts/
COPY Datasets/CityScaleSimulatorMaps/*.png Datasets/CityScaleSimulatorMaps/
COPY Datasets/CityScaleSimulatorPaths Datasets/CityScaleSimulatorPaths
COPY Datasets/CityScaleSimulatorVelocities Datasets/CityScaleSimulatorVelocities
COPY Datasets/kittiOdometryPoses Datasets/kittiOdometryPoses
COPY Datasets/kittiVelocities Datasets/kittiVelocities
COPY Results Results
COPY docker/run_demo.py docker/run_demo.py

# One BLAS thread per worker process; the demo runs DEMO_JOBS workers.
ENV MPLBACKEND=Agg \
    OMP_NUM_THREADS=1 \
    OPENBLAS_NUM_THREADS=1 \
    PYTHONUNBUFFERED=1 \
    DEMO_JOBS=3

RUN useradd --create-home demo
USER demo
CMD ["python", "docker/run_demo.py", "table1"]
