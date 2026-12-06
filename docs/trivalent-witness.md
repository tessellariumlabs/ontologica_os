# Finite trivalent witness

This small public reference proves an elementary finite probability result. All
inputs, examples, and receipts are synthetic, noncanonical, and candidate-only.
It makes no claim of equivalence to another implementation or of AI improvement.
The reference performs no stochastic walk, routing, scoring, model invocation,
provider access, hardware action, or runtime path access.

## Supplied topology and logical actions

`ontologica_os.trivalent` accepts an explicit dictionary with exactly `sites` and
`supports_reflection`. There are 1–16 named sites. Each site supplies exactly
`predecessor`, `hold`, and `successor` targets; every target must be a supplied
site, and `hold` must target its own site. Site names and door labels are distinct
nonempty UTF-8 encodable strings of at most 64 characters. The reflection flag
must be a Boolean.

These are three **logical actions** even when two or all three target the same
site. The trial concerns the three action indices, not distinct destination
sites. Predecessor/successor reciprocity, a metric, and physical geometry are
not assumed. A true reflection flag explicitly permits both local action
orders: predecessor/hold/successor and successor/hold/predecessor. It does not
assert a global geometric symmetry or introduce a physical movement.

Each orientation also receives all six permutations of three supplied labels.
Permutation entry `p[i]` selects the label of action index `i`. Cyclic rotations
are included. Reflections and label permutations remain separate enumeration
dimensions; equivalent-looking rows are never deduplicated.

## Elementary trial and exact measure

`elementary_trial(winner, initial, reveal)` requires integer indices 0, 1, or 2
(Booleans and floating-point indices are rejected). The host reveals a door
other than the initial choice and winner. The switch is the remaining door.
The terminal `open_all` audit lists each of the three indices exactly once and
identifies the winner. The audit grants no subsequent action.

If the initial choice is the winner, staying wins and switching loses. Otherwise
the host must reveal the only other loser, so switching wins and staying loses.
Thus `stay_win + switch_win == 1` for every legal elementary trial.

Winner and initial choice are independent and uniform, so each ordered pair
has probability 1/9. When initial equals winner, there are two legal host reveals,
each conditionally weighted 1/2. Otherwise there is one legal reveal, weighted 1.
For `N` sites and `C` supported chiralities (1 or 2), the weight of a row with
`k` legal host choices is exactly:

```text
1 / (N * 6 * C * 9 * k)
```

There are 12 legal rows per site/permutation/chirality, hence `72*N*C` rows in
total. Six of those twelve rows stay and six switch successfully. Treating rows
as equally probable therefore gives the **incorrect** 1/2–1/2 measure for this
experiment. Conditional host weighting gives total mass 1, stay probability
1/3, and switch probability 2/3. Computation uses `fractions.Fraction` throughout;
raw counts and raw row rates are reported separately from the weighted result.
An exact JSON fraction is a reduced `[numerator, denominator]` integer pair.

## API and receipt replay

```python
from ontologica_os.trivalent import elementary_trial, enumerate_witness, verify_receipt

trial = elementary_trial(0, 1, 2)
receipt = enumerate_witness(topology, labels=("A", "B", "C"))
summary = verify_receipt(receipt, expected_topology=topology,
                         expected_labels=("A", "B", "C"))
```

The receipt embeds the supplied topology, base labels, every elementary trial,
door/action/target mappings, exact row weights, and summary. Canonical row order
is sorted site name, chirality `1` then `-1` when supported, lexicographic label
permutation, winner, initial, then legal reveal. The digest uses the existing
`manifest.sha256_json` over the entire receipt except its `sha256` member.

The independent verifier derives every expected row from elementary rules
without calling the trial or witness producer. It rejects wrong host reveals,
switches, outcomes, labels, permutations, targets, weights, incomplete or extra
audit fields, missing/duplicate/reordered rows, incorrect metadata or summaries,
typed substitutions such as `False` for index `0`, and digest mismatches.
Optional externally supplied topology and label anchors also reject replacement
of the complete inputs. Without anchors, a consistent new input is a valid new
synthetic witness. A SHA identifies content; it does not authenticate inputs,
grant authority, or authorize promotion. This module-specific receipt format
does not extend the repository's existing generic receipt schema.

## Runnable synthetic fixtures

From the public checkout, using only Python's standard library:

```bash
PYTHONPATH=src python -B -m unittest discover -s tests
PYTHONPATH=src python -B examples/trivalent_witness.py
```

In PowerShell, set `$env:PYTHONPATH = 'src'` before the Python commands. The
example writes JSON to standard output; redirect it to a chosen location outside
the checkout to retain the receipts. It supplies an abstract four-site cycle
with reflection (576 rows), then a different three-site directed topology with
repeated destinations and no reflection (216 rows). Both use the unchanged
elementary kernel and independently replay to the same exact weighted theorem.
