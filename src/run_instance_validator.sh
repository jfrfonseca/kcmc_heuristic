#!/bin/sh

rm -rf /data/isomorphism_validation.csv
rm -rf /data/instances_validated.csv

# Run the isomorphism validator
/app/isomorphism_validator /data/instances.csv > /data/isomorphism_validation.csv

# Read the instances from the CSV file (format them as space-separated parameters)
# Pipe the formatted instances to the instance validator
# Pipe the validation results to the output file
sed -e 's/^KCMC//' \
    -e 's/END$//' \
    -e 's/;/ /g' \
    -e 's/[|()]//g' \
    -e 's/[KCMEND]/ /g' \
    -e 's/[[:space:]]\+/ /g' -e 's/^ //; s/ $//' \
    /data/instances.csv \
    | parallel --colsep ' ' --keep-order --halt soon,fail=1 -L1 /app/instance_validator {1} {2} {3} {4} {5} {6} {7} {8} {9} \
    > /data/instances_validated.csv
