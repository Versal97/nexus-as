#!/usr/bin/env python3
"""Screening power sensitivity for a crossed participant × scenario design.

This is a planning simulation, not a fitted GLMM, final sample-size justification,
or empirical evidence. It uses a two-way CR0 cluster-robust variance estimate.
"""
import argparse
import json
import math
import random
from collections import defaultdict


def logistic(x):
    if x >= 0:
        z = math.exp(-x)
        return 1.0 / (1.0 + math.exp(-x))
    z = math.exp(x)
    return z / (1.0 + z)


def calibrate_intercept(target, participant_sd, scenario_sd, draws=12000, seed=1):
    rng = random.Random(seed)
    effects = [(rng.gauss(0, participant_sd), rng.gauss(0, scenario_sd))
               for _ in range(draws)]
    low, high = -12.0, 12.0
    for _ in range(80):
        mid = (low + high) / 2
        value = sum(logistic(mid + u + v) for u, v in effects) / draws
        if value < target:
            low = mid
        else:
            high = mid
    return (low + high) / 2


def two_way_contrast(group_left, group_right):
    """Marginal risk difference right-left and participant × scenario CR0 SE."""
    nl, nr = len(group_left), len(group_right)
    if not nl or nl != nr:
        raise ValueError("Groups must have equal non-zero observation counts.")
    ml = sum(row[2] for row in group_left) / nl
    mr = sum(row[2] for row in group_right) / nr
    pl, pr, sl, sr = defaultdict(float), defaultdict(float), defaultdict(float), defaultdict(float)
    ql = qr = 0.0
    for pid, sid, y in group_left:
        e = y - ml
        pl[pid] += e
        sl[sid] += e
        ql += e * e
    for pid, sid, y in group_right:
        e = y - mr
        pr[pid] += e
        sr[sid] += e
        qr += e * e
    participant = sum(x*x for x in pl.values()) + sum(x*x for x in pr.values())
    scenario = sum((sr[sid] - sl[sid])**2 for sid in set(sl) | set(sr))
    variance = max(0.0, (participant + scenario - ql - qr) / (nl * nl))
    return mr - ml, math.sqrt(variance)


def student_t_critical(z, df):
    """Cornish-Fisher approximation to a two-sided Student-t quantile."""
    v = max(1, df)
    z2 = z*z
    return z + (z*z2 + z)/(4*v) + (5*z*z2*z2 + 16*z*z2 + 3*z)/(96*v*v)


def holm_directional_pass(est_a, se_a, est_b, se_b, critical_first, critical_second):
    """Return directional Holm decisions; negative contrasts cannot pass."""
    za = est_a / se_a if se_a > 0 else 0.0
    zb = est_b / se_b if se_b > 0 else 0.0
    ordered = sorted((za, zb), reverse=True)
    first = ordered[0] > critical_first
    second = first and ordered[1] > critical_second
    if za >= zb:
        return za > critical_first, second and zb > critical_second
    return second and za > critical_second, zb > critical_first


def simulate_once(n, intercept, shift, participant_sd, scenario_sd, rng):
    scenario_effects = [rng.gauss(0, scenario_sd) for _ in range(40)]
    groups = {}
    for group in "ABC":
        rows = []
        for participant in range(n):
            u = rng.gauss(0, participant_sd)
            for sid in rng.sample(range(40), 20):
                treatment = shift if group == "C" else 0.0
                probability = logistic(intercept + treatment + u + scenario_effects[sid])
                rows.append((f"{group}-{participant}", sid, int(rng.random() < probability)))
        groups[group] = rows
    return groups


def power(n=60, p0=0.70, delta=0.10, participant_sd=0.50,
          scenario_sd=0.35, reps=1000, seed=20261230):
    if n < 20 or reps < 100:
        raise ValueError("Use n >= 20 per group and at least 100 simulations.")
    if not (0.05 < p0 < 0.90 and 0.0 <= delta < 0.90-p0):
        raise ValueError("Require 0.05 < baseline < 0.90 and baseline + delta < 0.90.")
    if participant_sd < 0 or scenario_sd < 0:
        raise ValueError("Random-effect standard deviations cannot be negative.")

    # Use common random numbers when calibrating the null and target marginal rates.
    intercept = calibrate_intercept(p0, participant_sd, scenario_sd, seed=seed)
    target_intercept = calibrate_intercept(p0 + delta, participant_sd, scenario_sd, seed=seed)
    shift = target_intercept - intercept
    rng = random.Random(seed + 2)
    df = min(n - 1, 39)
    critical_first = student_t_critical(2.2414027276, df)  # two-sided alpha=.025
    critical_second = student_t_critical(1.9599639845, df) # two-sided alpha=.05
    passed = {"A": 0, "B": 0, "both": 0}
    estimates = []
    for _ in range(reps):
        groups = simulate_once(n, intercept, shift, participant_sd, scenario_sd, rng)
        a, sea = two_way_contrast(groups["A"], groups["C"])
        b, seb = two_way_contrast(groups["B"], groups["C"])
        # Directional superiority only: negative estimates can never count as power.
        za = a / sea if sea > 0 else 0.0
        zb = b / seb if seb > 0 else 0.0
        ordered = sorted((za, zb), reverse=True)
        first = ordered[0] > critical_first
        second = first and ordered[1] > critical_second
        if za >= zb:
            pass_a = za > critical_first
            pass_b = second and zb > critical_second
        else:
            pass_b = zb > critical_first
            pass_a = second and za > critical_second
        passed["A"] += int(pass_a)
        passed["B"] += int(pass_b)
        passed["both"] += int(pass_a and pass_b)
        estimates.append((a, b))

    rates = {key: value/reps for key, value in passed.items()}
    return {
        "status": "simulation_sensitivity_not_confirmatory",
        "mode": "null_type1_error_diagnostic" if delta == 0 else "alternative_power_sensitivity",
        "n_per_group": n,
        "positive_scenarios": 40,
        "positive_tasks_per_participant": 20,
        "repetitions": reps,
        "seed": seed,
        "assumptions": {
            "baseline_marginal_recall": p0,
            "target_marginal_risk_difference": delta,
            "null_calibration_note": "When delta is zero, pass rates estimate directional family-wise false-positive behavior under the simulated null; they are not power.",
            "participant_random_intercept_sd_logit": participant_sd,
            "scenario_random_intercept_sd_logit": scenario_sd,
            "assignment": "20 of 40 positive scenarios sampled independently per participant; exposure balanced only in expectation",
            "test": "directional marginal risk difference with two-way participant × scenario CR0 variance",
            "multiplicity": "Holm two-sided family-wise alpha=.05 using Cornish-Fisher t critical values, df=min(n-1,39)",
        },
        "degrees_freedom_for_critical_values": df,
        "estimated_power": {
            "H1_C_vs_A_after_Holm": rates["A"],
            "H2_C_vs_B_after_Holm": rates["B"],
            "both_contrasts_pass_Holm": rates["both"],
        },
        "monte_carlo_standard_error": {
            key: math.sqrt(rate*(1-rate)/reps) for key, rate in rates.items()
        },
        "mean_estimated_risk_difference": {
            "C_minus_A": sum(a for a, _ in estimates)/reps,
            "C_minus_B": sum(b for _, b in estimates)/reps,
        },
        "limitations": [
            "Screening approximation, not a fitted crossed-effects logistic mixed model.",
            "CR0 can be biased with few clusters; critical-value approximation is not a validated small-sample correction.",
            "Scenario allocation is balanced only in expectation, not the exact private allocation schedule.",
            "Only recall among positive scenarios is simulated; false-positive rate, precision, time and H4 reliability are not powered.",
            "Power is conditional on assumed effect and random-effect variances; report a sensitivity grid.",
            "No participant data are used or generated as study evidence.",
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--n", type=int, default=60)
    parser.add_argument("--p0", type=float, default=0.70)
    parser.add_argument("--delta", type=float, default=0.10)
    parser.add_argument("--participant-sd", type=float, default=0.50)
    parser.add_argument("--scenario-sd", type=float, default=0.35)
    parser.add_argument("--reps", type=int, default=1000)
    parser.add_argument("--seed", type=int, default=20261230)
    parser.add_argument("--out")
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
