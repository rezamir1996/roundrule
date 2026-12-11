# RoundRule

A figure has to obey the precision its own report declares.

Every financial, KPI and diligence pack opens with a precision note: "amounts in thousands",
"figures rounded to the nearest hundred", "rounded to the nearest million". The note is the
contract the document makes about its own numbers, and it is the first thing a paste from
another sheet breaks. One column arrives in units, the note still says thousands, and every
downstream total is off by a factor of a thousand while no single number looks wrong on its
own.

Nobody checks this by hand because the check is arithmetic across the whole document.
`RoundRule` does the arithmetic: the model locates two things, the contract decides.

## What the model does and what code does

The model answers two narrow questions about one numbered document:

1. which sentence states the rounding convention,
2. which sentences report figures.

It never sees a verdict, never produces a number, never divides. Everything after the
reading is contract code:

| step | code | what it does |
|---|---|---|
| 1 | `_units` | numbers the sentences; a document that cannot be numbered in full is refused, not trimmed |
| 2 | `_unit` | reads the declared unit out of the convention sentence: `nearest <unit>` or `in <unit>` over ten, hundred, thousand, million, billion |
| 3 | `_figure_tokens` | reads whole figures out of a sentence and canonicalises `1,200` to `1200`; a decimal figure is not checked because it cannot be a multiple |
| 4 | `_is_year` | a four digit figure between 1900 and 2100 is a year, not an amount, and is skipped |
| 5 | `check` | divides every remaining figure by the declared unit; a non-zero remainder is a figure that ignores the declared precision, and it is stored with its sentence |

The value compared between validators is the contract's own print of what it located,
`OK:c=2|f=s2+s3`, never free text, so a re-worded or re-punctuated sentence cannot split a
vote.

## Verdicts

| verdict | meaning |
|---|---|
| `ON_PRECISION` | every figure checked is a multiple of the declared unit |
| `OFF_PRECISION` | at least one figure is not, and each one is named with its sentence |
| `NO_CONVENTION` | the report never states a unit the contract understands |
| `NO_FIGURES` | the convention is stated but no figure was reported |
| `UNUSABLE` | the reading could not be turned into sentence numbers |

`is_on_precision` is true only for `ON_PRECISION`. It is false for `NO_CONVENTION`, for
`NO_FIGURES`, for `UNUSABLE` and for an unknown case, so a consumer that reads one boolean
cannot certify a report whose precision note it could not read.

## Deploy

```
contract file : contracts/round_rule.py
class name    : RoundRule
constructor   : site_label, 3 to 64 characters
```

## Write method

```
check(case_id: str, text: str) -> str
```

`case_id` is 2 to 32 characters of letters, digits, `-`, `_` or `.`, and is written once.
`text` is 20 to 4000 characters and 60 sentences at most. Each call returns the verdict and
stores the reading.

## Read methods

| method | returns |
|---|---|
| `is_on_precision(case_id)` | the single boolean a downstream contract should read |
| `verdict_of(case_id)` | one of the five verdicts, `""` for an unknown case |
| `convention_of(case_id)` | sentence, unit word and unit value, for example `s1 thousand 1000` |
| `word_of(case_id)` | the unit word, `thousand` for example |
| `unit_of(case_id)` | the declared unit as a number, `0` when none |
| `figures_of(case_id)` | every figure checked, with its sentence, for example `s2:12000 s3:4000` |
| `off_of(case_id)` | `s3:11500`, every figure that ignores the declared unit |
| `counts_of(case_id)` | `"2,1"`, figures checked, figures off |
| `unit_count_of(case_id)` | how many sentences the document was numbered into |
| `unit_text(case_id, n)` | the exact sentence behind a number |
| `text_of(case_id)` | the document as stored |
| `case_count()` / `config()` / `site_name()` | deployment state |

## Honest limits

The unit list is closed and English. A report that declares its precision in another
language, or with a symbol, is `NO_CONVENTION` rather than guessed at. The contract checks
the figures the model located, not every number in the document, so a figure in a sentence
the model did not name is not judged. Years are skipped by their four digit range, so a
report whose genuine amounts are all between 1900 and 2100 would be under checked.

## Why this is deterministic

Two validators can word their reading differently and still agree, because what crosses the
boundary is a canonical signal the contract builds itself. Disagreement is a reading that
names a different convention sentence or a different set of figure sentences. Both sides do
the same arithmetic afterwards, so the verdict is a pure function of the agreed reading.

## Test

```
python -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python scripts/prepare_test_sdk.py
.venv/bin/pytest tests/direct -q
```

37 direct mode tests: the splitter, the unit reader, the figure reader, the year rule, all
five verdicts, the validator accepting an agreeing reading and rejecting seven kinds of
disagreeing or broken one, every refusal path, and the views after a check. No network, no
Studio, the GenVM runs in memory.

## License

MIT
