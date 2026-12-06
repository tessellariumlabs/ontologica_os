"""Synthetic, candidate-only finite witnesses for the elementary Monty trial.

Action targets are supplied data, never instructions to move or act. This module
does no I/O and grants no authority. See docs/trivalent-witness.md.
"""

from fractions import Fraction
from itertools import permutations

from .manifest import sha256_json

ACTIONS = ("predecessor", "hold", "successor")
MAX_SITES = 16
_METADATA = {
    "schema_version": "ontologica.trivalent_witness.v1",
    "synthetic": True,
    "noncanonical": True,
    "authority_ceiling": "candidate_only",
}


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def _exact(actual, expected) -> bool:
    """JSON-shaped equality that also rejects bool/int and list/tuple aliases."""
    if type(actual) is not type(expected):
        return False
    if isinstance(expected, dict):
        return actual.keys() == expected.keys() and all(
            _exact(actual[key], value) for key, value in expected.items()
        )
    if isinstance(expected, list):
        return len(actual) == len(expected) and all(
            _exact(a, b) for a, b in zip(actual, expected)
        )
    return actual == expected


def _name(value) -> bool:
    if type(value) is not str or not 1 <= len(value) <= 64 or not value.strip():
        return False
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return True


def _topology(topology: dict) -> dict:
    _require(type(topology) is dict and set(topology) == {"sites", "supports_reflection"},
             "topology requires exactly sites and supports_reflection")
    sites = topology["sites"]
    _require(type(topology["supports_reflection"]) is bool, "reflection flag must be bool")
    _require(type(sites) is dict and 1 <= len(sites) <= MAX_SITES,
             f"topology must supply between 1 and {MAX_SITES} sites")
    _require(all(_name(site) for site in sites), "site identifiers must be bounded nonempty strings")
    for site, actions in sites.items():
        _require(type(actions) is dict and set(actions) == set(ACTIONS),
                 "each site must supply exactly predecessor, hold, successor")
        _require(all(type(target) is str and target in sites for target in actions.values()),
                 "all action targets must be supplied sites")
        _require(actions["hold"] == site, "hold must target its own site")
    return {
        "sites": {site: {action: sites[site][action] for action in ACTIONS} for site in sorted(sites)},
        "supports_reflection": topology["supports_reflection"],
    }


def _labels(labels) -> list[str]:
    _require(type(labels) in (list, tuple) and len(labels) == 3,
             "supply exactly three labels")
    _require(all(_name(label) for label in labels) and len(set(labels)) == 3,
             "labels must be distinct bounded nonempty strings")
    return list(labels)


def _ratio(value: Fraction) -> list[int]:
    return [value.numerator, value.denominator]


def elementary_trial(winner: int, initial: int, reveal: int) -> dict:
    """Return a pure trial and terminal open-all audit; indices are 0, 1, 2."""
    for value in (winner, initial, reveal):
        _require(type(value) is int and 0 <= value < 3, "indices must be integers 0, 1, 2")
    _require(reveal != winner and reveal != initial, "host must reveal an unchosen loser")
    switched = next(index for index in range(3) if index not in (initial, reveal))
    return {
        "winner": winner, "initial": initial, "reveal": reveal, "switch": switched,
        "stay_win": initial == winner, "switch_win": switched == winner,
        "open_all": [{"index": index, "winner": index == winner} for index in range(3)],
        "terminal": True,
    }


def _summary(site_count: int, chiralities: int, count: int, raw_stay: int,
             raw_switch: int, mass: Fraction, stay: Fraction, switch: Fraction) -> dict:
    return {
        "sites": site_count, "orientations_per_site": 6 * chiralities, "rows": count,
        "raw_counts": {"stay": raw_stay, "switch": raw_switch},
        "raw_rates": {"stay": _ratio(Fraction(raw_stay, count)),
                      "switch": _ratio(Fraction(raw_switch, count))},
        "weighted": {"mass": _ratio(mass), "stay": _ratio(stay), "switch": _ratio(switch)},
        "complement_holds": True,
    }


def enumerate_witness(topology: dict, labels=("A", "B", "C")) -> dict:
    """Enumerate every legal row, without symmetry deduplication, and hash it."""
    topology, labels = _topology(topology), _labels(labels)
    sites = topology["sites"]
    chiralities = (1, -1) if topology["supports_reflection"] else (1,)
    rows = []
    mass = stay = switch = Fraction(0)
    raw_stay = raw_switch = 0
    for site in sites:
        for chirality in chiralities:
            actions = ACTIONS if chirality == 1 else ACTIONS[::-1]
            for permutation in permutations(range(3)):
                doors = [{"label": labels[permutation[index]], "action": action,
                          "target": sites[site][action]} for index, action in enumerate(actions)]
                for winner in range(3):
                    for initial in range(3):
                        legal = [index for index in range(3) if index not in (winner, initial)]
                        weight = Fraction(1, len(sites) * len(chiralities) * 6 * 9 * len(legal))
                        for reveal in legal:
                            trial = elementary_trial(winner, initial, reveal)
                            rows.append({
                                "site": site, "chirality": chirality,
                                "permutation": list(permutation),
                                "doors": [dict(door) for door in doors],
                                "trial": trial, "weight": _ratio(weight),
                            })
                            mass += weight
                            stay += weight * trial["stay_win"]
                            switch += weight * trial["switch_win"]
                            raw_stay += trial["stay_win"]
                            raw_switch += trial["switch_win"]
    receipt = {
        **_METADATA, "topology": topology, "labels": labels, "rows": rows,
        "summary": _summary(len(sites), len(chiralities), len(rows), raw_stay, raw_switch,
                            mass, stay, switch),
    }
    receipt["sha256"] = sha256_json(receipt)
    return receipt


def verify_receipt(receipt: dict, *, expected_topology=None, expected_labels=None) -> dict:
    """Independently replay every row; raise ValueError on any discrepancy.

    Optional caller-supplied anchors reject substitution of the complete inputs.
    A digest establishes identity, not authenticity or promotion authority.
    """
    keys = set(_METADATA) | {"topology", "labels", "rows", "summary", "sha256"}
    _require(type(receipt) is dict and set(receipt) == keys, "unexpected receipt fields")
    for key, value in _METADATA.items():
        _require(_exact(receipt[key], value), f"invalid {key}")
    topology = _topology(receipt["topology"])
    labels = _labels(receipt["labels"])
    _require(_exact(receipt["topology"], topology) and _exact(receipt["labels"], labels),
             "inputs must use the public JSON representation")
    if expected_topology is not None:
        _require(_exact(topology, _topology(expected_topology)), "topology anchor mismatch")
    if expected_labels is not None:
        _require(_exact(labels, _labels(expected_labels)), "label anchor mismatch")
    sites = topology["sites"]
    chirality_count = 2 if topology["supports_reflection"] else 1
    rows = receipt["rows"]
    _require(type(rows) is list and len(rows) == 72 * len(sites) * chirality_count,
             "incomplete or excess row coverage")
    cursor = raw_stay = raw_switch = 0
    mass = stay = switch = Fraction(0)
    # This replay does not call elementary_trial or enumerate_witness. Derive
    # legal host choices, the remaining index, and every audit field separately.
    for site in sorted(sites):
        for chirality in ((1, -1) if chirality_count == 2 else (1,)):
            actions = ("predecessor", "hold", "successor") if chirality == 1 else (
                "successor", "hold", "predecessor")
            for permutation in permutations((0, 1, 2)):
                for winner in range(3):
                    for initial in range(3):
                        for reveal in range(3):
                            if reveal == winner or reveal == initial:
                                continue
                            switched = 3 - initial - reveal
                            stay_wins = initial == winner
                            switch_wins = switched == winner
                            _require(int(stay_wins) + int(switch_wins) == 1,
                                     "elementary complement failed")
                            host_choices = 2 if winner == initial else 1
                            weight = Fraction(1, 54 * len(sites) * chirality_count * host_choices)
                            expected = {
                                "site": site, "chirality": chirality,
                                "permutation": list(permutation),
                                "doors": [{"label": labels[permutation[i]], "action": actions[i],
                                           "target": sites[site][actions[i]]} for i in range(3)],
                                "trial": {
                                    "winner": winner, "initial": initial, "reveal": reveal,
                                    "switch": switched, "stay_win": stay_wins,
                                    "switch_win": switch_wins,
                                    "open_all": [{"index": i, "winner": i == winner} for i in range(3)],
                                    "terminal": True,
                                },
                                "weight": [weight.numerator, weight.denominator],
                            }
                            _require(_exact(rows[cursor], expected), f"row {cursor} does not replay")
                            cursor += 1
                            raw_stay += stay_wins
                            raw_switch += switch_wins
                            mass += weight
                            stay += weight * stay_wins
                            switch += weight * switch_wins
    _require((mass, stay, switch) == (Fraction(1), Fraction(1, 3), Fraction(2, 3)),
             "weighted theorem failed")
    summary = _summary(len(sites), chirality_count, cursor, raw_stay, raw_switch, mass, stay, switch)
    _require(_exact(receipt["summary"], summary), "summary does not replay")
    payload = {key: value for key, value in receipt.items() if key != "sha256"}
    _require(type(receipt["sha256"]) is str and receipt["sha256"] == sha256_json(payload),
             "digest mismatch")
    return summary
