#!/usr/bin/env Rscript
# Component-level diagnostics for the crossed logistic GLMM.
# Synthetic sensitivity analysis only; not empirical VERSAL AI evidence.
suppressPackageStartupMessages(library(lme4))
source("docs/research/mind-forge-api-matrix/glmm_crossed_power.R")

diagnostic_intercepts <- function(null_type, p0, delta, participant_sd,
                                  scenario_sd, slope_sd, seed) {
  stopifnot(null_type %in% c("conditional", "marginal", "alternative"))
  bA <- calibrate_intercept(p0, participant_sd, scenario_sd, 0,
                            seed = seed)
  bB <- calibrate_intercept(p0, participant_sd, scenario_sd, slope_sd,
                            seed = seed)
  if (null_type == "conditional") {
    # Equal conditional fixed effects. Random slopes can induce marginal risk differences.
    return(c(A = bA, B = bA, C = bA))
  }
  if (null_type == "marginal") {
    # Equal marginal probabilities after integrating over the specified random effects.
    return(c(A = bA, B = bB, C = bB))
  }
  bC <- calibrate_intercept(p0 + delta, participant_sd, scenario_sd,
                            slope_sd, seed = seed)
  c(A = bA, B = bB, C = bC)
}

extract_random_effect_diagnostics <- function(fit, near_zero = 1e-4) {
  vc <- VarCorr(fit)
  pca <- tryCatch(rePCA(fit), error = function(e) NULL)
  out <- vector("list", length(vc))
  for (i in seq_along(vc)) {
    m <- as.matrix(vc[[i]])
    variances <- pmax(diag(m), 0)
    sds <- sqrt(variances)
    out[[i]] <- list(
      term = paste0("term_", i),
      grouping_factor = if (!is.null(names(vc)) && nzchar(names(vc)[i])) names(vc)[i] else paste0("group_", i),
      component_sds = unname(sds),
      min_component_sd = if (length(sds)) min(sds) else NA_real_,
      near_zero_components = sum(sds <= near_zero)
    )
  }
  pca_out <- if (is.null(pca)) list() else lapply(seq_along(pca), function(i) {
    sds <- unname(pca[[i]]$sdev)
    list(
      grouping_factor = if (!is.null(names(pca)) && nzchar(names(pca)[i])) names(pca)[i] else paste0("group_", i),
      pca_sds = sds,
      min_pca_sd = if (length(sds)) min(sds) else NA_real_,
      near_zero_pca_components = sum(sds <= near_zero)
    )
  })
  list(terms = out, pca = pca_out)
}

fit_glmm_diagnostic <- function(d, near_zero = 1e-4) {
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
    return(list(ok = FALSE, error = conditionMessage(fit),
                singular = NA, optimizer_code = NA_integer_,
                convergence_messages = conditionMessage(fit),
                components = list(), h1 = FALSE, h2 = FALSE))
  }
  messages <- fit@optinfo$conv$lme4$messages
  nonboundary <- nonboundary_convergence_messages(messages)
  optimizer_code <- fit@optinfo$conv$opt
  singular <- isSingular(fit)
  components <- extract_random_effect_diagnostics(fit, near_zero)
  failed_convergence <- length(nonboundary) > 0L ||
    (!is.null(optimizer_code) && any(optimizer_code != 0))
  if (failed_convergence) {
    return(list(ok = FALSE, error = NA_character_, singular = singular,
                optimizer_code = optimizer_code,
                convergence_messages = nonboundary,
                components = components, h1 = FALSE, h2 = FALSE))
  }
  cf <- fixef(fit)
  v <- as.matrix(vcov(fit))
  e1 <- unname(cf["groupC"])
  e2 <- unname(cf["groupC"] - cf["groupB"])
  se1 <- sqrt(v["groupC", "groupC"])
  se2 <- sqrt(v["groupC", "groupC"] + v["groupB", "groupB"] -
                2 * v["groupC", "groupB"])
  z1 <- if (is.finite(se1) && se1 > 0) e1 / se1 else -Inf
  z2 <- if (is.finite(se2) && se2 > 0) e2 / se2 else -Inf
  p1 <- if (z1 > 0) pnorm(z1, lower.tail = FALSE) else 1
  p2 <- if (z2 > 0) pnorm(z2, lower.tail = FALSE) else 1
  decision <- holm_two(p1, p2)
  list(ok = TRUE, error = NA_character_, singular = singular,
       optimizer_code = optimizer_code,
       convergence_messages = nonboundary,
       components = components, h1 = decision[1], h2 = decision[2],
       estimate_h1 = e1, estimate_h2 = e2)
}

run_glmm_diagnostics <- function(n = 60L, null_type = "conditional",
                                 p0 = 0.70, delta = 0.07,
                                 participant_sd = 0.70, scenario_sd = 0.50,
                                 slope_sd = 0.35, reps = 100L,
                                 seed = 20261230L) {
  stopifnot(n >= 20L, n %% 2L == 0L, reps >= 20L,
            null_type %in% c("conditional", "marginal", "alternative"),
            p0 > 0.05, p0 + delta < 0.95, delta >= 0)
  intercepts <- diagnostic_intercepts(
    null_type, p0, delta, participant_sd, scenario_sd, slope_sd,
    seed + 100000L
  )
  rows <- vector("list", reps)
  for (i in seq_len(reps)) {
    d <- simulate_dataset(
      n, p0, if (null_type == "alternative") delta else 0,
      participant_sd, scenario_sd, slope_sd, seed + 17L * i,
      intercepts = intercepts
    )
    rows[[i]] <- fit_glmm_diagnostic(d)
  }
  ok <- vapply(rows, function(x) isTRUE(x$ok), logical(1))
  singular <- vapply(rows, function(x) isTRUE(x$singular), logical(1))
  h1 <- vapply(rows, function(x) isTRUE(x$h1), logical(1))
  h2 <- vapply(rows, function(x) isTRUE(x$h2), logical(1))
  term_names <- paste0("term_", seq_len(4L))
  term_summary <- lapply(seq_along(term_names), function(j) {
    present <- lapply(rows, function(x) {
      if (length(x$components$terms) >= j) x$components$terms[[j]] else NULL
    })
    present <- Filter(Negate(is.null), present)
    mins <- vapply(present, function(x) x$min_component_sd, numeric(1))
    zeros <- vapply(present, function(x) x$near_zero_components, numeric(1))
    list(
      term = term_names[j],
      grouping_factor = if (length(present)) present[[1]]$grouping_factor else NA_character_,
      observed_fits = length(present),
      fits_with_near_zero_variance_component = sum(zeros > 0),
      total_near_zero_variance_components = sum(zeros),
      median_min_component_sd = if (length(mins)) median(mins, na.rm = TRUE) else NA_real_
    )
  })
  pca_rows <- unlist(lapply(rows, function(x) x$components$pca), recursive = FALSE)
  pca_groups <- unique(vapply(pca_rows, function(x) x$grouping_factor, character(1)))
  pca_summary <- lapply(pca_groups, function(group) {
    z <- Filter(function(x) identical(x$grouping_factor, group), pca_rows)
    mins <- vapply(z, function(x) x$min_pca_sd, numeric(1))
    zeros <- vapply(z, function(x) x$near_zero_pca_components, numeric(1))
    list(
      grouping_factor = group,
      observed_fits = length(z),
      fits_with_near_zero_pca_component = sum(zeros > 0),
      total_near_zero_pca_components = sum(zeros),
      median_min_pca_sd = if (any(is.finite(mins))) median(mins, na.rm = TRUE) else NA_real_
    )
  })
  list(
    status = "GLMM_component_diagnostics_sensitivity_not_confirmatory",
    scenario = null_type, n_per_group = n, repetitions = reps, seed = seed,
    successful_fits = sum(ok), failed_fits = sum(!ok),
    singular_fits = sum(singular, na.rm = TRUE),
    h1_rejections = sum(h1), h2_rejections = sum(h2),
    h1_rate_all_replicates = mean(h1), h2_rate_all_replicates = mean(h2),
    both_rate_all_replicates = mean(h1 & h2),
    random_effect_components = term_summary,
    random_effect_pca = pca_summary,
    convergence_message_counts = sort(table(unlist(lapply(rows, function(x)
      x$convergence_messages))), decreasing = TRUE),
    interpretation = if (null_type == "conditional")
      "Equal conditional fixed group effects; marginal risks can differ due to random slopes."
    else if (null_type == "marginal")
      "Equal marginal group probabilities by intercept calibration; conditional fixed effects can differ."
    else
      "Alternative with target marginal C-versus-A risk difference."
  )
}

if (sys.nframe() == 0L) {
  args <- commandArgs(trailingOnly = TRUE)
  get_arg <- function(flag, default) {
    i <- match(flag, args)
    if (is.na(i) || i == length(args)) default else args[i + 1L]
  }
  result <- run_glmm_diagnostics(
    n = as.integer(get_arg("--n", "60")),
    null_type = get_arg("--scenario", "conditional"),
    p0 = as.numeric(get_arg("--p0", "0.70")),
    delta = as.numeric(get_arg("--delta", "0.07")),
    participant_sd = as.numeric(get_arg("--participant-sd", "0.70")),
    scenario_sd = as.numeric(get_arg("--scenario-sd", "0.50")),
    slope_sd = as.numeric(get_arg("--slope-sd", "0.35")),
    reps = as.integer(get_arg("--reps", "100")),
    seed = as.integer(get_arg("--seed", "20261230"))
  )
  cat(paste(capture.output(dput(result)), collapse = "\n"), "\n")
}
