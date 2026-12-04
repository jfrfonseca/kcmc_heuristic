# USING PYTHON 3.13
# USING DEBIAN 12 "BOOKWORM" OS (SLIM VERSION)
FROM gurobi/python:14.0.0_3.13

# INSTALL DEPS & CLEANUP
RUN apt -y update \
 && apt install -y build-essential cmake parallel \
 && apt -y autoremove && rm -rf /var/lib/apt/lists/* \
 && pip install --no-cache-dir \
  --upgrade pandas google-cloud-storage

COPY ./builds/instance_visualizer /app/instance_visualizer
COPY ./data/instances.csv /data/instances.csv
COPY ./data/heuristics_results.tsv /data/heuristics_results.tsv
COPY ./src/*.py /app/
COPY ./src/*.sh /app/

RUN chmod +x /app/*.sh /app/instance_visualizer

COPY ./kcmc_ze_2026.gurobi.lic /opt/gurobi/gurobi.lic
ENV GRB_LICENSE_FILE=/opt/gurobi/gurobi.lic

WORKDIR /app
