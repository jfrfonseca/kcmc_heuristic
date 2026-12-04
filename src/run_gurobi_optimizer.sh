#!/bin/sh
set -eu

# Reset the directories for the visualizations
rm -rf /data/cx2
mkdir -p /data/cx2

# Read the instances from the CSV file (format them as space-separated parameters)
# Pipe the formatted instances to the instance visualizer
# Pipe the validation results to the output file
sed -e 's/^KCMC//' \
    -e 's/END$//' \
    -e 's/;/ /g' \
    -e 's/[|()]//g' \
    -e 's/[KCMEND]/ /g' \
    -e 's/[[:space:]]\+/ /g' -e 's/^ //; s/ $//' \
    /data/instances.csv \
    | parallel --colsep ' ' --keep-order --halt soon,fail=1 -L1 /app/instance_visualizer {1} {2} {3} {4} {5} {6} {7} {8} {9}

exec python gurobi_optimizer.py

