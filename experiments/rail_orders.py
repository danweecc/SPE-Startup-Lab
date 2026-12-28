"""Enumerate dependency-compatible arrival orders and charged-drain cases."""
import csv
import sys
from aux_sequence import cold_orders, reference_cases


if __name__ == "__main__":
    with open(sys.argv[1], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow("sequence stage command bias exposure".split())
        for order, stage, state in cold_orders():
            w.writerow(["/".join(order), stage, *state.record()])
        for name, state in reference_cases().items():
            w.writerow(["case", name, *state.record()])
