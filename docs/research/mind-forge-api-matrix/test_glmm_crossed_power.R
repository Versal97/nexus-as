source("docs/research/mind-forge-api-matrix/glmm_crossed_power.R")

# Exact balance for several even group sizes, including non-multiples of 40.
for (n in c(20L, 60L, 90L, 120L, 160L, 200L)) {
  d <- make_design(n)
  stopifnot(nrow(d) == 3L * n * 20L)
  stopifnot(all(table(d$group, d$scenario) == n / 2L))
  stopifnot(all(table(d$participant) == 20L))
}

# Holm decisions are directional and familywise-controlled.
stopifnot(identical(holm_two(0.001, 0.02), c(TRUE, TRUE)))
stopifnot(identical(holm_two(0.001, 0.20), c(TRUE, FALSE)))
stopifnot(identical(holm_two(0.30, 0.40), c(FALSE, FALSE)))

# A small end-to-end null run checks the actual lme4 fit path and output contract.
d_repeat_1 <- simulate_dataset(n = 20L, p0 = 0.65, delta = 0,
                               participant_sd = 0.30, scenario_sd = 0.20,
                               slope_sd = 0.15, seed = 8127L)
d_repeat_2 <- simulate_dataset(n = 20L, p0 = 0.65, delta = 0,
                               participant_sd = 0.30, scenario_sd = 0.20,
                               slope_sd = 0.15, seed = 8127L)
stopifnot(identical(d_repeat_1, d_repeat_2))
x <- run_glmm_power(n = 20L, p0 = 0.65, delta = 0,
                   participant_sd = 0.30, scenario_sd = 0.20,
                   slope_sd = 0.15, reps = 20L, seed = 8127L)
stopifnot(x$status == "GLMM_simulation_sensitivity_not_confirmatory")
stopifnot(x$successful_fits + x$failed_fits == 20L)
stopifnot(x$successful_fits > 0L)
stopifnot(x$nonsingular_successful_fits <= x$successful_fits)
stopifnot(x$singular_fits <= x$successful_fits + x$failed_fits)
stopifnot(x$singular_successful_fits <= x$successful_fits)
stopifnot(x$h1_rejection_rate_all_replicates >= 0 && x$h1_rejection_rate_all_replicates <= 1)
stopifnot(x$h2_rejection_rate_all_replicates >= 0 && x$h2_rejection_rate_all_replicates <= 1)
stopifnot(x$both_rejection_rate_all_replicates >= 0 && x$both_rejection_rate_all_replicates <= 1)
cat("PASS: GLMM design, exact allocation balance, Holm logic, and fit smoke test.\n")
