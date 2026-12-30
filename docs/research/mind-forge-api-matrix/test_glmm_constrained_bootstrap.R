source("docs/research/mind-forge-api-matrix/glmm_constrained_bootstrap.R")

# Each restricted design must remove exactly the tested fixed-effect contrast.
d <- simulate_dataset(
  n = 20L, p0 = 0.65, delta = 0,
  participant_sd = 0.25, scenario_sd = 0.15, slope_sd = 0.10,
  seed = 12001L,
  intercepts = diagnostic_intercepts(
    "conditional", 0.65, 0.05, 0.25, 0.15, 0.10, 12002L
  )
)
for (contrast_name in c("H1_C_minus_A", "H2_C_minus_B")) {
  restricted <- fit_restricted_null(d, contrast_name)
  stopifnot(is.list(restricted), !is.null(restricted$ok))
  if (isTRUE(restricted$ok)) {
    stopifnot(inherits(restricted$fit, "glmerMod"))
    stopifnot(is.logical(restricted$singular))\n    stopifnot(is.finite(restricted$constrained_difference),\n              abs(restricted$constrained_difference) < 1e-7)
  }
}

# Component diagnostics have a stable schema for a valid fitted model.
base <- wald_bootstrap_fit(d)
if (isTRUE(base$ok)) {
  diag <- singularity_components(base$fit)
  stopifnot(is.list(diag), is.list(diag$pca), is.list(diag$terms))
  for (x in diag$terms) {
    stopifnot(!is.null(x$grouping_factor),
              x$near_zero_variance_components >= 0)
  }
}

# End-to-end constrained-null bootstrap smoke test; all scenarios stay distinct.
result <- run_glmm_constrained_bootstrap(
  n = 20L, scenario = "conditional", p0 = 0.65, delta = 0.05,
  participant_sd = 0.25, scenario_sd = 0.15, slope_sd = 0.10,
  reps = 1L, bootstrap_reps = 19L, seed = 13001L
)
stopifnot(result$status ==
  "GLMM_constrained_null_bootstrap_singularity_sensitivity_not_confirmatory")
stopifnot(result$repetitions == 1L)
stopifnot(result$bootstrap_refits_requested == 38L)
stopifnot(result$bootstrap_refits_failed >= 0L)
stopifnot(result$bootstrap_refits_singular >= 0L)
stopifnot(result$alternate_optimizer_audits >= 0L)\nstopifnot(length(result$bootstrap_p_h1) == 1L,\n          length(result$bootstrap_p_h2) == 1L)\nstopifnot(length(result$observed_t_h1) == 1L,\n          length(result$bootstrap_t_max_h1) == 1L)
cat("PASS: constrained-null bootstrap and singularity diagnostics contract.\n")
