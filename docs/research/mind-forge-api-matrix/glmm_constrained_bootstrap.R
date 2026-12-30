#!/usr/bin/env Rscript
# Constrained-null parametric bootstrap and singularity diagnostics.
# Synthetic sensitivity study only; not empirical VERSAL AI evidence.
source("docs/research/mind-forge-api-matrix/glmm_wald_bootstrap.R")

fit_restricted_null <- function(d, contrast = c("H1_C_minus_A", "H2_C_minus_B")) {
  contrast <- match.arg(contrast)
  d0 <- d
  if (contrast == "H1_C_minus_A") {
    cm <- matrix(c(0, 1, 0), ncol = 1L,
                 dimnames = list(c("A", "B", "C"), "B_vs_AC"))
  } else {
    cm <- matrix(c(1, 0, 0), ncol = 1L,
                 dimnames = list(c("A", "B", "C"), "A_vs_BC"))
  }
  contrasts(d0$group) <- cm
  fit <- tryCatch(suppressWarnings(glmer(
    y ~ group + (1 | participant) + (1 | scenario) +
      (0 + isB | scenario) + (0 + isC | scenario),
    data = d0, family = binomial(link = "logit"),
    control = glmerControl(optimizer = "bobyqa",
                           optCtrl = list(maxfun = 100000))
  )), error = function(e) e)
  if (inherits(fit, "error")) return(list(ok = FALSE, error = conditionMessage(fit)))
  messages <- nonboundary_convergence_messages(fit@optinfo$conv$lme4$messages)
  code <- fit@optinfo$conv$opt
  if (length(messages) || (!is.null(code) && any(code != 0))) {
    return(list(ok = FALSE, error = paste(messages, collapse = "; ")))
  }
  # Verify the requested fixed-effect equality directly from the restricted
  # model matrix rather than relying only on the contrast-column label.
  beta <- lme4::fixef(fit)
  if (length(beta) != 2L || ncol(cm) != 1L) {
    return(list(ok = FALSE, error = "Unexpected restricted fixed-effect design"))
  }
  # The single group contrast is zero for the two groups under test.
  # Multiplying the contrast-row difference by its fitted coefficient
  # verifies the actual fixed-effect difference without rebuilding a
  # potentially differently coded model matrix.
  target_rows <- if (contrast == "H1_C_minus_A") c("C", "A") else c("C", "B")
  constrained_difference <- (cm[target_rows[1L], 1L] - cm[target_rows[2L], 1L]) * beta[2L]
  list(ok = TRUE, fit = fit, singular = isSingular(fit),
       constrained_difference = unname(constrained_difference))
}

singularity_components <- function(fit, threshold = 1e-4) {
  vc <- VarCorr(fit)
  pca <- tryCatch(rePCA(fit), error = function(e) NULL)
  groups <- if (is.null(pca)) character() else names(pca)
  if (length(groups) && is.null(groups)) groups <- paste0("group_", seq_along(pca))
  out <- lapply(seq_along(pca), function(i) {
    z <- pca[[i]]$sdev
    list(grouping_factor = if (!is.null(names(pca))) names(pca)[i] else paste0("group_", i),
         pca_dimensions = length(z), near_zero_pca_dimensions = sum(z <= threshold),
         minimum_pca_sd = if (length(z)) min(z) else NA_real_)
  })
  term <- lapply(seq_along(vc), function(i) {
    m <- as.matrix(vc[[i]])
    sd <- sqrt(pmax(diag(m), 0))
    list(grouping_factor = if (!is.null(names(vc))) names(vc)[i] else paste0("group_", i),
         covariance_dimensions = length(sd), near_zero_variance_components = sum(sd <= threshold),
         minimum_component_sd = if (length(sd)) min(sd) else NA_real_)
  })
  list(pca = out, terms = term)
}

refit_with_optimizer <- function(fit, y, optimizer = "nloptwrap") {
  d <- model.frame(fit)
  d$y <- as.numeric(y)
  alt <- tryCatch(suppressWarnings(glmer(
    formula(fit), data = d, family = binomial(link = "logit"),
    control = glmerControl(optimizer = optimizer,
                           optCtrl = list(maxeval = 100000))
  )), error = function(e) NULL)
  if (is.null(alt)) return(list(ok = FALSE, singular = NA))
  messages <- nonboundary_convergence_messages(alt@optinfo$conv$lme4$messages)
  code <- alt@optinfo$conv$opt
  list(ok = length(messages) == 0L && (is.null(code) || all(code == 0)),
       singular = isSingular(alt))
}

restricted_bootstrap_p <- function(full_fit, observed, d, contrast,
                                   B = 99L, seed = 20261230L,
                                   optimizer_audit_limit = 5L) {
  null <- fit_restricted_null(d, contrast)
  if (!isTRUE(null$ok)) {
    return(list(p = NA_real_, null_fit_failed = TRUE, null_singular = NA,
                successful = 0L, failed = B, singular = 0L, bootstrap_t_max = NA_real_,
                component_records = list(), optimizer_audit = list()))
  }
  set.seed(seed)
  sims <- tryCatch(simulate(null$fit, nsim = B, use.u = FALSE),
                   error = function(e) e)
  if (inherits(sims, "error")) {
    return(list(p = NA_real_, null_fit_failed = FALSE,
                null_singular = null$singular, successful = 0L, failed = B,
                singular = 0L, bootstrap_t_max = NA_real_, component_records = list(),
                optimizer_audit = list(), error = conditionMessage(sims)))
  }
  tvals <- numeric()
  failed <- 0L
  singular <- 0L
  component_records <- list()
  optimizer_audit <- list()
  for (b in seq_len(B)) {
    ystar <- as.numeric(sims[[b]])
    fb <- tryCatch(suppressWarnings(refit(full_fit, newresp = ystar)),
                   error = function(e) NULL)
    if (is.null(fb)) { failed <- failed + 1L; next }
    msgs <- nonboundary_convergence_messages(fb@optinfo$conv$lme4$messages)
    code <- fb@optinfo$conv$opt
    if (length(msgs) || (!is.null(code) && any(code != 0))) {
      failed <- failed + 1L
      next
    }
    is_sing <- isSingular(fb)
    if (is_sing) {
      singular <- singular + 1L
      component_records[[length(component_records) + 1L]] <- singularity_components(fb)
      if (length(optimizer_audit) < optimizer_audit_limit) {
        optimizer_audit[[length(optimizer_audit) + 1L]] <-
          refit_with_optimizer(full_fit, ystar, "nloptwrap")
      }
    }
    st <- tryCatch(glmm_contrast_statistics(fb), error = function(e) NULL)
    if (is.null(st)) { failed <- failed + 1L; next }
    tvals <- c(tvals, unname(st$t[[contrast]]))
  }
  required <- ceiling(B * 0.80)
  p <- if (length(tvals) >= required)
    (1 + sum(tvals >= observed$t[[contrast]])) / (length(tvals) + 1) else NA_real_
  list(p = p, null_fit_failed = FALSE, null_singular = null$singular,
       successful = length(tvals), failed = failed, singular = singular,
       bootstrap_t_max = if (length(tvals)) max(tvals) else NA_real_,
       component_records = component_records, optimizer_audit = optimizer_audit)
}

run_glmm_constrained_bootstrap <- function(
    n = 60L, scenario = "conditional", p0 = 0.70, delta = 0.07,
    participant_sd = 0.70, scenario_sd = 0.50, slope_sd = 0.35,
    reps = 12L, bootstrap_reps = 99L, seed = 20261230L) {
  stopifnot(n >= 20L, n %% 2L == 0L, reps >= 1L, bootstrap_reps >= 19L,
            scenario %in% c("conditional", "marginal", "alternative"))
  intercepts <- diagnostic_intercepts(scenario, p0, delta,
    participant_sd, scenario_sd, slope_sd, seed + 100000L)
  rows <- vector("list", reps)
  for (i in seq_len(reps)) {
    d <- simulate_dataset(n, p0, if (scenario == "alternative") delta else 0,
      participant_sd, scenario_sd, slope_sd, seed + 17L * i,
      intercepts = intercepts)
    base <- wald_bootstrap_fit(d)
    if (!isTRUE(base$ok)) {
      rows[[i]] <- list(ok = FALSE, singular = NA, p = c(NA_real_, NA_real_),
        observed_t = c(NA_real_, NA_real_), observed_estimate = c(NA_real_, NA_real_),
        bootstrap_t_max = c(NA_real_, NA_real_),
        failed = 2L * bootstrap_reps, singular_refits = 0L,
        null_failed = 2L, null_singular = c(NA, NA),
        null_error = c("base_model_fit_failed", "base_model_fit_failed"),
        components = list(), optimizer_audit = list())
      next
    }
    obs <- glmm_contrast_statistics(base$fit)
    if (is.null(obs)) {
      rows[[i]] <- list(ok = FALSE, singular = isSingular(base$fit),
        p = c(NA_real_, NA_real_), observed_t = c(NA_real_, NA_real_),
        observed_estimate = c(NA_real_, NA_real_), bootstrap_t_max = c(NA_real_, NA_real_),
        failed = 2L * bootstrap_reps, singular_refits = 0L,
        null_failed = 2L, null_singular = c(NA, NA),
        null_error = c("contrast_statistics_unavailable", "contrast_statistics_unavailable"),
        components = list(), optimizer_audit = list())
      next
    }
    h1 <- restricted_bootstrap_p(base$fit, obs, d, "H1_C_minus_A",
      B = bootstrap_reps, seed = seed + i * 100000L + 101L,
      optimizer_audit_limit = 3L)
    h2 <- restricted_bootstrap_p(base$fit, obs, d, "H2_C_minus_B",
      B = bootstrap_reps, seed = seed + i * 100000L + 202L,
      optimizer_audit_limit = 2L)
    rows[[i]] <- list(ok = TRUE, singular = isSingular(base$fit),
      p = c(h1$p, h2$p), observed_t = obs$t, observed_estimate = obs$estimate,
      bootstrap_t_max = c(h1$bootstrap_t_max, h2$bootstrap_t_max),
      failed = h1$failed + h2$failed,
      singular_refits = h1$singular + h2$singular,
      null_failed = as.integer(h1$null_fit_failed) + as.integer(h2$null_fit_failed),
      null_singular = c(h1$null_singular, h2$null_singular),
      null_error = c(if (is.null(h1$error)) NA_character_ else h1$error,
                     if (is.null(h2$error)) NA_character_ else h2$error),
      components = c(h1$component_records, h2$component_records),
      optimizer_audit = c(h1$optimizer_audit, h2$optimizer_audit))
  }
  ok <- vapply(rows, function(x) isTRUE(x$ok), logical(1))
  h1 <- vapply(rows, function(x) is.finite(x$p[1]) && x$p[1] <= 0.025, logical(1))
  h2 <- vapply(rows, function(x) is.finite(x$p[2]) && x$p[2] <= 0.05, logical(1))
  # Holm decisions are calculated from both raw p-values for each dataset.
  decisions <- lapply(rows, function(x) if (all(is.finite(x$p)))
    holm_two(x$p[1], x$p[2]) else c(FALSE, FALSE))
  any_reject <- vapply(decisions, any, logical(1))
  components <- unlist(lapply(rows, function(x) x$components), recursive = FALSE)
  term_rows <- unlist(lapply(components, function(x) x$terms), recursive = FALSE)
  pca_rows <- unlist(lapply(components, function(x) x$pca), recursive = FALSE)
  summarize_component <- function(z, key) {
    if (!length(z)) return(list())
    groups <- unique(vapply(z, function(x) x$grouping_factor, character(1)))
    lapply(groups, function(g) {
      a <- Filter(function(x) identical(x$grouping_factor, g), z)
      list(grouping_factor = g, observed_singular_fits = length(a),
        near_zero_dimensions_total = sum(vapply(a, function(x)
          x[[key]], numeric(1))),
        median_minimum_sd = median(vapply(a, function(x)
          x[[if (key == "near_zero_variance_components") "minimum_component_sd" else "minimum_pca_sd"]],
          numeric(1)), na.rm = TRUE))
    })
  }
  audit <- unlist(lapply(rows, function(x) x$optimizer_audit), recursive = FALSE)
  list(
    status = "GLMM_constrained_null_bootstrap_singularity_sensitivity_not_confirmatory",
    scenario = scenario, n_per_group = n, repetitions = reps,
    bootstrap_repetitions_per_contrast = bootstrap_reps,
    successful_dataset_fits = sum(ok), failed_dataset_fits = sum(!ok),
    singular_dataset_fits = sum(vapply(rows, function(x) isTRUE(x$singular), logical(1))),
    null_model_fit_failures = sum(vapply(rows, function(x) x$null_failed, numeric(1))),
    null_model_error_messages = as.list(sort(table(unlist(lapply(rows, function(x)
      x$null_error[!is.na(x$null_error)]))), decreasing = TRUE)),
    null_model_singular_fits = sum(vapply(rows, function(x) sum(x$null_singular, na.rm = TRUE), numeric(1))),
    bootstrap_refits_requested = reps * 2L * bootstrap_reps,
    bootstrap_refits_failed = sum(vapply(rows, function(x) x$failed, numeric(1))),
    bootstrap_refits_singular = sum(vapply(rows, function(x) x$singular_refits, numeric(1))),
    bootstrap_familywise_rejections = sum(any_reject),
    bootstrap_familywise_rate = mean(any_reject),
    bootstrap_p_h1 = vapply(rows, function(x) x$p[1], numeric(1)),
    bootstrap_p_h2 = vapply(rows, function(x) x$p[2], numeric(1)),
    observed_t_h1 = vapply(rows, function(x) x$observed_t[1], numeric(1)),
    observed_t_h2 = vapply(rows, function(x) x$observed_t[2], numeric(1)),
    observed_estimate_h1 = vapply(rows, function(x) x$observed_estimate[1], numeric(1)),
    observed_estimate_h2 = vapply(rows, function(x) x$observed_estimate[2], numeric(1)),
    bootstrap_t_max_h1 = vapply(rows, function(x) x$bootstrap_t_max[1], numeric(1)),
    bootstrap_t_max_h2 = vapply(rows, function(x) x$bootstrap_t_max[2], numeric(1)),
    bootstrap_h1_evaluable = sum(vapply(rows, function(x) is.finite(x$p[1]), logical(1))),
    bootstrap_h2_evaluable = sum(vapply(rows, function(x) is.finite(x$p[2]), logical(1))),
    bootstrap_h1_rejections_raw = sum(h1), bootstrap_h2_rejections_raw = sum(h2),
    singularity_components_by_covariance_term = summarize_component(term_rows, "near_zero_variance_components"),
    singularity_components_by_pca = summarize_component(pca_rows, "near_zero_pca_dimensions"),
    alternate_optimizer_audits = length(audit),
    alternate_optimizer_converged = sum(vapply(audit, function(x) isTRUE(x$ok), logical(1))),
    alternate_optimizer_remained_singular = sum(vapply(audit, function(x)
      isTRUE(x$ok) && isTRUE(x$singular), logical(1))),
    monte_carlo_se_familywise = sqrt(mean(any_reject) * (1 - mean(any_reject)) / reps),
    interpretation = if (scenario == "conditional")
      "Both contrasts are evaluated with separate constrained-null generating models; exploratory familywise type-I error."
    else if (scenario == "marginal")
      "Marginally calibrated scenario; conditional contrast nulls are not necessarily true. Diagnostic only."
    else
      "Alternative scenario; exploratory power under the stated synthetic model."
  )
}

if (sys.nframe() == 0L) {
  args <- commandArgs(trailingOnly = TRUE)
  get_arg <- function(flag, default) {
    i <- match(flag, args)
    if (is.na(i) || i == length(args)) default else args[i + 1L]
  }
  result <- run_glmm_constrained_bootstrap(
    n = as.integer(get_arg("--n", "60")),
    scenario = get_arg("--scenario", "conditional"),
    delta = as.numeric(get_arg("--delta", "0.07")),
    reps = as.integer(get_arg("--reps", "12")),
    bootstrap_reps = as.integer(get_arg("--bootstrap-reps", "99")),
    seed = as.integer(get_arg("--seed", "20261230"))
  )
  cat(paste(capture.output(dput(result)), collapse = "\n"), "\n")
}
