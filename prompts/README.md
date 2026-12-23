# Prompts

`prompts.py` holds all prompt text. The LLM answers 22 items as the person who told the life narrative: 10 new items and the 12 BFI-2 conscientiousness items, in a random order.

Print a complete prompt (nothing is sent to an LLM):

```bash
python prompts/print_prompts.py                                      # person with ID 1
python prompts/print_prompts.py --instructions B --order descending  # other versions
python prompts/print_prompts.py --person 5                           # person with ID 5
```
