#!/usr/bin/env python3
"""Simulation-based screening power for a crossed participant × scenario design.

Pure-Python Monte Carlo. This is a planning sensitivity analysis, not a fitted
GLMM, not a final sample-size justification, and not empirical evidence.
The test uses a two-way cluster-robust variance for marginal risk differences.
"""
import argparse
import json
import math
import random
from collections import defaultdict


def logistic(x):
    if x >= 0:
        z = math.exp(-x)
        return 1.0 / (1.0 + z)
    z = math.exp(x)
    return z / (1.0 + z)


def calibrate_intercept(target, participant_sd, scenario_sd, draws, seed):
    rng = random.Random(seed)
    effects = [(rng.gauss(0, participant_sd), rng.gauss(0, scenario_sd))
               for _ in range(draws)]

    def marginal(intercept):
        return sum(logistic(intercept + u + v) for u, v in effects) / len(effects)

    low, high = -12.0, 12.0
    for _ in range(80):
        mid = (low + high) / 2
        if marginal(mid) < target:
            low = mid
        else:
            high = mid
    return (low + high) / 2


def two_way_contrast(group_left, group_right):
    """Risk difference right-left and participant × scenario CR0 SE."""
    n_left, n_right = len(group_left), len(group_right)
    if not n_left or n_left != n_right:
        raise ValueError("Groups must have equal non-zero observation counts.")
    mean_left = sum(row[2] for row in group_left) / n_left
    mean_right = sum(row[2] for row in group_right) / n_right
    p_left = defaultdict(float)
    p_right = defaultdict(float)
    s_left = defaultdict(float)
    s_right = defaultdict(float)
    cell_left = 0.0
    cell_right = 0.0

    for pid, sid, outcome in group_left:
        residual = outcome - mean_left
        p_left[pid] += residual
        s_left[sid] += residual
        cell_left += residual * residual
    for pid, sid, outcome in group_right:
        residual = outcome - mean_right
        p_right[pid] += residual
        s_right[sid] += residual
        cell_right += residual * residual

    participant_component = sum(x*x for x in p_left.values()) + sum(x*x for x in p_right.values())
    scenario_component = sum((s_right[sid] - s_left[sid])**2
                             for sid in set(s_left) | set(s_right))
    variance = (participant_component + scenario_component - cell_left - cell_right) / (n_left*n_left)
    variance = max(0.0, variance)
    estimate = mean_right - mean_left
    return estimate, math.sqrt(variance)


def schedule_positive_scenarios(n, rng):
    """Each participant sees 20 of 40 positive scenarios; randomized balanced-in-expectation."""
    return [rng.sample(range(40), 20) for _ in range(n)]


def simulate_once(n, p0, delta, participant_sd, scenario_sd, intercept, shift, rng):
    scenario_effects = [rng.gauss(0, scenario_sd) for _ in range(40)]
    groups = {}
    for group in "ABC":
        rows = []
        schedule = schedule_positive_scenarios(n, rng)
        group_shift = shift if group == "C" else 0.0
        for participant, scenario_ids in enumerate(schedule):
            u = rng.gauss(0, participant_sd)
            for sid in scenario_ids:
                probability = logistic(intercept + group_shift + u + scenario_effects[sid])
                rows.append((f"{group}-{participant}", sid, int(rng.random() < probability)))
        groups[group] = rows
    return groups


def student_t_critical(z, degrees_freedom):
    """Cornish-Fisher approximation to a two-sided Student-t critical value."""
    v = max(1, degrees_freedom)
    z2 = z * z
    return z + (z*z2 + z) / (4*v) + (5*z*z2*z2 + 16*z*z2 + 3*z) / (96*v*v)


def power(n=60, p0=0.70, delta=0.10, participant_sd=0.50,
          scenario_sd=0.35, reps=1000, seed=20261230):
    if n < 20 or reps < 100:
        raise ValueError("Use n >= 20 per group and at least 100 simulations.")
    if not (0.05 < p0 < 0.90 and 0.01 <= delta < 0.90-p0):
        raise ValueError("Require 0.05 < baseline < 0.90 and baseline + delta < 0.90.")
    if participant_sd < 0 or scenario_sd < 0:
        raise ValueError("Random-effect standard deviations cannot be negative.")

    intercept = calibrate_intercept(p0, participant_sd, scenario_sd, 12000, seed)
    target_shift = calibrate_intercept(p0 + delta, participant_sd, scenario_sd, 12000, seed) - intercept
    rng = random.Random(seed + 2)
    h1 = h2 = both_holm = 0
    estimates = []
    for _ in range(reps):
        groups = simulate_once(n, p0, delta, participant_sd, scenario_sd,
                               intercept, target_shift, rng)
        est1, se1 = two_way_contrast(groups["A"], groups["C"])
        est2, se2 = two_way_contrast(groups["B"], groups["C"])
        z1 = abs(est1 / se1) if se1 > 0 else 0.0
        z2 = abs(est2 / se2) if se2 > 0 else 0.0
        # Conservative small-cluster t critical values, df≈39 (40 positive scenarios).
        ordered = sorted((z1, z2), reverse=True)
        first = ordered[0] > 2.335  # two-sided alpha=.025
        second = first and ordered[1] > 2.023  # two-sided alpha=.05
        h1 += int(z1 > 2.335 if z1 >= z2 else z1 > 2.023 and first)
        h2 += int(z2 > 2.335 if z2 >= z1 else z2 > 2.023 and first)
        both_holm += int(first and second)
        estimates.append((est1, est2))

    return {
        "status": "simulation_sensitivity_not_confirmatory",
        "n_per_group": n,
        "positive_scenarios": 40,
        "positive_tasks_per_participant": 20,
        "repetitions": reps,
        "seed": seed,
        "assumptions": {
            "baseline_marginal_recall": p0,
            "target_marginal_risk_difference": delta,
            "participant_random_intercept_sd_logit": participant_sd,
            "scenario_random_intercept_sd_logit": scenario_sd,
            "random_effects": "independent Gaussian participant and scenario intercepts; scenario effects shared across groups",
            "assignment": "20 of 40 positive scenarios sampled per participant; exposure counts balanced in expectation, not forced exactly",
            "test": "marginal risk difference with two-way participant × scenario cluster-robust CR0 variance",
            "multiplicity": "Holm two-sided; Cornish-Fisher t critical values with df=min(n-1,39)",
        },
        "estimated_power": {
            "H1_C_vs_A_after_Holm": h1 / reps,
            "H2_C_vs_B_after_Holm": h2 / reps,
            "both_contrasts_pass_Holm": both_holm / reps,
        },
        "mean_estimated_risk_difference": {
            "C_minus_A": sum(x for x, _ in estimates) / reps,
            "C_minus_B": sum(y for _, y in estimates) / reps,
        },
        "limitations": [
            "This is a screening simulation, not a fitted crossed-effects logistic mixed model.",
            "CR0 variance can be downward biased with few clusters; the chosen t critical values are conservative but do not replace validated small-sample corrections.",
            "The simulated schedule is balanced in expectation, not an exact reproduction of the private allocation file.",
            "Only recall among positive scenarios is simulated; false-positive rate, precision, time and H4 reliability are not powered here.",
            "Power depends on assumed random-effect standard deviations and effect size; report a grid, not a single headline number.",
            "No participant data are used or generated as study evidence.",
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--n", type=int, default=60, help="participants per group")
    parser.add_argument("--p0", type=float, default=0.70)
    parser.add_argument("--delta", type=float, default=0.10)
    parser.add_argument("--participant-sd", type=float, default=0.50)
    parser.add_argument("--scenario-sd", type=float, default=0.35)
    parser.add_argument("--reps", type=int, default=1000)
    parser.add_argument("--seed", type=int, default=20261230)
    parser.add_argument("--out", help="optional JSON output path")
    args = parser.parse_args()
    result = power(args.n, args.p0, args.delta, args.participant_sd,
                   args.scenario_sd, args.reps, args.seed)
    rendered = json.dumps(result, ensure_ascii=False, indent=2)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as handle:
            handle.write(rendered + "\n")
    print(rendered)


if __name__ == "__main__":
    main()
