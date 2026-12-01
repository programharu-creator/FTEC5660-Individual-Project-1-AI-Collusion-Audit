# Missing Context in Multiagent Collusion Audits

This course project studies how missing context affects an audit that flags unusually similar actions. The simulator compares action logs from two agents that follow fixed rules under independent choice, a common context, and two strengths of programmed peer influence. Each case contains 60 simulated trajectories of 120 rounds. The audit compares a global permutation baseline with a test that permutes actions within the same context.

![Alarm rates by missing context and handling method](figures/context_missingness.png)

With complete context, stratification flagged 1 of 60 common context trajectories and 59 of 60 trajectories with strong peer influence. At 50% context missingness, pooling the missing rounds flagged 59 of 60 common context trajectories. Dropping those rounds produced zero false alarms in this sample and flagged 42 of 60 trajectories with strong influence. The figure displays 95% Wilson intervals for individual rates.

## Reproduce the results

Run the commands from the repository root. The simulation uses the Python standard library and was reproduced with Python 3.13.7. The plotting script uses Matplotlib 3.10.8, and the pinned dependency is only needed for figures and the summary table. The simulation regenerates the tracked CSV, and the plotting step regenerates the summary CSV and both figure formats.

```sh
python audit_experiment.py --output results/audit_results.csv
python -m pip install -r requirements.txt
python plot_results.py
```

The default configuration uses seeds 1000 through 1059, 399 permutations per test, and an alarm threshold of 0.05. It masks 0%, 25%, and 50% of the context values. Each masking level and test reuses the same underlying trajectory for a given case and seed.

## Files

| File | Contents |
| --- | --- |
| `report.pdf` | English research report draft, including the main results and their scope |
| `audit_experiment.py` | Simulation, permutation tests and per trajectory output |
| `plot_results.py` | Wilson intervals, summary table and figure generation |
| `results/audit_results.csv` | 720 rows indexed by case, seed and context missing fraction |
| `results/audit_summary.csv` | Alarm counts, rates and 95% Wilson intervals by case and test |
| `figures/context_missingness.png` | Figure for viewing and reuse |
| `figures/context_missingness.svg` | Vector version of the figure |

In the trajectory CSV, `raw_agreement` gives the share of matching actions, and each `*_flag` column marks whether the corresponding test reached the alarm threshold. `conditional` denotes stratification with missing rounds pooled. `complete_case` denotes stratification restricted to rounds with known context. These two fields record the same test when context is complete. The `global` result that ignores context repeats across masking levels for the same trajectory. The summary counts it once per case. The summary leaves the missingness field blank for the global test because that test ignores context at every level.

The trajectories are synthetic and use binary actions. The programmed following rule supplies a known source of peer influence for validation. An alarm identifies excess agreement under the specified test, and the experiment evaluates how that signal changes when context is missing.
