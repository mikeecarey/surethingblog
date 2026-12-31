# Sure Thing or not?

Michael's public predictions. `calls.json` holds the calls; `scripts/score.py` settles them from the site's own data and writes `site/data/predictions.json`, which `site/predictions.html` shows. Nothing in this folder is public.

Only add a call that Michael chose. Each one looks like this:

```json
{
  "id": "2027-mortgage-below-7",
  "question": "Will the 30-year mortgage rate drop below 7% by the end of June?",
  "call": "yes",
  "confidence": 70,
  "made": "2027-01-02",
  "why": "One or two sentences in Michael's words. Optional.",
  "due": "2027-07-01",
  "label": "30-year mortgage rate", "unit": "pct2", "source": "Freddie Mac, via FRED",
  "test": {"data": "rates", "col": "mtg30", "when": "any", "from": "2027-01-02", "to": "2027-06-30", "op": "<", "value": 7}
}
```

- `call`: "yes" or "no". `confidence`: how sure, from 50 to 99.
- `due`: the day the last reading that counts should be published.
- `test`: `data` and `col` name a file and column in `site/data/`. `from` and `to` are the dates of the readings, not of their release (monthly data is dated the 1st of its month).
  - `"when": "any"`: the answer is yes as soon as one reading from `from` to `to` passes, and no if none has by the end.
  - `"when": "at"`: only the reading dated exactly `to` counts.
- `unit`: `pct1`, `pct2`, `int` or `mil` (millions).
- No series for it? Leave out `test`, and add `"answer": "yes"` or `"no"`, `"settled": "YYYY-MM-DD"` and `"note"` when it's known.

Once a call is published it's locked: `score.py` stops if its question, call, confidence, date or test changes, or if it is removed. A settled call keeps the reading that settled it, even if the data is revised later.
