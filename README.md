# Evaluating draft survey items with synthetic data

Code for the example in Section 5 of "Using Generative AI to Create Synthetic Data for Labor and Employment Relations Research."

The example evaluates ten draft items for a conscientiousness measure that could be used in hiring customer service representatives. An LLM (Gemini Neon) answers the items as 300 simulated workers, each based on one person's life narrative. The answers then go through the usual steps of scale development: item distributions, item-total correlations, and confirmatory factor analysis (CFA).

Two features make it possible to judge the results:

- Three of the ten items have a known problem, so you can see which problems the procedure catches.
- The same 300 people completed the BFI-2. Their actual answers to its 12 conscientiousness items serve as the human benchmark.

## Files

| Folder or file | What it contains | Step in Section 4 |
| --- | --- | --- |
| `data/` | Life narratives and BFI-2 answers of the 300 people, question wording, and the 22 survey items (`items.csv`) | 2, 3 |
| `prompts/` | All prompt text (`prompts.py`) and a script that prints a complete prompt | 3 |
| `config/` | Settings (`config.json`) and the code that calls the LLM (`config.py`) | 4 |
| `generate/` | Turns narratives into persona profiles, sends the prompts, and saves every raw response in `generate/output/` | 2, 4 |
| `analyses/` | `analyze.R`: item analysis, CFA, and comparison with human data. Results are in `analyses/output/` | 5, 6 |
| `generation_card.md` | Record of how the data were generated and checked | Documentation |

The people are the first 300 in the public Personality Structured Interview (PSI) dataset (https://github.com/isle-dev/PSI). `profile_id` in the output is the same as `ID` in the data file. If you use the data, cite:

> Wang, P., Zou, H., Jiang, H., Chen, H., Sun, T., Yi, X., Xiao, Z., & Oswald, F. L. (2026). Generative personality simulation via theory-informed structured interview. *European Chapter of the Association for Computational Linguistics (EACL)*. https://doi.org/10.18653/v1/2026.eacl-long.82

## How to run it

You need Python 3.9 or later and R 4.1 or later. Run every command from the project folder.

```
pip install -r requirements.txt
Rscript -e 'install.packages(c("jsonlite", "psych", "lavaan"), repos = "https://cloud.r-project.org")'
```

### Repeat the analysis

This uses the saved responses. It needs no API key and costs nothing.

```
Rscript analyses/analyze.R
```

### Read a prompt

This prints one complete prompt and sends nothing.

```
python prompts/print_prompts.py
```

### Generate new data

**This sends the narratives, which are participants' own words, to the LLM provider.** Check that your ethics approval and consent form allow this. If they do not, use a model that runs on your own computer or institution's servers.

1. Copy `.env.example` to `.env` and add your API key. Never upload `.env`.
2. Choose the model in `config/config.json`.
3. Move `generate/output/synthetic_raw_responses.jsonl` to another folder. Otherwise the program sees that all requests are done and sends nothing.
4. Run:

```
python generate/test_item_assessment.py            # one request, not saved
python generate/run_item_assessment.py --limit 5   # small pilot, then read the raw responses
python generate/run_item_assessment.py             # full run
Rscript analyses/analyze.R
```

The full run has 300 people x 2 instructions x 2 response-option orders = 1,200 requests, or roughly 2.6 million input tokens. It took about 45 minutes when the provider was not busy. Keep the computer awake. If the run stops or some requests fail, run the same command again. It continues where it stopped.

The model name decides the provider:

| `model_id` | Provider | Key in `.env` |
| --- | --- | --- |
| `gemini-...` | Google Gemini | `GEMINI_API_KEY` |
| `gpt-...` | OpenAI | `OPENAI_API_KEY` |
| `claude-...` | Anthropic | `ANTHROPIC_API_KEY` |
| `vendor/model` | Together AI | `TOGETHER_API_KEY` |
| `openrouter:vendor/model` | OpenRouter | `OPENROUTER_API_KEY` |

Use `null` for `temperature` if a model does not accept it. This includes `gemini-4-neon` and recent Claude models. `reasoning_effort` can be `"low"`, `"medium"`, or `"high"`; `null` uses the model's default. For a model on your own computer, add `"base_url"` (for example `"http://localhost:11434/v1"`).

## What the LLM sees

Each request contains one person's interview, all 22 items, and the response options. The LLM is asked to answer as that person would. It never sees the person's actual survey answers, and no race or gender labels are added.

Each person answers under four conditions: two wordings of the instructions (A and B), each with the response options in ascending and descending order. The items appear in a different random order for each person, which stays the same across the four conditions. Each condition gives one dataset. The main results use instructions A with ascending options.

## What the analysis does

1. **Cleaning.** Removes incomplete answers, values outside the scale, and identical answers to every item.
2. **Item analysis and CFA.** Mean, SD, skew, kurtosis, share choosing the lowest and highest option, corrected item-total correlation, and alpha if the item is dropped. Then a one-factor CFA of all ten new items with robust maximum likelihood, because the items were written to measure one trait. Reports standardized loadings, CFI, TLI, RMSEA, and SRMR.
3. **Flagging.** An item is flagged if more than 50% of people choose the same endpoint, its item-total correlation is below .30, or its standardized CFA loading is below .50. The loading rule follows a common guideline (at least .50, ideally .70; Hair et al., *Multivariate Data Analysis*). The 50% rule was set for this example. The rules are in `config/config.json`.
4. **CFA without the flagged items.** This uses the same people who were used to flag the items, so better fit is expected. Confirm it with new data, ideally from people.
5. **Comparison with human data.** For the 12 BFI-2 items, compares means, SDs, item-total correlations, factor loadings (Tucker's congruence), and the fit of the three-facet model. Also correlates each simulated worker's score with the score of the actual person.

Steps 1 to 4 are repeated in all four datasets, which shows whether the conclusions depend on the instructions or the order of the response options.

| File in `analyses/output/` | Content |
| --- | --- |
| `table3_new_items.csv` | Results for the ten new items (Table 3) |
| `table4_benchmark_items.csv` | Synthetic and human results for the BFI-2 items (Table 4), with 95% bootstrap intervals for the human values |
| `item_analysis_by_dataset.csv` | Item results in each dataset |
| `model_fit_by_dataset.csv` | Alpha and CFA fit in each dataset |
| `validation_summary.csv`, `benchmark_three_facet_cfa.csv` | Overall comparison with human data |
| `synthetic_clean_responses.csv` | Synthetic answers after cleaning, before reverse-scoring |
| `excluded_responses.csv` | Responses that were removed, with the reason |
