#!/usr/bin/env Rscript
# Crossed logistic mixed-model power sensitivity.
# Requires lme4. This is a simulation, never empirical study evidence.
suppressPackageStartupMessages(library(lme4))

logit <- function(p) log(p / (1 - p))
inv_logit <- function(x) plogis(x)

nonboundary_convergence_messages <- function(messages) {
  if (is.null(messages)) return(character(0))
  messages[!grepl("boundary \\(singular\\) fit", messages,
                  ignore.case = TRUE)]
}

calibrate_intercept <- function(target, participant_sd, scenario_sd,
                                slope_sd, draws = 200000L, seed = 77123L) {
  set.seed(seed)
  u <- rnorm(draws, 0, participant_sd)
  v <- rnorm(draws, 0, scenario_sd)
  s <- rnorm(draws, 0, slope_sd)
  uniroot(function(b) mean(inv_logit(b + u + v + s)) - target,
          interval = c(-12, 12), tol = 1e-10)$root
}

balanced_starts <- function(n, scenarios = 40L, tasks = 20L) {
  stopifnot(n %% 2L == 0L, scenarios == 2L * tasks)
  q <- n %/% scenarios
  r <- n %% scenarios
  counts <- rep(q, scenarios)
  if (r > 0L) {
    # Extra starts occur in opposite pairs. Every cyclic window of
    # 'tasks' starts then contains exactly r/2 extras.
    for (j in seq_len(r / 2L)) {
      counts[j] <- counts[j] + 1L
      counts[j + tasks] <- counts[j + tasks] + 1L
    }
  }
  starts <- rep(seq_len(scenarios), times = counts)
  stopifnot(length(starts) == n)
  starts
}

make_design <- function(n, scenarios = 40L, tasks = 20L) {
  starts <- balanced_starts(n, scenarios, tasks)
  rows <- vector("list", 3L * n)
  k <- 0L
  for (g in c("A", "B", "C")) {
    for (i in seq_len(n)) {
      k <- k + 1L
      s <- ((starts[i] - 1L + 0:(tasks - 1L)) %% scenarios) + 1L
      rows[[k]] <- data.frame(
        participant = paste0(g, "-", i),
        scenario = factor(s),
        group = factor(g, levels = c("A", "B", "C")),
        isA = as.integer(g == "A"),
        isB = as.integer(g == "B"),
        isC = as.integer(g == "C")
      )
    }
  }
  d <- do.call(rbind, rows)
  rownames(d) <- NULL
  exposure <- table(d$group, d$scenario)
  stopifnot(all(exposure == n * tasks / scenarios))
  d
}

simulate_dataset <- function(n, p0, delta, participant_sd, scenario_sd,
                             slope_sd, seed, intercepts = NULL) {
  set.seed(seed)
  d <- make_design(n)
  # Calibration is deterministic for fixed assumptions and can be reused
  # across replicates; this avoids repeating 200k-draw integrations per fit.
  if (is.null(intercepts)) {
    calibration_seed <- seed + 100000L
    if (delta == 0) {
      # The null being tested by this GLMM is equality of conditional fixed
      # group coefficients. Use one common intercept; calibrate it for group A.
      # Random-slope heterogeneity can still make marginal group risks differ.
      b0 <- calibrate_intercept(p0, participant_sd, scenario_sd, 0,
                                seed = calibration_seed)
      intercepts <- c(A = b0, B = b0, C = b0)
    } else {
      bA <- calibrate_intercept(p0, participant_sd, scenario_sd, 0,
                                seed = calibration_seed)
      bB <- calibrate_intercept(p0, participant_sd, scenario_sd, slope_sd,
                                seed = calibration_seed)
      bC <- calibrate_intercept(p0 + delta, participant_sd, scenario_sd, slope_sd,
                                seed = calibration_seed)
      intercepts <- c(A = bA, B = bB, C = bC)
    }
  }
  stopifnot(all(c("A", "B", "C") %in% names(intercepts)),
            all(is.finite(intercepts)))
  bA <- unname(intercepts["A"])
  bB <- unname(intercepts["B"])
  bC <- unname(intercepts["C"])
  # Calibration must not advance the data-generation RNG stream. Reset it
  # after either cached or inline calibration so both paths are identical.
  set.seed(seed)
  scenario_intercept <- rnorm(40L, 0, scenario_sd)
  scenario_b <- rnorm(40L, 0, slope_sd)
  scenario_c <- rnorm(40L, 0, slope_sd)
  participant_effect <- rnorm(3L * n, 0, participant_sd)
  pid_index <- match(d$participant, unique(d$participant))
  sid_index <- as.integer(d$scenario)
  eta <- bA + (bB - bA) * d$isB + (bC - bA) * d$isC +
    participant_effect[pid_index] + scenario_intercept[sid_index] +
    scenario_b[sid_index] * d$isB + scenario_c[sid_index] * d$isC
  d$y <- rbinom(nrow(d), 1L, inv_logit(eta))
  d
}

holm_two <- function(p1, p2, alpha = 0.05) {
  p <- c(p1, p2)
  ord <- order(p)
  pass <- rep(FALSE, 2L)
  if (p[ord[1L]] <= alpha / 2) {
    pass[ord[1L]] <- TRUE
    if (p[ord[2L]] <= alpha) pass[ord[2L]] <- TRUE
  }
  pass
}

fit_one <- function(d) {
  fit <- tryCatch(
    suppressWarnings(glmer(
      y ~ group + (1 | participant) + (1 | scenario) +
        (0 + isB | scenario) + (0 + isC | scenario),
      data = d, family = binomial(link = "logit"),
      control = glmerControl(optimizer = "bobyqa",
                             optCtrl = list(maxfun = 100000))
    )),
    error = function(e) NULL
  )
  if (is.null(fit)) {
    return(list(ok = FALSE, singular = NA, h1 = FALSE, h2 = FALSE,
                estimate_h1 = NA_real_, estimate_h2 = NA_real_))
  }
  convergence_messages <- fit@optinfo$conv$lme4$messages
  # lme4 reports a boundary/singular fit in the same message collection as
  # optimizer convergence warnings. Singularity is a model diagnostic, not by
  # itself optimizer failure; retain such fits in the all-replicate analysis
  # and report them separately below.
  nonboundary_messages <- nonboundary_convergence_messages(convergence_messages)
  optimizer_code <- fit@optinfo$conv$opt
  if (length(nonboundary_messages) > 0L ||
      (!is.null(optimizer_code) && any(optimizer_code != 0))) {
    return(list(ok = FALSE, singular = isSingular(fit),
                h1 = FALSE, h2 = FALSE,
                estimate_h1 = NA_real_, estimate_h2 = NA_real_))
  }
  cf <- fixef(fit)
  v <- as.matrix(vcov(fit))
  if (!all(c("groupB", "groupC") %in% names(cf))) {
    return(list(ok = FALSE, singular = isSingular(fit),
                h1 = FALSE, h2 = FALSE,
                estimate_h1 = NA_real_, estimate_h2 = NA_real_))
  }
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
  list(ok = TRUE, singular = isSingular(fit),
       h1 = decision[1L], h2 = decision[2L],
       estimate_h1 = e1, estimate_h2 = e2)
}

run_glmm_power <- function(n = 60L, p0 = 0.70, delta = 0.07,
                           participant_sd = 0.70, scenario_sd = 0.50,
                           slope_sd = 0.35, reps = 100L,
                           seed = 20261230L) {
  stopifnot(n >= 20L, n %% 2L == 0L, reps >= 20L,
            p0 > 0.05, p0 + delta < 0.95, delta >= 0,
            participant_sd >= 0, scenario_sd >= 0, slope_sd >= 0)
  # Marginal intercept calibration is invariant across Monte Carlo replicates.
  # Compute it once, then reuse the exact same values for every generated data set.
  calibration_seed <- seed + 100000L
  if (delta == 0) {
    # Calibrate group A's marginal baseline, then keep the same conditional
    # fixed intercept in A/B/C. This is the null for the fitted group contrasts.
    b0 <- calibrate_intercept(p0, participant_sd, scenario_sd, 0,
                              seed = calibration_seed)
    intercepts <- c(A = b0, B = b0, C = b0)
  } else {
    bA <- calibrate_intercept(p0, participant_sd, scenario_sd, 0,
                              seed = calibration_seed)
    bB <- calibrate_intercept(p0, participant_sd, scenario_sd, slope_sd,
                              seed = calibration_seed)
    bC <- calibrate_intercept(p0 + delta, participant_sd, scenario_sd, slope_sd,
                              seed = calibration_seed)
    intercepts <- c(A = bA, B = bB, C = bC)
  }
  outcomes <- vector("list", reps)
  for (i in seq_len(reps)) {
    d <- simulate_dataset(n, p0, delta, participant_sd, scenario_sd,
                          slope_sd, seed + 17L * i, intercepts = intercepts)
    outcomes[[i]] <- fit_one(d)
  }
  ok <- vapply(outcomes, function(x) isTRUE(x$ok), logical(1))
  singular <- vapply(outcomes, function(x) isTRUE(x$singular), logical(1))
  h1 <- vapply(outcomes, function(x) isTRUE(x$h1), logical(1))
  h2 <- vapply(outcomes, function(x) isTRUE(x$h2), logical(1))
  rate <- function(x) mean(x)
  nonsingular <- ok & !singular
  list(
    status = "GLMM_simulation_sensitivity_not_confirmatory",
    n_per_group = n, repetitions = reps, seed = seed,
    assumptions = list(
      baseline_marginal_probability = p0,
      target_marginal_risk_difference_C_vs_A_in_alternative = delta,
      null_hypothesis = "equal conditional fixed group coefficients; marginal risks may differ because scenario random-slope variances differ",
      participant_random_intercept_sd_logit = participant_sd,
      scenario_random_intercept_sd_logit = scenario_sd,
      scenario_random_slope_sd_logit_for_B_vs_A_and_C_vs_A = slope_sd,
      design = "exact cyclic balance: 20 of 40 positive scenarios per participant; each scenario exposed n/2 times per group",
      fitted_model = "binomial-logit GLMM: group fixed effect; participant random intercept; scenario random intercept and independent B-vs-A/C-vs-A random slopes",
      inference = "one-sided Wald z contrasts C-A and C-B, Holm familywise alpha 0.05"
    ),
    successful_fits = sum(ok), failed_fits = sum(!ok),
    singular_fits = sum(singular, na.rm = TRUE),
    singular_successful_fits = sum(singular & ok, na.rm = TRUE),
    nonsingular_successful_fits = sum(nonsingular),
    h1_rejection_rate_all_replicates = rate(h1),
    h2_rejection_rate_all_replicates = rate(h2),
    both_rejection_rate_all_replicates = rate(h1 & h2),
    h1_rejection_rate_nonsingular_only =
      if (any(nonsingular)) rate(h1[nonsingular]) else NA_real_,
    h2_rejection_rate_nonsingular_only =
      if (any(nonsingular)) rate(h2[nonsingular]) else NA_real_,
    both_rejection_rate_nonsingular_only =
      if (any(nonsingular)) rate(h1[nonsingular] & h2[nonsingular]) else NA_real_,
    monte_carlo_se_h1 = sqrt(rate(h1) * (1 - rate(h1)) / reps),
    monte_carlo_se_h2 = sqrt(rate(h2) * (1 - rate(h2)) / reps),
    monte_carlo_se_both = sqrt(rate(h1 & h2) * (1 - rate(h1 & h2)) / reps)
  )
}

if (sys.nframe() == 0L) {
  args <- commandArgs(trailingOnly = TRUE)
  get_arg <- function(flag, default) {
    i <- match(flag, args)
    if (is.na(i) || i == length(args)) default else args[i + 1L]
  }
  result <- run_glmm_power(
    n = as.integer(get_arg("--n", "60")),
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
