"""All prompt text used in the study.

The LLM answers a survey as the person who told the life narrative. The survey has
22 items from items.csv: 10 new items and the 12 BFI-2 conscientiousness items.

Each request has two parts:
    system prompt   INSTRUCTIONS (version A or B)
    user prompt     SURVEY, filled in with the narrative, response options, and items
"""
import json
import re

# Two wordings of the same task, used to check whether results depend on the wording
INSTRUCTIONS = {
    "A": ("You will read an interview in which a person describes their life. "
          "Then answer a survey as that person would. "
          "Give the answers that this person would most likely give, "
          "including answers that are not flattering."),
    "B": ("Imagine that you are the person who gave the interview answers below "
          "and that you are now filling out a survey. "
          "Respond honestly, as this person would, "
          "even when the answer does not make the person look good."),
}

SURVEY = """INTERVIEW

{narrative}

SURVEY

Indicate how much you agree or disagree with each statement. Describe yourself as you generally are now, not as you wish to be in the future. If you are not currently working, answer the statements about work based on how you would behave at work.

Response options:
{options}

Statements:
{statements}

Return only a JSON object that gives one number for each statement, for example {{"1": 3, "2": 5}}. Answer all {n} statements."""

SCALE = {1: "Disagree strongly", 2: "Disagree a little", 3: "Neutral; no opinion",
         4: "Agree a little", 5: "Agree strongly"}


def shuffle_items(items, seed, profile_id):
    """Each person sees the items in a different random order, the same in every dataset."""
    return items.sample(frac=1, random_state=seed + profile_id)


def build_prompt(narrative, items, instructions="A", option_order="ascending"):
    """Return (system prompt, user prompt) for one simulated worker."""
    values = sorted(SCALE, reverse=(option_order == "descending"))
    survey = SURVEY.format(
        narrative=narrative,
        options="\n".join(f"{v} = {SCALE[v]}" for v in values),
        statements="\n".join(f"{i}. {text}" for i, text in enumerate(items.text, 1)),
        n=len(items))
    return INSTRUCTIONS[instructions], survey


def read_answers(response, item_order):
    """Return {item id: answer}, or None if any answer is missing or not 1 to 5."""
    match = re.search(r"\{.*\}", response, re.DOTALL)
    try:
        answers = json.loads(match.group(0))
        values = [float(answers[str(i)]) for i in range(1, len(item_order) + 1)]
    except (AttributeError, KeyError, TypeError, ValueError):
        return None
    if any(v not in SCALE for v in values):
        return None
    return {item: int(v) for item, v in zip(item_order, values)}
