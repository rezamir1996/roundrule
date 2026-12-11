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
