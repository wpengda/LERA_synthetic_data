# Synthetic Data Generation Card

**The answers in `generate/output/` and `analyses/output/` are synthetic.** A large language model generated them. The only human data are the life narratives and BFI-2 answers in `data/`, and the human benchmark results in the analysis tables.

This card follows Table 2 of "Using Generative AI to Create Synthetic Data for Labor and Employment Relations Research." Text in [brackets] still needs to be filled in.

## Intended use

- **Research purpose:** Show how synthetic data can be used to screen draft survey items before human data are collected.
- **Intended application:** Preliminary evaluation of ten draft conscientiousness items for customer service representatives.
- **Limits on use:** Not evidence about actual workers or applicants. Not evidence of validity or fairness, and not a basis for hiring decisions. The items need to be tested with human participants.

## Population and profiles

- **Population:** Undergraduate students and working adults who took part in the Personality Structured Interview (PSI) study (Wang et al., 2026).
- **Profiles:** 300, each based on one real person.
- **Profile attributes:** The person's own answers to up to 32 open-ended questions about their life. Unanswered questions are left out. No survey answers and no race, gender, or age labels were added, but people may mention such details in their own words.
- **Empirical source:** The public PSI dataset (357 people), https://github.com/isle-dev/PSI. Undergraduates were recruited from a large public university in the U.S. Midwest, and working adults through Prolific and CloudResearch Connect. The study had Institutional Review Board approval, and all participants gave informed consent.
- **Citation:** Wang, P., Zou, H., Jiang, H., Chen, H., Sun, T., Yi, X., Xiao, Z., & Oswald, F. L. (2026). Generative personality simulation via theory-informed structured interview. *European Chapter of the Association for Computational Linguistics (EACL)*. https://doi.org/10.18653/v1/2026.eacl-long.82
- **Sampling procedure:** The first 300 people in the PSI dataset (IDs 1 to 300).

## Prompts and measures

- **Complete prompts:** `prompts/prompts.py`. Run `python prompts/print_prompts.py` to print one in full.
- **Scenario:** The model reads the interview and answers a survey as that person would. There is no experimental manipulation.
- **Items:** 22 items in `data/items.csv`. Ten are new. Three of these have a designed problem: N8 is too easy to agree with, N9 reflects a different trait, and N10 asks about two things at once. The other 12 are the BFI-2 conscientiousness items.
- **Response options:** 1 = Disagree strongly, 2 = Disagree a little, 3 = Neutral; no opinion, 4 = Agree a little, 5 = Agree strongly.
- **Scoring:** Items marked `reverse` in `data/items.csv` are scored as 6 minus the answer. Scale scores are item means.
- **Item order:** Random for each person and the same in all four conditions (seed 2026).

## Data generation

- **Model:** `gemini-4-neon` (Google), through the Gemini API. The API reported only this name, without a more specific version, so the same name may later refer to a changed model.
- **Dates:** December 22 to 23, 2026 (US Eastern time). Each response has a UTC timestamp.
- **Decoding settings:** Temperature and reasoning effort were not set, so the model's defaults applied. According to Google's documentation at the time, these were a fixed temperature of 1.0 and high reasoning.
- **Sample size:** 300 people x 2 instructions x 2 response-option orders = 1,200 responses, in four datasets of 300.
- **Repeated generations per profile:** One per condition, so four per person. Responses from the same profile are not independent. The four datasets are therefore analyzed separately and not pooled.
- **Independence:** Each response came from a separate request with no shared conversation.
- **Failed requests:** Some requests failed because the service was overloaded or the run was interrupted. They were sent again until each person had one saved response in every condition.

## Internal checks and robustness

- **Exclusion criteria:** Unreadable or incomplete answers (including refusals), values outside 1 to 5, and the same answer to every item.
- **Exclusion rate:** 0 of 1,200 (0%) for each reason.
- **Rules for flagging items:** More than 50% of people choose the same endpoint, corrected item-total correlation below .30, or standardized CFA loading below .50.

| Comparison | Result |
| --- | --- |
| Across the two instructions and two response-option orders | The same two items were flagged in all four datasets: N8 (76% to 79% chose the highest option) and N9 (loadings -.07 to -.03) |
| Designed problem that was not detected | N10 was not flagged in any dataset (loadings .61 to .66) |
| CFA, all ten items | CFI .88 to .92, RMSEA .12 to .15, SRMR .06 to .07 |
| CFA without N8 and N9, same people | CFI .93 to .97, RMSEA .10 to .14, SRMR .03 to .04 |

## Human validation

- **Human benchmark:** The same 300 people's own answers to the 12 BFI-2 conscientiousness items. The model never saw them.
- **Evaluation criteria:** Means, SDs, item-total correlations, and loadings were compared with 95% bootstrap intervals for the human values (500 resamples). No pass or fail cutoff was set in advance.

Main findings (instructions A, ascending options):

| Measure | Synthetic | Human |
| --- | --- | --- |
| Coefficient alpha | .97 | .91 |
| Three-facet CFA: CFI | .95 | .86 |
| Three-facet CFA: RMSEA | .11 | .13 |
| Three-facet CFA: SRMR | .04 | .07 |

- **Similar to the human data:** The pattern of loadings (Tucker's congruence = .99). Synthetic scores correlated .58 with the same person's actual BFI-2 score.
- **Different from the human data:** Synthetic answers were too consistent. Loadings and item-total correlations were above the human interval for all 12 items. Means were above it for 10 of 12 items. SDs were below it for 10 of 12 items, and averaged 78% of the human SDs.

Remaining limitations:

- People have not yet answered the ten new items.
- Only one human sample was available.
- The BFI-2 is a published measure that the model may know from its training data, so agreement on these items may overstate accuracy on new items.

## Documentation and access

- **Repository:** [Link]
- **Code:** `generate/` (generation), `analyses/analyze.R` (analysis), `config/config.json` (settings).
- **Raw outputs:** `generate/output/synthetic_raw_responses.jsonl`. Each record has the condition, person ID, timestamp, model name, item order, and full response. It stores a hash of the prompt, not its text. The code can rebuild the prompt from the files in `data/`.
- **Processed data:** `analyses/output/synthetic_clean_responses.csv`, with one row per person and condition.
- **Life narratives:** Publicly available in the PSI repository, https://github.com/isle-dev/PSI. The PSI authors screened the shared data to remove personally identifiable information.
- **Contact:** [Name and email]
