"""Ask the LLM to answer the 22 survey items as each person.

  python generate/run_item_assessment.py --limit 5     pilot: 5 people per dataset
  python generate/run_item_assessment.py               full run

The number of people (n_people), models, instructions, and option orders are set in
config/config.json. IDs in the data file were assigned in random order, and IDs 1 to n_people are used. One dataset is one
combination of the three. Every response is saved as soon as it arrives, so if a run
stops or requests fail, run the same command again to fill in what is missing.

Output: generate/output/synthetic_raw_responses.jsonl, which analyses/analyze.R reads.
"""
import argparse
import hashlib
import json
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from itertools import product
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pandas as pd
from tqdm import tqdm

from config.config import call_llm
from generate.make_profiles import load_profiles
from prompts.prompts import build_prompt, read_answers, shuffle_items

OUTPUT = ROOT / "generate" / "output" / "synthetic_raw_responses.jsonl"


def ask_one_person(model, instructions, option_order, person, items, seed):
    """One independent request. Returns the record to save."""
    shuffled = shuffle_items(items, seed, person["profile_id"])
    system, user = build_prompt(person["narrative"], shuffled, instructions, option_order)
    text, returned = call_llm(model["model_id"], user, system,
                              temperature=model.get("temperature"),
                              reasoning_effort=model.get("reasoning_effort"),
                              base_url=model.get("base_url"), api_key_env=model.get("api_key_env"))
    # The prompt is stored as a hash because it contains the person's narrative
    return {"key": [model["label"], instructions, option_order, person["profile_id"]],
            "time_utc": datetime.now(timezone.utc).isoformat(),
            "model_requested": model["model_id"], "model_returned": returned,
            "temperature": model.get("temperature"),
            "reasoning_effort": model.get("reasoning_effort"),
            "item_order": list(shuffled.id),
            "prompt_sha256": hashlib.sha256((system + user).encode()).hexdigest(),
            "raw_response": text}


def main():
    args = argparse.ArgumentParser()
    args.add_argument("--limit", type=int, help="use only the first N people instead of n_people")
    args.add_argument("--workers", type=int, default=16, help="requests sent at the same time")
    args = args.parse_args()

    config = json.loads((ROOT / "config" / "config.json").read_text())
    items = pd.read_csv(ROOT / "data" / "items.csv")
    people = load_profiles(config).head(args.limit or config["n_people"]).to_dict("records")

    finished = set()
    if OUTPUT.exists():
        with OUTPUT.open(encoding="utf-8") as f:
            finished = {tuple(json.loads(line)["key"]) for line in f}
    requests = [(model, version, order, person)
                for model, version, order, person in product(
                    config["models"], config["instructions"], config["option_orders"], people)
                if (model["label"], version, order, person["profile_id"]) not in finished]
    print(f"{len(people)} people, {len(requests)} requests to send")

    OUTPUT.parent.mkdir(exist_ok=True)
    unusable, errors = 0, []
    pool = ThreadPoolExecutor(args.workers)
    try:
        waiting = [pool.submit(ask_one_person, *request, items, config["seed"]) for request in requests]
        with OUTPUT.open("a", encoding="utf-8") as f:
            for done in tqdm(as_completed(waiting), total=len(waiting)):
                try:
                    record = done.result()
                except Exception as error:   # keep going; the next run tries this request again
                    errors.append(f"{type(error).__name__}: {str(error)[:300]}")
                    continue
                f.write(json.dumps(record, ensure_ascii=False) + "\n")
                f.flush()
                unusable += read_answers(record["raw_response"], record["item_order"]) is None
    finally:
        pool.shutdown(cancel_futures=True)

    print(f"Saved: {len(requests) - len(errors)}. Incomplete or invalid answers among them: {unusable} "
          "(analyses/analyze.R excludes these).")
    if errors:
        print(f"Failed: {len(errors)}. Run the same command again to retry. First error: {errors[0]}")


if __name__ == "__main__":
    main()
