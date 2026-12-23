"""Test one request with the first person in the data file. Saves nothing.

This sends that person's narrative to the provider of the model.

  python generate/test_item_assessment.py                   first model in config/config.json
  python generate/test_item_assessment.py claude-opus-5     any other supported model
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pandas as pd

from generate.make_profiles import load_profiles
from generate.run_item_assessment import ask_one_person
from prompts.prompts import SCALE, read_answers

config = json.loads((ROOT / "config" / "config.json").read_text())
items = pd.read_csv(ROOT / "data" / "items.csv")
model = {"label": "test", "model_id": sys.argv[1]} if len(sys.argv) > 1 else config["models"][0]

person = load_profiles(config).to_dict("records")[0]

record = ask_one_person(model, "A", "ascending", person, items, config["seed"])
print(f"Model: {record['model_returned']}\nRaw response: {record['raw_response']}\n")
result = read_answers(record["raw_response"], record["item_order"])
if result is None:
    raise SystemExit("The response is incomplete or invalid.")
for item in items.itertuples():
    print(f"{item.id:<7} {result[item.id]} = {SCALE[result[item.id]]:<20} {item.text}")
