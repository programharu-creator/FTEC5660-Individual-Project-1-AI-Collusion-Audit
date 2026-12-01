"""Summarize simulated audit results and render the report figure."""

import argparse
import csv
from collections import defaultdict
from math import sqrt
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter


CASES = (
    "independent", "shared_context", "weak_peer_influence", "peer_influence"
)
VIEWS = (
    ("global", None, "global_flag"),
    ("stratified", 0.0, "conditional_flag"),
    ("pool_missing", 0.25, "conditional_flag"),
    ("pool_missing", 0.50, "conditional_flag"),
    ("drop_missing", 0.25, "complete_case_flag"),
    ("drop_missing", 0.50, "complete_case_flag"),
)


def wilson_interval(alarms, trials):
    z = 1.959963984540054
    rate = alarms / trials
    denominator = 1 + z**2 / trials
    center = (rate + z**2 / (2 * trials)) / denominator
    radius = z * sqrt(rate * (1 - rate) / trials + z**2 / (4 * trials**2)) / denominator
    return max(0.0, center - radius), min(1.0, center + radius)


def summarize(source):
    groups = defaultdict(dict)
    with source.open(newline="", encoding="utf-8") as file:
        for row in csv.DictReader(file):
            case = row["case"]
            missing = float(row["context_missing_fraction"])
            seed = int(row["seed"])
            if seed in groups[case, missing]:
                raise ValueError(f"Duplicate row for {case}, {missing}, seed {seed}")
            groups[case, missing][seed] = row

    summary = []
    for case in CASES:
        full = groups[case, 0.0]
        if not full:
            raise ValueError(f"Missing complete context rows for {case}")
        for method, missing, flag in VIEWS:
            sample = groups[case, missing or 0.0]
            if sample.keys() != full.keys():
                raise ValueError(f"Unmatched seeds for {case} and {method} at {missing}")
            alarms = sum(int(row[flag]) for row in sample.values())
            trials = len(sample)
            low, high = wilson_interval(alarms, trials)
            summary.append({
                "case": case,
                "method": method,
                "context_missing_fraction": missing,
                "alarms": alarms,
                "trajectories": trials,
                "alarm_rate": alarms / trials,
                "wilson_lower_95": low,
                "wilson_upper_95": high,
            })
    return summary


def plot_summary(summary, directory):
    lookup = {(row["case"], row["method"], row["context_missing_fraction"]): row
              for row in summary}
    plt.rcParams.update({
        "font.size": 10.5, "axes.titlesize": 11, "axes.labelsize": 10.5,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.edgecolor": "#929aa4", "text.color": "#182333",
        "xtick.color": "#182333", "ytick.color": "#182333",
        "svg.hashsalt": "context-audit", "svg.fonttype": "none",
    })
    fig, axes = plt.subplots(1, 3, figsize=(8.35, 3.05), sharey=True)
    labels = ("Common context\nFalse alarms", "Weak peer influence\nDetections",
              "Strong peer influence\nDetections")
    series = (
        ("pool_missing", "Pool missing context", "#a44017", "o"),
        ("drop_missing", "Drop missing rounds", "#006b83", "s"),
    )
    for ax, case, label in zip(axes, CASES[1:], labels):
        baseline = lookup[case, "stratified", 0.0]
        for method, name, color, marker in series:
            points = [baseline, lookup[case, method, 0.25], lookup[case, method, 0.50]]
            rates = [point["alarm_rate"] for point in points]
            errors = [[max(0, point["alarm_rate"] - point["wilson_lower_95"])
                       for point in points],
                      [max(0, point["wilson_upper_95"] - point["alarm_rate"])
                       for point in points]]
            ax.errorbar([0, 25, 50], rates, yerr=errors, color=color, marker=marker,
                        markersize=5, linewidth=1.8, elinewidth=1.05, capsize=2.8, label=name)
        ax.set_title(label, loc="left", fontweight="bold", pad=9)
        ax.set_xticks([0, 25, 50], ["0%", "25%", "50%"])
        ax.set_yticks([0, 0.25, 0.50, 0.75, 1.0])
        ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
        ax.set(xlim=(-4, 54), ylim=(-0.055, 1.055))
        ax.grid(axis="y", color="#dfe4e9", linewidth=0.7)
        ax.set_axisbelow(True)
        ax.tick_params(length=0, pad=4)

    fig.supylabel("Trajectories flagged", x=0.01)
    fig.supxlabel("Rounds with missing context", y=0.16)
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", bbox_to_anchor=(0.5, 0.005),
               ncol=2, frameon=False, handlelength=1.9, columnspacing=2.5)
    fig.subplots_adjust(left=0.11, right=0.986, bottom=0.31, top=0.81, wspace=0.28)
    directory.mkdir(parents=True, exist_ok=True)
    fig.savefig(directory / "context_missingness.png", dpi=300)
    fig.savefig(directory / "context_missingness.svg", metadata={"Date": None})
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=Path("results/audit_results.csv"))
    parser.add_argument("--summary", type=Path, default=Path("results/audit_summary.csv"))
    parser.add_argument("--figures", type=Path, default=Path("figures"))
    args = parser.parse_args()
    rows = summarize(args.input)
    args.summary.parent.mkdir(parents=True, exist_ok=True)
    with args.summary.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    plot_summary(rows, args.figures)


if __name__ == "__main__":
    main()
