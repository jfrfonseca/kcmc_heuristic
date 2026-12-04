# USING PYTHON 3.13
# USING DEBIAN 12 "BOOKWORM" OS (SLIM VERSION)
FROM gurobi/python:14.0.0_3.13

# INSTALL DEPS & CLEANUP
RUN apt -y update \
 && apt install -y build-essential cmake parallel \
 && apt -y autoremove && rm -rf /var/lib/apt/lists/*

WORKDIR /app
