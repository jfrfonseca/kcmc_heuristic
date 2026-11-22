#!/bin/sh
set -eu

# Check if the input file is here
if [ ! -r /data/instances.csv ]; then
    echo "Missing readable input file: /data/instances.csv" >&2
    exit 1
fi

# Remove the output file
rm -f /data/heuristics_results.tsv

# Insert the header
echo "instance_key	kcmc_k	kcmc_m	pre_heuristic	cpu_time	sol_size	mcon_sol_size	solution	is_valid" > /output/heuristics_results.tsv

# Format instances as command-line parameters, run them in parallel, and save the results
sed -e 's/^KCMC//' \
    -e 's/END$//' \
    -e 's/;/ /g' \
    -e 's/[|()]//g' \
    -e 's/[KCMEND]/ /g' \
    -e 's/[[:space:]]\+/ /g' -e 's/^ //; s/ $//' \
    /data/instances.csv \
    | parallel --colsep ' ' --keep-order --halt soon,fail=1 -L1 /app/heuristics {1} {2} {3} {4} {5} {6} {7} {8} {9} \
    >> /data/heuristics_results.tsv
