#!/usr/bin/env Rscript
# Paired Wald versus centered parametric-bootstrap inference for crossed GLMM.
# Synthetic sensitivity study only; not empirical VERSAL AI evidence.
source("docs/research/mind-forge-api-matrix/glmm_fit_diagnostics.R")

wald_bootstrap_fit <- function(d) {
  fit <- tryCatch(
    suppressWarnings(glmer(
      y ~ group + (1 | participant) + (1 | scenario) +
        (0 + isB | scenario) + (0 + isC | scenario),
      data = d, family = binomial(link = "logit"),
      control = glmerControl(optimizer = "bobyqa",
                             optCtrl = list(maxfun = 100000))
    )),
    error = function(e) e
  )
  if (inherits(fit, "error")) {
    return(list(ok = FALSE, error = conditionMessage(fit)))
  }
  messages <- fit@optinfo$conv$lme4$messages
  nonboundary <- nonboundary_convergence_messages(messages)
  optimizer_code <- fit@optinfo$conv$opt
  if (length(nonboundary) > 0L ||
      (!is.null(optimizer_code) && any(optimizer_code != 0))) {
    return(list(ok = FALSE, error = paste(nonboundary, collapse = "; ")))
  }
  list(ok = TRUE, fit = fit)
}

glmm_contrast_statistics <- function(fit) {
  cf <- fixef(fit)
  v <- as.matrix(vcov(fit))
  if (!all(c("groupB", "groupC") %in% names(cf))) {
    return(NULL)
  }
  estimate <- c(H1_C_minus_A = unname(cf[["groupC"]]),
                H2_C_minus_B = unname(cf[["groupC"]] - cf[["groupB"]]))
  variance <- c(
    H1_C_minus_A = unname(v["groupC", "groupC"]),
    H2_C_minus_B = unname(v["groupC", "groupC"] +
                            v["groupB", "groupB"] -
                            2 * v["groupC", "groupB"])
  )
  se <- sqrt(variance)
  if (any(!is.finite(se)) || any(se <= 0) || any(!is.finite(estimate))) {
    return(NULL)
  }
  list(estimate = estimate, se = se, t = estimate / se)
}

bootstrap_centered_pvalues <- function(fit, observed, bootstrap_reps = 99L,
                                       seed = 20261230L,
                                       minimum_success_fraction = 0.80) {
  stopifnot(bootstrap_reps >= 19L,
            minimum_success_fraction > 0,
            minimum_success_fraction <= 1)
  set.seed(seed)
  simulated <- tryCatch(
    simulate(fit, nsim = bootstrap_reps, use.u = FALSE),
    error = function(e) e
  )
  if (inherits(simulated, "error")) {
    return(list(p = c(H1_C_minus_A = NA_real_, H2_C_minus_B = NA_real_),
                successful = 0L, failed = bootstrap_reps,
                singular = 0L, error = conditionMessage(simulated)))
  }
  t_star <- list(H1_C_minus_A = numeric(0), H2_C_minus_B = numeric(0))
  singular <- 0L
  failed <- 0L
  for (b in seq_len(bootstrap_reps)) {
    y_star <- simulated[[b]]
    fit_star <- tryCatch(
      suppressWarnings(refit(fit, newresp = as.numeric(y_star))),
      error = function(e) NULL
    )
    if (is.null(fit_star)) {
      failed <- failed + 1L
      next
    }
    messages <- fit_star@optinfo$conv$lme4$messages
    nonboundary <- nonboundary_convergence_messages(messages)
    optimizer_code <- fit_star@optinfo$conv$opt
    if (length(nonboundary) > 0L ||
        (!is.null(optimizer_code) && any(optimizer_code != 0))) {
      failed <- failed + 1L
      next
    }
    if (isSingular(fit_star)) singular <- singular + 1L
    stats <- tryCatch(glmm_contrast_statistics(fit_star),
                      error = function(e) NULL)
    if (is.null(stats)) {
      failed <- failed + 1L
      next
    }
    for (name in names(t_star)) {
      value <- (stats$estimate[[name]] - observed$estimate[[name]]) /
        stats$se[[name]]
      if (is.finite(value)) {
        t_star[[name]] <- c(t_star[[name]], value)
      }
    }
  }
  p <- vapply(names(t_star), function(name) {
    values <- t_star[[name]]
    required <- ceiling(bootstrap_reps * minimum_success_fraction)
    if (length(values) < required) return(NA_real_)
    # Centered, studentized parametric-bootstrap reference distribution:
    # simulate under the fitted model, subtract the observed estimate,
    # then compare the observed positive-direction statistic to that null-centered distribution.
    (1 + sum(values >= observed$t[[name]])) / (length(values) + 1)
  }, numeric(1))
  list(p = p, successful = min(length(t_star[[1L]]), length(t_star[[2L]])),
       successful_h1 = length(t_star[[1L]]),
       successful_h2 = length(t_star[[2L]]),
       failed = failed, singular = singular, error = NA_character_)
}

run_one_wald_bootstrap <- function(d, bootstrap_reps = 99L, seed = 20261230L) {
  base <- wald_bootstrap_fit(d)
  if (!isTRUE(base$ok)) {
    return(list(ok = FALSE, wald_p = c(NA_real_, NA_real_),
                bootstrap_p = c(NA_real_, NA_real_),
                wald_decision = c(FALSE, FALSE),
                bootstrap_decision = c(FALSE, FALSE),
                bootstrap_successful = 0L,
                bootstrap_failed = bootstrap_reps,
                bootstrap_singular = 0L,
                base_singular = NA))
  }
  fit <- base$fit
  observed <- tryCatch(glmm_contrast_statistics(fit), error = function(e) NULL)
  if (is.null(observed)) {
    return(list(ok = FALSE, wald_p = c(NA_real_, NA_real_),
                bootstrap_p = c(NA_real_, NA_real_),
                wald_decision = c(FALSE, FALSE),
                bootstrap_decision = c(FALSE, FALSE),
                bootstrap_successful = 0L,
                bootstrap_failed = bootstrap_reps,
                bootstrap_singular = 0L,
                base_singular = isSingular(fit)))
  }
  wald_p <- pnorm(observed$t, lower.tail = FALSE)
  boot <- bootstrap_centered_pvalues(
    fit, observed, bootstrap_reps = bootstrap_reps,
    seed = seed + 9000000L
  )
  list(
    ok = TRUE,
    base_singular = isSingular(fit),
    wald_p = wald_p,
    bootstrap_p = boot$p,
    bootstrap_successful = boot$successful,
    bootstrap_successful_h1 = boot$successful_h1,
    bootstrap_successful_h2 = boot$successful_h2,
    bootstrap_failed = boot$failed,
    bootstrap_singular = boot$singular,
    wald_decision = holm_two(wald_p[1L], wald_p[2L]),
    bootstrap_decision = if (all(is.finite(boot$p)))
      holm_two(boot$p[1L], boot$p[2L]) else c(FALSE, FALSE),
    wald_t = observed$t,
    estimates = observed$estimate
  )
}

run_glmm_wald_bootstrap <- function(
    n = 60L, scenario = "conditional", p0 = 0.70, delta = 0.07,
    participant_sd = 0.70, scenario_sd = 0.50, slope_sd = 0.35,
    reps = 8L, bootstrap_reps = 99L, seed = 20261230L) {
  stopifnot(n >= 20L, n %% 2L == 0L, reps >= 1L,
            bootstrap_reps >= 19L,
            scenario %in% c("conditional", "marginal", "alternative"),
            p0 > 0.05, p0 + delta < 0.95, delta >= 0)
  intercepts <- diagnostic_intercepts(
    scenario, p0, delta, participant_sd, scenario_sd, slope_sd,
    seed + 100000L
  )
  rows <- vector("list", reps)
  for (i in seq_len(reps)) {
    d <- simulate_dataset(
      n, p0, if (scenario == "alternative") delta else 0,
      participant_sd, scenario_sd, slope_sd, seed + 17L * i,
      intercepts = intercepts
    )
    rows[[i]] <- run_one_wald_bootstrap(
      d, bootstrap_reps = bootstrap_reps,
      seed = seed + 1000000L * i
    )
  }
  ok <- vapply(rows, function(x) isTRUE(x$ok), logical(1))
  wald_h1 <- vapply(rows, function(x) isTRUE(x$wald_decision[1L]), logical(1))
  wald_h2 <- vapply(rows, function(x) isTRUE(x$wald_decision[2L]), logical(1))
  boot_h1 <- vapply(rows, function(x) isTRUE(x$bootstrap_decision[1L]), logical(1))
  boot_h2 <- vapply(rows, function(x) isTRUE(x$bootstrap_decision[2L]), logical(1))
  boot_h1_eval <- vapply(rows, function(x)
    is.finite(x$bootstrap_p[1L]), logical(1))
  boot_h2_eval <- vapply(rows, function(x)
    is.finite(x$bootstrap_p[2L]), logical(1))
  boot_both_eval <- boot_h1_eval & boot_h2_eval
  rate <- function(x) mean(x)
  list(
    status = "GLMM_wald_vs_centered_parametric_bootstrap_sensitivity_not_confirmatory",
    scenario = scenario, n_per_group = n, repetitions = reps,
    bootstrap_repetitions_per_dataset = bootstrap_reps, seed = seed,
    estimand_note = if (scenario == "conditional")
      "Conditional fixed-effect null; empirical rejection rates are exploratory type-I-error estimates."
    else if (scenario == "marginal")
      "Marginal risks are calibrated equal, but conditional fixed effects can differ; rejection is an estimand-mismatch diagnostic, not type-I error."
    else
      "Alternative with target marginal C-versus-A risk difference; rejection rates are exploratory power estimates.",
    successful_dataset_fits = sum(ok), failed_dataset_fits = sum(!ok),
    singular_dataset_fits = sum(vapply(rows, function(x)
      isTRUE(x$base_singular), logical(1))),
    wald_h1_rejections = sum(wald_h1), wald_h2_rejections = sum(wald_h2),
    wald_both_rejections = sum(wald_h1 & wald_h2),
    wald_any_rejections = sum(wald_h1 | wald_h2),
    wald_familywise_rate_all_datasets = rate(wald_h1 | wald_h2),
    wald_h1_rate_all_datasets = rate(wald_h1),
    wald_h2_rate_all_datasets = rate(wald_h2),
    wald_both_rate_all_datasets = rate(wald_h1 & wald_h2),
    bootstrap_h1_rejections = sum(boot_h1),
    bootstrap_h2_rejections = sum(boot_h2),
    bootstrap_both_rejections = sum(boot_h1 & boot_h2),
    bootstrap_any_rejections = sum(boot_h1 | boot_h2),
    bootstrap_familywise_rate_all_datasets = rate(boot_h1 | boot_h2),
    bootstrap_h1_evaluable = sum(boot_h1_eval),
    bootstrap_h2_evaluable = sum(boot_h2_eval),
    bootstrap_both_evaluable = sum(boot_both_eval),
    bootstrap_familywise_evaluable = sum(boot_both_eval),
    bootstrap_familywise_rejections_evaluable = sum((boot_h1 | boot_h2) & boot_both_eval),
    bootstrap_familywise_rate_evaluable = if (any(boot_both_eval))
      mean((boot_h1 | boot_h2)[boot_both_eval]) else NA_real_,
    bootstrap_h1_rate_all_datasets = rate(boot_h1),
    bootstrap_h2_rate_all_datasets = rate(boot_h2),
    bootstrap_both_rate_all_datasets = rate(boot_h1 & boot_h2),
    bootstrap_h1_rate_evaluable = if (any(boot_h1_eval))
      mean(boot_h1[boot_h1_eval]) else NA_real_,
    bootstrap_h2_rate_evaluable = if (any(boot_h2_eval))
      mean(boot_h2[boot_h2_eval]) else NA_real_,
    bootstrap_failed_refits = sum(vapply(rows, function(x)
      x$bootstrap_failed, numeric(1))),
    bootstrap_singular_refits = sum(vapply(rows, function(x)
      x$bootstrap_singular, numeric(1))),
    paired_h1_disagreement = sum(wald_h1 != boot_h1 & boot_h1_eval),
    paired_h2_disagreement = sum(wald_h2 != boot_h2 & boot_h2_eval),
    monte_carlo_se_wald_familywise = sqrt(rate(wald_h1 | wald_h2) * (1 - rate(wald_h1 | wald_h2)) / reps),
    monte_carlo_se_bootstrap_familywise = sqrt(rate(boot_h1 | boot_h2) * (1 - rate(boot_h1 | boot_h2)) / reps),
    monte_carlo_se_wald_h1 = sqrt(rate(wald_h1) * (1 - rate(wald_h1)) / reps),
    monte_carlo_se_bootstrap_h1 = sqrt(rate(boot_h1) * (1 - rate(boot_h1)) / reps),
    monte_carlo_se_wald_h2 = sqrt(rate(wald_h2) * (1 - rate(wald_h2)) / reps),
    monte_carlo_se_bootstrap_h2 = sqrt(rate(boot_h2) * (1 - rate(boot_h2)) / reps)
  )
}

if (sys.nframe() == 0L) {
  args <- commandArgs(trailingOnly = TRUE)
  get_arg <- function(flag, default) {
    i <- match(flag, args)
    if (is.na(i) || i == length(args)) default else args[i + 1L]
  }
  result <- run_glmm_wald_bootstrap(
    n = as.integer(get_arg("--n", "60")),
    scenario = get_arg("--scenario", "conditional"),
    p0 = as.numeric(get_arg("--p0", "0.70")),
    delta = as.numeric(get_arg("--delta", "0.07")),
    participant_sd = as.numeric(get_arg("--participant-sd", "0.70")),
    scenario_sd = as.numeric(get_arg("--scenario-sd", "0.50")),
    slope_sd = as.numeric(get_arg("--slope-sd", "0.35")),
    reps = as.integer(get_arg("--reps", "8")),
    bootstrap_reps = as.integer(get_arg("--bootstrap-reps", "99")),
    seed = as.integer(get_arg("--seed", "20261230"))
  )
  cat(paste(capture.output(dput(result)), collapse = "\n"), "\n")
}
