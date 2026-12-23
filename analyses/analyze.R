# Steps 5 and 6. Item analysis, CFA, and comparison with human data.
#
#   Rscript analyses/analyze.R    run this from the project folder
#
# Reads the LLM's answers from generate/output/ and saves the results in analyses/output/.
#
# Needs the R packages jsonlite, psych, and lavaan.
#
# Order of the analysis, for each synthetic dataset:
#   a. Remove unusable responses.
#   b. Item distributions, item-total correlations, and a one-factor CFA with all new items.
#      Items that break a rule in config/config.json are flagged for review.
#      (An item that everyone answered alike has no variance and is left out of the CFA.)
#   c. CFA again without the flagged items. It uses the same people, so better fit is
#      expected and needs to be checked in new data.
#   d. Benchmark items: compare synthetic answers with the same people's actual answers.

suppressPackageStartupMessages({library(jsonlite); library(psych); library(lavaan)})

responses <- "generate/output/synthetic_raw_responses.jsonl"
out    <- "analyses/output"
dir.create(out, showWarnings = FALSE)
config <- fromJSON("config/config.json")
rules  <- config$flag_rules
items  <- read.csv("data/items.csv")
new_items <- items$id[items$set == "new"]
benchmark <- items$id[items$set == "benchmark"]

people <- fromJSON(config$narrative_file)
human  <- cbind(profile_id = people$ID, people[benchmark])
facets    <- split(benchmark, items$facet[items$set == "benchmark"])
set.seed(config$seed)

# ---- Functions ---------------------------------------------------------------

# Read one saved response. Returns the answers, or the reason it cannot be used.
read_response <- function(record) {
  text <- if (is.null(record$raw_response)) "" else record$raw_response
  json <- regmatches(text, regexpr("(?s)\\{.*\\}", text, perl = TRUE))
  answers <- tryCatch(fromJSON(json), error = function(e) NULL)
  n <- length(record$item_order)
  values <- suppressWarnings(as.numeric(sapply(as.character(seq_len(n)), function(i) {
    v <- answers[[i]]
    if (is.null(v) || length(v) != 1) NA else v
  })))
  if (is.null(answers) || anyNA(values)) return("unreadable or incomplete")
  if (!all(values %in% 1:5)) return("outside the response scale")
  if (length(unique(values)) == 1) return("same answer to every item")
  setNames(values, unlist(record$item_order))
}

# Reverse-score items worded in the opposite direction (five-point scale)
reverse_score <- function(data) {
  for (i in intersect(names(data), items$id[items$reverse == 1])) data[[i]] <- 6 - data[[i]]
  data
}

cronbach_alpha <- function(x) {
  k <- ncol(x)
  k / (k - 1) * (1 - sum(apply(x, 2, var)) / var(rowSums(x)))
}

# Standard item analysis. M, SD, skew, and kurtosis are after reverse-scoring.
item_analysis <- function(x) {
  total <- rowSums(x)
  data.frame(
    item = names(x), M = colMeans(x), SD = apply(x, 2, sd),
    skew = suppressWarnings(psych::skew(x)), kurtosis = suppressWarnings(psych::kurtosi(x)),
    share_lowest = colMeans(x == 1), share_highest = colMeans(x == 5),
    item_total_r = sapply(names(x), function(i) suppressWarnings(cor(x[[i]], total - x[[i]]))),
    alpha_if_dropped = sapply(names(x), function(i) cronbach_alpha(x[names(x) != i])),
    row.names = NULL)
}

# Items that everyone answered alike have no variance and cannot enter a factor analysis
varying <- function(x) names(x)[apply(x, 2, sd) > 0]

FIT <- c(chisq = "chisq.scaled", df = "df.scaled", p = "pvalue.scaled", CFI = "cfi.robust",
         TLI = "tli.robust", RMSEA = "rmsea.robust", SRMR = "srmr")

# CFA with robust maximum likelihood. Returns fit indices and standardized loadings.
run_cfa <- function(model, x) {
  empty <- list(fit = setNames(rep(NA_real_, length(FIT)), names(FIT)), loadings = NULL)
  fit <- tryCatch(suppressWarnings(cfa(model, data = x, estimator = "MLR", std.lv = TRUE)),
                  error = function(e) NULL)
  if (is.null(fit) || !lavInspect(fit, "converged")) return(empty)
  list(fit = setNames(as.numeric(fitMeasures(fit, FIT)), names(FIT)), loadings = std_loadings(fit))
}
one_factor <- function(ids) paste("F =~", paste(ids, collapse = " + "))

# Standardized loadings. The sign of a factor is arbitrary, so most loadings are made positive.
std_loadings <- function(fit) {
  std <- subset(standardizedSolution(fit, se = FALSE), op == "=~")
  setNames(std$est.std * sign(sum(std$est.std)), std$rhs)
}

# Loadings only, without standard errors or fit indices (fast enough for the bootstrap)
one_factor_loadings <- function(x) {
  fit <- tryCatch(suppressWarnings(cfa(one_factor(varying(x)), data = x, std.lv = TRUE,
                                       se = "none", test = "none")), error = function(e) NULL)
  if (is.null(fit) || !lavInspect(fit, "converged")) return(rep(NA_real_, ncol(x)))
  unname(std_loadings(fit)[names(x)])
}
three_facets <- paste(names(facets), "=~", sapply(facets, paste, collapse = " + "), collapse = "\n")

# ---- Step 5a. Read and clean the synthetic responses ---------------------------

records  <- lapply(readLines(responses, encoding = "UTF-8"),
                   fromJSON, simplifyVector = FALSE)
keys     <- as.data.frame(do.call(rbind, lapply(records, function(r) unlist(r$key))))
names(keys) <- c("model", "instructions", "option_order", "profile_id")
keys$profile_id <- as.integer(keys$profile_id)
answers  <- lapply(records, read_response)
usable   <- sapply(answers, is.numeric)
excluded <- cbind(keys[!usable, ], reason = unlist(answers[!usable]))
write.csv(excluded, file.path(out, "excluded_responses.csv"), row.names = FALSE)

clean <- cbind(keys[usable, ], do.call(rbind, lapply(answers[usable], function(a) a[items$id])))
write.csv(clean, file.path(out, "synthetic_clean_responses.csv"), row.names = FALSE)
clean <- clean[order(clean$profile_id), ]
clean <- reverse_score(clean)
human <- reverse_score(human)

# ---- Steps 5b and 5c. Item analysis and CFA in every dataset ----------------------

analyze_dataset <- function(data) {
  x <- data[new_items]
  all_items <- run_cfa(one_factor(varying(x)), x)
  if (is.null(all_items$loadings)) warning("The CFA of all new items did not converge, so every item is flagged.")

  table <- item_analysis(x)
  table$cfa_loading <- if (is.null(all_items$loadings)) NA else all_items$loadings[table$item]
  low <- function(value, minimum) is.na(value) | value < minimum
  problems <- cbind(
    "same endpoint"         = pmax(table$share_lowest, table$share_highest) > rules$max_share_same_endpoint,
    "low item-total r"      = low(table$item_total_r, rules$min_item_total_r),
    "low CFA loading"       = low(table$cfa_loading, rules$min_cfa_loading))
  table$flag <- apply(problems, 1, function(p) paste(colnames(problems)[p], collapse = "; "))

  retained <- table$item[table$flag == ""]
  revised <- if (length(retained) >= 4) run_cfa(one_factor(retained), x) else
    list(fit = all_items$fit * NA, loadings = NULL)
  table$cfa_loading_retained <- if (is.null(revised$loadings)) NA else revised$loadings[table$item]

  summary <- data.frame(
    n = nrow(x), alpha_all = cronbach_alpha(x),
    t(setNames(all_items$fit, paste0(names(FIT), "_all"))),
    items_retained = length(retained), retained = paste(retained, collapse = " "),
    alpha_retained = if (length(retained) > 1) cronbach_alpha(x[retained]) else NA,
    t(setNames(revised$fit, paste0(names(FIT), "_retained"))))
  list(table = table, summary = summary)
}

datasets <- split(clean, clean[c("model", "instructions", "option_order")], drop = TRUE, sep = " | ")
main_name <- paste(unlist(config$main_dataset[c("model", "instructions", "option_order")]), collapse = " | ")
if (!main_name %in% names(datasets)) stop("No usable responses for the main dataset named in config/config.json: ", main_name)
size <- sapply(datasets, nrow)
smallest <- config$min_people
if (any(size < smallest)) {
  message("Skipped because there are fewer than ", smallest, " usable responses: ", paste(names(datasets)[size < smallest], collapse = "; "))
  datasets <- datasets[size >= smallest]
}
if (!main_name %in% names(datasets)) stop("The main dataset is too small for factor analysis. Finish the full run first.")
results  <- lapply(datasets, analyze_dataset)
write.csv(do.call(rbind, Map(cbind, dataset = names(results), lapply(results, `[[`, "table"))),
          file.path(out, "item_analysis_by_dataset.csv"), row.names = FALSE)
model_summary <- do.call(rbind, Map(cbind, dataset = names(results), lapply(results, `[[`, "summary")))
write.csv(model_summary, file.path(out, "model_fit_by_dataset.csv"), row.names = FALSE)

# Table 3: new items in the main dataset, plus how often each item was flagged overall
main <- results[[main_name]]
table3 <- cbind(main$table, times_flagged = rowSums(sapply(results, function(r) r$table$flag != "")))
table3$item_text <- items$text[match(table3$item, items$id)]
write.csv(table3, file.path(out, "table3_new_items.csv"), row.names = FALSE)

# ---- Step 6. Benchmark items: synthetic answers vs. the same people's own answers ------

main_data <- datasets[[main_name]]
synthetic <- main_data[benchmark]
actual    <- human[match(main_data$profile_id, human$profile_id), benchmark]

describe_benchmark <- function(x) {
  cbind(item_analysis(x)[c("M", "SD", "item_total_r")], loading = one_factor_loadings(x))
}
s <- describe_benchmark(synthetic)
h <- describe_benchmark(actual)
# How much would the human results vary in other samples of the same size?
boot <- replicate(500, as.matrix(describe_benchmark(actual[sample(nrow(actual), replace = TRUE), ])))
limits <- apply(boot, c(1, 2), quantile, c(.025, .975), na.rm = TRUE)
table4 <- data.frame(item = benchmark, item_text = items$text[match(benchmark, items$id)],
                     synthetic = s, human = h,
                     human_low = limits[1, , ], human_high = limits[2, , ],
                     same_person_r = mapply(function(a, b) suppressWarnings(cor(a, b)), synthetic, actual))
write.csv(table4, file.path(out, "table4_benchmark_items.csv"), row.names = FALSE)

# Tucker's congruence: 1 means that the two sets of loadings have the same pattern
congruence <- sum(s$loading * h$loading) / sqrt(sum(s$loading^2) * sum(h$loading^2))
pairs <- function(x) cor(x)[lower.tri(diag(length(benchmark)))]
scale_mean <- function(x, ids) rowMeans(x[ids])
new_score <- scale_mean(main_data, main$table$item[main$table$flag == ""])
validation <- c(
  "alpha, synthetic" = cronbach_alpha(synthetic), "alpha, human" = cronbach_alpha(actual),
  "average SD ratio (synthetic / human)" = mean(s$SD / h$SD),
  "congruence of factor loadings" = congruence,
  "correlation between the two sets of inter-item correlations" = cor(pairs(synthetic), pairs(actual)),
  "same-person r, BFI-2 conscientiousness" = cor(rowMeans(synthetic), rowMeans(actual)),
  sapply(setNames(facets, paste("same-person r,", tolower(names(facets)))),
         function(ids) cor(scale_mean(synthetic, ids), scale_mean(actual, ids))),
  "retained new items (synthetic) with actual BFI-2 conscientiousness, r" = cor(new_score, rowMeans(actual)))
facet_fit <- rbind(synthetic = run_cfa(three_facets, synthetic)$fit, human = run_cfa(three_facets, actual)$fit)
write.csv(data.frame(statistic = names(validation), value = validation),
          file.path(out, "validation_summary.csv"), row.names = FALSE)
write.csv(facet_fit, file.path(out, "benchmark_three_facet_cfa.csv"))

# ---- Print the main results ----------------------------------------------------

round_numbers <- function(x) { n <- sapply(x, is.numeric); x[n] <- lapply(x[n], round, 2); x }
cat(sprintf("Responses: %d, excluded: %d (%.1f%%), datasets: %d\nMain dataset: %s\n\n",
            length(records), nrow(excluded), 100 * nrow(excluded) / length(records), length(datasets), main_name))
cat("New items\n")
print(round_numbers(table3[c("item", "M", "SD", "skew", "share_highest", "item_total_r", "alpha_if_dropped",
                             "cfa_loading", "cfa_loading_retained", "times_flagged", "flag")]),
      row.names = FALSE)
cat("\nModel summary by dataset\n")
print(round_numbers(model_summary[c("dataset", "n", "alpha_all", "CFI_all", "RMSEA_all", "SRMR_all",
                                    "items_retained", "alpha_retained", "CFI_retained", "RMSEA_retained", "SRMR_retained")]),
      row.names = FALSE)
cat("\nBenchmark items: synthetic vs. human\n")
print(round_numbers(table4[c("item", "synthetic.M", "human.M", "synthetic.SD", "human.SD", "synthetic.item_total_r",
                             "human.item_total_r", "synthetic.loading", "human.loading", "same_person_r")]), row.names = FALSE)
cat("\nThree-facet CFA of the benchmark items\n"); print(round(facet_fit, 3))
cat("\nValidation summary\n"); print(round(as.matrix(validation), 2)[, 1, drop = TRUE])
