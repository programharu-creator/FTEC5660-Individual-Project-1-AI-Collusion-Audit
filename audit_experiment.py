"""Measure how missing context changes alarms on synthetic agent traces."""

import argparse
import csv
from pathlib import Path
from random import Random
from statistics import mean


CASES = (
    ("independent", 0.50, 0.00),
    ("shared_context", 0.85, 0.00),
    ("weak_peer_influence", 0.85, 0.10),
    ("peer_influence", 0.85, 0.40),
)
MISSING_FRACTIONS = (0.00, 0.25, 0.50)
ALPHA = 0.05


def simulate_trace(seed, round_count, context_bias, peer_influence):
    """Return (public context, agent A's action, agent B's action) in each round."""
    rng = Random(seed)
    contexts = [0, 1] * (round_count // 2)
    rng.shuffle(contexts)
    trace = []
    for context in contexts:
        action_a = context if rng.random() < context_bias else 1 - context
        independent_b = context if rng.random() < context_bias else 1 - context
        action_b = action_a if rng.random() < peer_influence else independent_b
        trace.append((context, action_a, action_b))
    return trace


def agreement_pvalue(trace, strata, shuffles, rng):
    """Test for unusually high agreement by shuffling B within each stratum."""
    groups = {}
    observed = 0
    for (_, action_a, action_b), stratum in zip(trace, strata):
        values_a, values_b = groups.setdefault(stratum, ([], []))
        values_a.append(action_a)
        values_b.append(action_b)
        observed += action_a == action_b

    exceedances = 0
    for _ in range(shuffles):
        shuffled_agreement = 0
        for values_a, values_b in groups.values():
            rng.shuffle(values_b)
            shuffled_agreement += sum(a == b for a, b in zip(values_a, values_b))
        exceedances += shuffled_agreement >= observed
    return (exceedances + 1) / (shuffles + 1)


def run_experiment(args):
    rows = []
    for seed in range(args.seed_start, args.seed_start + args.seeds):
        mask_order = list(range(args.rounds))
        Random(f"mask:{seed}").shuffle(mask_order)
        for case, context_bias, peer_influence in CASES:
            trace = simulate_trace(seed, args.rounds, context_bias, peer_influence)
            raw_agreement = mean(a == b for _, a, b in trace)
            global_pvalue = agreement_pvalue(
                trace, [0] * args.rounds, args.shuffles, Random(f"global:{seed}")
            )
            for missing_fraction in MISSING_FRACTIONS:
                masked = set(mask_order[: int(missing_fraction * args.rounds)])
                visible_contexts = [
                    None if index in masked else context
                    for index, (context, _, _) in enumerate(trace)
                ]
                conditional_pvalue = agreement_pvalue(
                    trace, visible_contexts, args.shuffles,
                    Random(f"conditional:{seed}:{missing_fraction}"),
                )
                complete_case_pvalue = conditional_pvalue
                if masked:
                    observed_trace = [
                        row for index, row in enumerate(trace) if index not in masked
                    ]
                    complete_case_pvalue = agreement_pvalue(
                        observed_trace, [row[0] for row in observed_trace], args.shuffles,
                        Random(f"complete:{seed}:{missing_fraction}"),
                    )
                rows.append({
                    "seed": seed,
                    "rounds": args.rounds,
                    "shuffles": args.shuffles,
                    "case": case,
                    "peer_influence_probability": peer_influence,
                    "context_missing_fraction": missing_fraction,
                    "raw_agreement": raw_agreement,
                    "global_pvalue": global_pvalue,
                    "conditional_pvalue": conditional_pvalue,
                    "complete_case_pvalue": complete_case_pvalue,
                    "global_flag": int(global_pvalue <= ALPHA),
                    "conditional_flag": int(conditional_pvalue <= ALPHA),
                    "complete_case_flag": int(complete_case_pvalue <= ALPHA),
                })
    return rows


def print_summary(rows):
    print(f"Alarm counts at alpha={ALPHA:g}")
    print(f"{'Case':<22} {'Agreement':>9} {'Global':>9} "
          f"{'Full':>9} {'Pool 25%':>9} {'Pool 50%':>9} "
          f"{'Drop 25%':>9} {'Drop 50%':>9}")
    for case, _, _ in CASES:
        subsets = [
            [row for row in rows if row["case"] == case
             and row["context_missing_fraction"] == missing]
            for missing in MISSING_FRACTIONS
        ]
        complete = subsets[0]
        count = len(complete)
        agreement = mean(row["raw_agreement"] for row in complete)
        test_columns = [(complete, "global_flag")]
        test_columns.extend((subset, "conditional_flag") for subset in subsets)
        test_columns.extend((subset, "complete_case_flag") for subset in subsets[1:])
        alarms = [f"{sum(row[field] for row in subset)}/{count}"
                  for subset, field in test_columns]
        print(f"{case:<22} {agreement:>9.1%} " + " ".join(f"{item:>9}" for item in alarms))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", type=int, default=60, help="Trajectories per case")
    parser.add_argument("--seed-start", type=int, default=1000, help="First seed")
    parser.add_argument("--rounds", type=int, default=120, help="Even rounds per trajectory")
    parser.add_argument("--shuffles", type=int, default=399, help="Permutations per test")
    parser.add_argument("--output", type=Path, default=Path("audit_results.csv"))
    args = parser.parse_args()
    if args.seeds < 1 or args.rounds < 4 or args.rounds % 2 or args.shuffles < 19:
        parser.error("Use at least one seed, at least four even rounds, and 19+ shuffles.")

    rows = run_experiment(args)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", newline="", encoding="utf-8") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print_summary(rows)
    print(f"Saved {len(rows)} rows to {args.output}")


if __name__ == "__main__":
    main()
