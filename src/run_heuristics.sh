#!/bin/sh
set -eu

# Remove the output file
rm -f /output/heuristics_results.tsv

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
    | xargs -r -L1 /app/heuristics \
    >> /output/heuristics_results.tsv
