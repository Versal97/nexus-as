source("docs/research/mind-forge-api-matrix/glmm_fit_diagnostics.R")

# The two null generators encode distinct estimands and must not be conflated.
a <- diagnostic_intercepts("conditional", 0.70, 0.07, 0.70, 0.50, 0.35, 101L)
b <- diagnostic_intercepts("marginal", 0.70, 0.07, 0.70, 0.50, 0.35, 101L)
stopifnot(length(unique(unname(a))) == 1L)
stopifnot(abs(a["A"] - a["B"]) < 1e-12)
stopifnot(abs(b["A"] - b["B"]) > 1e-6)
stopifnot(abs(b["B"] - b["C"]) < 1e-12)

# Reproducible generation under both null definitions.
d1 <- simulate_dataset(20L, 0.70, 0, 0.30, 0.20, 0.15, 901L,
                       intercepts = a)
d2 <- simulate_dataset(20L, 0.70, 0, 0.30, 0.20, 0.15, 901L,
                       intercepts = a)
stopifnot(identical(d1, d2))

# End-to-end smoke tests verify the diagnostic output contract.
for (scenario in c("conditional", "marginal")) {
  x <- run_glmm_diagnostics(n = 20L, null_type = scenario,
                            p0 = 0.65, delta = 0.05,
                            participant_sd = 0.30, scenario_sd = 0.20,
                            slope_sd = 0.15, reps = 20L, seed = 1901L)
  stopifnot(x$status == "GLMM_component_diagnostics_sensitivity_not_confirmatory")
  stopifnot(x$successful_fits + x$failed_fits == 20L)
  stopifnot(length(x$random_effect_components) >= 2L)
  stopifnot(is.list(x$random_effect_pca))
  stopifnot(all(vapply(x$random_effect_components,
                       function(z) z$observed_fits <= 20L, logical(1))))
}
cat("PASS: GLMM component diagnostics, distinct null definitions, and smoke tests.\n")
