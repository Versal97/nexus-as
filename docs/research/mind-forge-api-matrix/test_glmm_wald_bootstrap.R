source("docs/research/mind-forge-api-matrix/glmm_wald_bootstrap.R")

# The comparison uses the same fixed-effect contrasts and one-sided direction.
set.seed(20261230L)
d <- simulate_dataset(
  n = 20L, p0 = 0.65, delta = 0,
  participant_sd = 0.30, scenario_sd = 0.20, slope_sd = 0.15,
  seed = 4401L,
  intercepts = diagnostic_intercepts(
    "conditional", 0.65, 0.05, 0.30, 0.20, 0.15, 5501L
  )
)
base <- wald_bootstrap_fit(d)
if (isTRUE(base$ok)) {
  observed <- glmm_contrast_statistics(base$fit)
  stopifnot(!is.null(observed))
  first <- bootstrap_centered_pvalues(
    base$fit, observed, bootstrap_reps = 19L, seed = 6601L
  )
  second <- bootstrap_centered_pvalues(
    base$fit, observed, bootstrap_reps = 19L, seed = 6601L
  )
  stopifnot(identical(first$p, second$p))
  stopifnot(all(is.na(first$p) | (first$p >= 0 & first$p <= 1)))
  stopifnot(first$failed + first$successful <= 19L)
}

# End-to-end smoke test exercises data generation, Wald inference,
# bootstrap refitting, Holm correction, and the report contract.
result <- run_glmm_wald_bootstrap(
  n = 20L, scenario = "conditional", p0 = 0.65, delta = 0.05,
  participant_sd = 0.30, scenario_sd = 0.20, slope_sd = 0.15,
  reps = 1L, bootstrap_reps = 19L, seed = 7701L
)
stopifnot(result$status ==
  "GLMM_wald_vs_centered_parametric_bootstrap_sensitivity_not_confirmatory")
stopifnot(result$repetitions == 1L)
stopifnot(result$bootstrap_repetitions_per_dataset == 19L)
stopifnot(result$successful_dataset_fits + result$failed_dataset_fits == 1L)
stopifnot(result$wald_h1_rate_all_datasets >= 0)
stopifnot(result$bootstrap_h1_rate_all_datasets >= 0)
stopifnot(result$bootstrap_failed_refits >= 0)
cat("PASS: paired Wald/centered parametric-bootstrap contract and smoke test.\n")
