#!/bin/sh

rm -rf /data/heuristics_results.tsv

# Read the instances from the CSV file (format them as space-separated parameters)
# Pipe the formatted instances to the instance validator
# Pipe the validation results to the output file
sed -e 's/^KCKC//' \
    -e 's/END$//' \
    -e 's/;/ /g' \
    -e 's/[|()]//g' \
    -e 's/[KCMEND]/ /g' \
    -e 's/[[:space:]]\+/ /g' -e 's/^ //; s/ $//' \
    /data/instances.csv \
    | parallel --colsep ' ' --keep-order --halt soon,fail=1 -L1 /app/heuristics {1} {2} {3} {4} {5} {6} {7} {8} {9} \
    > /data/heuristics_results.tsv
