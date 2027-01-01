FROM python:3.12-slim
ENV OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 HOME=/tmp
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends octave \
    && rm -rf /var/lib/apt/lists/* \
    && octave-cli --no-init-file --no-history --quiet --eval "assert(1+1 == 2); disp(version)"
COPY requirements.txt /tmp/requirements.txt
RUN python -m pip install --no-cache-dir --disable-pip-version-check --only-binary=:all: -r /tmp/requirements.txt \
    && python -m pip check
WORKDIR /app
COPY --chmod=0444 project_analysis.py build_demo.py /app/
USER 65532:65532
