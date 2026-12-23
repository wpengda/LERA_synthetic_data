"""Step 2. Turn each person's life narrative into a persona profile.

The other scripts use these functions, so this file does not need to be run.

Each simulated worker is based on one real person. The profile contains the
interview questions and that person's own answers. It contains no survey
answers and no labels such as race or gender.

The same people also completed the BFI-2. analyses/analyze.R reads their actual answers
from the data file as the human benchmark. They are never shown to the LLM.
"""
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent

NO_ANSWER = {"", "na", "n/a", "nan", "none", "."}


def make_narrative(answers, questions):
    """Combine questions and answers. Questions without an answer are skipped."""
    parts = []
    for q, wording in questions.items():
        answer = str(answers.get(q) or "").strip()
        if answer.lower() not in NO_ANSWER:
            parts.append(f"Question: {wording}\nAnswer: {answer}")
    return "\n\n".join(parts)


def load_questions(config):
    metadata = json.loads((ROOT / config["metadata_file"]).read_text(encoding="utf-8"))
    return {k: v["description"] for k, v in metadata.items()
            if isinstance(v, dict) and v["type"] == "text"}


def load_profiles(config):
    """Return profile_id and narrative for the people with ID 1 to n_people.

    profile_id is the ID in the data file. The IDs were assigned in random order.
    """
    people = json.loads((ROOT / config["narrative_file"]).read_text(encoding="utf-8"))
    questions = load_questions(config)
    profiles = pd.DataFrame({"profile_id": [p["ID"] for p in people],
                             "narrative": [make_narrative(p, questions) for p in people]})
    return profiles.sort_values("profile_id", ignore_index=True).head(config["n_people"])
