#!/bin/sh
set -eu

# Check if the input file is here
if [ ! -r /app/instances.csv ]; then
    echo "Missing readable input file: /app/instances.csv" >&2
    exit 1
fi

# Remove the output file
rm -f /output/heuristics_results.tsv

# Format instances as command-line parameters, run them in parallel, and save the results
sed -e 's/^KCMC//' \
    -e 's/END$//' \
    -e 's/;/ /g' \
    -e 's/[|()]//g' \
    -e 's/[KCMEND]/ /g' \
    -e 's/[[:space:]]\+/ /g' -e 's/^ //; s/ $//' \
    /app/instances.csv \
    | xargs --colsep ' ' -L1 /app/heuristics {1} {2} {3} {4} {5} {6} {7} {8} {9} \
    > /output/heuristics_results.tsv
