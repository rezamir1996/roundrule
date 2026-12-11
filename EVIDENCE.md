# RoundRule evidence

Everything below was read back from the deployed contract on GenLayer Studio, not copied
from a local run.

## Deployment

```
contract address : 0x7aBe1a16Ea96b4A97177A4BC658A1b2DE00F8ec2
owner            : 0x74b60694EfBBCF6B5F78240Ed61139282b4C17A9
class name       : RoundRule
constructor arg  : site_label = pack
deploy tx        : 0x0a231f186592436a8e3f87e7c6a550375732fd17dec29b90b6ea6edba49e69b4
status           : FINALIZED
```

The calldata decodes to `args -> ["pack"]`. The contract code stored with the transaction is
19851 bytes with CRLF line endings, which is the repository file 19350 bytes plus one
carriage return per line and minus the final newline. Content is the same code that the
direct mode tests run against.

## State right after deployment

```
site_name()  -> pack
config()     -> pack|0 cases
case_count() -> 0
```

## Three checks, three different verdicts

Each check was a separate write transaction from the owner account, and each one is
FINALIZED.

| case | tx | verdict | `is_on_precision` | convention | figures checked | figures off | counts |
|---|---|---|---|---|---|---|---|
| `r1` | `0xb243dd051ce82cd89d7e6dc1dedc26eb05d363c40a5c3c2e40123a2d2569c5c5` | `ON_PRECISION` | `true` | `s1\|thousand\|1000` | `s2:12000\|s3:4000` | `""` | `2,0` |
| `r2` | `0x49ef118f73873c6544f97974ef3f0180ead7431c6baa0ef4759caf3da1bbb99c` | `OFF_PRECISION` | `false` | `s1\|thousand\|1000` | `s2:12000\|s3:11500` | `s3:11500` | `2,1` |
| `r3` | `0x69e43cf9701bffe30ac5757896bd385352ebadd8332a607dfe82471d52a4f1cc` | `NO_CONVENTION` | `false` | `""` | `""` | `""` | `0,0` |

### What `r1` and `r2` differ by

The two documents are identical except for one figure:

```
r1: All amounts in this report are in thousands. Revenue for the quarter was 12,000.
    Costs for the quarter were 4,000.

r2: All amounts in this report are in thousands. Revenue for the quarter was 12,000.
    Costs for the quarter were 11,500.
```

Both figures in `r1` are multiples of the declared thousand, so the report is
`ON_PRECISION`. In `r2` the second figure is not, and the contract names the exact sentence
and the exact value:

```
verdict_of(r2)  -> OFF_PRECISION
off_of(r2)      -> s3:11500
counts_of(r2)   -> 2,1
unit_text(r2,3) -> costs for the quarter were 11,500
```

That sentence read back from the contract is the audit trail: a reader does not have to
trust the verdict, they can fetch the sentence the finding points at.

### Why `r3` is not certified

The third document reports two figures and never declares a precision:

```
r3: Revenue for the quarter was 11,500. Costs for the quarter were 9,300.
    The board reviewed the numbers in March.
```

```
verdict_of(r3)         -> NO_CONVENTION
convention_of(r3)      -> ""
unit_of(r3)            -> 0
is_on_precision(r3)    -> false
```

The figures are there and measurable, but there is nothing to hold them against, so the
contract refuses to certify rather than pick a unit of its own. This is the fail closed
behaviour a consumer relies on.

### Deployment state after the three checks

```
case_count() -> 3
config()     -> pack|3 cases
```

All three cases are stored separately: `is_on_precision` is true for `r1` and false for `r2`
and `r3`, the same view answering about three different documents from one deployment.

## How to reproduce

Reads, no transaction:

```
python scripts/read_state.py 0x7aBe1a16Ea96b4A97177A4BC658A1b2DE00F8ec2 verdict_of r2
python scripts/read_state.py 0x7aBe1a16Ea96b4A97177A4BC658A1b2DE00F8ec2 off_of r2
python scripts/read_state.py 0x7aBe1a16Ea96b4A97177A4BC658A1b2DE00F8ec2 counts_of r2
python scripts/read_state.py 0x7aBe1a16Ea96b4A97177A4BC658A1b2DE00F8ec2 unit_text r2 3
python scripts/read_state.py 0x7aBe1a16Ea96b4A97177A4BC658A1b2DE00F8ec2 config
```

The public read endpoints are also reachable without any script, at
`https://explorer-studio.genlayer.com/address/0x7aBe1a16Ea96b4A97177A4BC658A1b2DE00F8ec2`.

Any of the three transactions can be verified independently at
`https://explorer-studio.genlayer.com/tx/<hash>`.

## Deterministic boundary

The model reading is not the compared value. Both leader and validators run the same prompt,
each builds its own canonical signal from what it located, `OK:c=1|f=s2+s3`, and only that
string crosses the boundary. A validator that names a different convention sentence, a
different set of figure sentences, a sentence number that does not exist, or a reading that
should be `UNUSABLE` rejects. The arithmetic that produces `ON_PRECISION` and
`OFF_PRECISION` runs afterwards, in contract code, on the agreed sentence numbers, so two
validators with different wordings of the same finding still produce the same verdict.

## Local checks on the same files

```
37 passed in 0.71s            pytest tests/direct -q
Lint passed (3 checks)        genvm-lint check contracts/round_rule.py
No type errors found          genvm-lint typecheck contracts/round_rule.py
Methods: 15 (14 view, 1 write)
```

Repository files at the time of the run: `contracts/round_rule.py` 19350 bytes,
`tests/direct/test_round_rule.py` 13026 bytes, both ASCII only.
