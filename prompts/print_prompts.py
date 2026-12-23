"""Print the exact prompt that the LLM receives. Nothing is sent to an LLM.

  python prompts/print_prompts.py                                    person with ID 1
  python prompts/print_prompts.py --instructions B --order descending
  python prompts/print_prompts.py --person 5                         person with ID 5
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pandas as pd

from generate.make_profiles import load_profiles
from prompts.prompts import INSTRUCTIONS, build_prompt, shuffle_items

args = argparse.ArgumentParser()
args.add_argument("--person", type=int, default=1, help="ID in the data file")
args.add_argument("--instructions", choices=list(INSTRUCTIONS), default="A")
args.add_argument("--order", choices=["ascending", "descending"], default="ascending")
args = args.parse_args()

config = json.loads((ROOT / "config" / "config.json").read_text())
items = pd.read_csv(ROOT / "data" / "items.csv")

people = load_profiles(config).set_index("profile_id")
if args.person not in people.index:
    raise SystemExit(f"--person must be between 1 and {len(people)}.")

shuffled = shuffle_items(items, config["seed"], args.person)
system, user = build_prompt(people.narrative[args.person], shuffled, args.instructions, args.order)

print(f"===== SYSTEM PROMPT (instructions {args.instructions}) =====\n\n{system}\n")
print(f"===== USER PROMPT (options {args.order}) =====\n\n{user}\n")
print("===== NOT SENT: which item is which =====\n")
for i, item in enumerate(shuffled.itertuples(), 1):
    print(f"{i:>2}. {item.id:<7} {item.set}{', reverse-scored' if item.reverse else ''}")
print(f"\nWords in the prompt: {len((system + ' ' + user).split()):,}")
