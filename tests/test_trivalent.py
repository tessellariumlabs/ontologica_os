import copy
from collections import defaultdict
from fractions import Fraction
from itertools import permutations
import json
import unittest
from unittest.mock import patch

from ontologica_os.manifest import sha256_json
from ontologica_os.trivalent import MAX_SITES, elementary_trial, enumerate_witness, verify_receipt


def cycle(reflection=True):
    names = ("a", "b", "c", "d")
    return {
        "supports_reflection": reflection,
        "sites": {
            name: {"predecessor": names[(i - 1) % 4], "hold": name,
                   "successor": names[(i + 1) % 4]} for i, name in enumerate(names)
        },
    }


def rehash(receipt):
    receipt["sha256"] = sha256_json({key: value for key, value in receipt.items() if key != "sha256"})


class ElementaryTrialTests(unittest.TestCase):
    def test_all_legal_trials_and_complement(self):
        weighted_stay = weighted_switch = Fraction(0)
        raw_stay = raw_switch = 0
        for winner in range(3):
            for initial in range(3):
                legal = [r for r in range(3) if r != winner and r != initial]
                self.assertEqual(len(legal), 2 if winner == initial else 1)
                for reveal in legal:
                    trial = elementary_trial(winner, initial, reveal)
                    self.assertEqual({initial, reveal, trial["switch"]}, {0, 1, 2})
                    self.assertEqual(trial["stay_win"] + trial["switch_win"], 1)
                    self.assertEqual(trial["open_all"], [
                        {"index": i, "winner": i == winner} for i in range(3)])
                    self.assertIs(trial["terminal"], True)
                    weight = Fraction(1, 9 * len(legal))
                    weighted_stay += weight * trial["stay_win"]
                    weighted_switch += weight * trial["switch_win"]
                    raw_stay += trial["stay_win"]
                    raw_switch += trial["switch_win"]
        self.assertEqual((raw_stay, raw_switch), (6, 6))
        self.assertEqual((weighted_stay, weighted_switch), (Fraction(1, 3), Fraction(2, 3)))

    def test_strict_indices_and_illegal_reveals(self):
        for index in (True, False, -1, 3, 1.0, "1", None):
            for position in range(3):
                values = [0, 0, 1]
                values[position] = index
                with self.subTest(index=index, position=position), self.assertRaises(ValueError):
                    elementary_trial(*values)
        for winner in range(3):
            for initial in range(3):
                for reveal in {winner, initial}:
                    with self.assertRaises(ValueError):
                        elementary_trial(winner, initial, reveal)


class FiniteWitnessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.receipt = enumerate_witness(cycle())

    def test_exact_weighted_theorem_in_every_orientation(self):
        groups = defaultdict(lambda: [Fraction(0), Fraction(0), Fraction(0), 0])
        pairs = defaultdict(Fraction)
        keys = set()
        for row in self.receipt["rows"]:
            trial = row["trial"]
            orientation = (row["site"], row["chirality"], tuple(row["permutation"]))
            key = orientation + (trial["winner"], trial["initial"], trial["reveal"])
            self.assertNotIn(key, keys)
            keys.add(key)
            weight = Fraction(*row["weight"])
            groups[orientation][0] += weight
            groups[orientation][1] += weight * trial["stay_win"]
            groups[orientation][2] += weight * trial["switch_win"]
            groups[orientation][3] += 1
            pairs[orientation + (trial["winner"], trial["initial"])] += weight
            self.assertEqual(trial["stay_win"] + trial["switch_win"], 1)
        self.assertEqual(len(groups), 4 * 6 * 2)
        for mass, stay, switch, count in groups.values():
            self.assertEqual((mass, stay / mass, switch / mass, count),
                             (Fraction(1, 48), Fraction(1, 3), Fraction(2, 3), 12))
        self.assertEqual(set(pairs.values()), {Fraction(1, 48 * 9)})
        summary = verify_receipt(self.receipt)
        self.assertEqual(summary["rows"], 576)
        self.assertEqual(summary["raw_counts"], {"stay": 288, "switch": 288})
        self.assertEqual(summary["raw_rates"], {"stay": [1, 2], "switch": [1, 2]})
        self.assertEqual(summary["weighted"], {"mass": [1, 1], "stay": [1, 3], "switch": [2, 3]})

    def test_all_permutations_rotations_and_reflections(self):
        first_trials = [row for row in self.receipt["rows"]
                        if row["site"] == "a" and row["trial"] == elementary_trial(0, 0, 1)]
        self.assertEqual(len(first_trials), 12)
        for chirality in (1, -1):
            oriented = [row for row in first_trials if row["chirality"] == chirality]
            self.assertEqual({tuple(row["permutation"]) for row in oriented},
                             set(permutations(range(3))))
            for row in oriented:
                expected_actions = ["predecessor", "hold", "successor"]
                expected_targets = ["d", "a", "b"]
                if chirality == -1:
                    expected_actions.reverse()
                    expected_targets.reverse()
                self.assertEqual([door["action"] for door in row["doors"]], expected_actions)
                self.assertEqual([door["target"] for door in row["doors"]], expected_targets)
                self.assertEqual([door["label"] for door in row["doors"]],
                                 [self.receipt["labels"][i] for i in row["permutation"]])

    def test_reflection_only_when_explicitly_supported(self):
        receipt = enumerate_witness(cycle(False))
        self.assertEqual(len(receipt["rows"]), 288)
        self.assertEqual({row["chirality"] for row in receipt["rows"]}, {1})
        self.assertEqual(verify_receipt(receipt)["weighted"], self.receipt["summary"]["weighted"])

    def test_replaceable_topology_and_aliased_action_targets(self):
        topology = {"supports_reflection": False, "sites": {
            "x": {"predecessor": "x", "hold": "x", "successor": "y"},
            "y": {"predecessor": "z", "hold": "y", "successor": "y"},
            "z": {"predecessor": "x", "hold": "z", "successor": "x"},
        }}
        receipt = enumerate_witness(topology, ("left", "rest", "right"))
        self.assertEqual(len(receipt["rows"]), 216)
        self.assertEqual(verify_receipt(receipt, expected_topology=topology)["weighted"],
                         self.receipt["summary"]["weighted"])
        for row in receipt["rows"]:
            trial = row["trial"]
            self.assertEqual(trial, elementary_trial(trial["winner"], trial["initial"], trial["reveal"]))
        singleton = {"supports_reflection": True, "sites": {
            "only": {"predecessor": "only", "hold": "only", "successor": "only"}}}
        self.assertEqual(verify_receipt(enumerate_witness(singleton))["rows"], 144)

    def test_deterministic_json_roundtrip_and_input_independence(self):
        topology = cycle()
        receipt = enumerate_witness(topology)
        self.assertEqual(receipt, self.receipt)
        self.assertEqual(verify_receipt(json.loads(json.dumps(receipt))), receipt["summary"])
        topology["sites"]["a"]["successor"] = "d"
        self.assertEqual(receipt, self.receipt)
        receipt["rows"][0]["doors"][0]["label"] = "changed"
        self.assertEqual(receipt["rows"][1]["doors"][0]["label"], "A")

    def test_verifier_does_not_call_producer_or_trial(self):
        with patch("ontologica_os.trivalent.elementary_trial", side_effect=AssertionError), \
                patch("ontologica_os.trivalent.enumerate_witness", side_effect=AssertionError):
            self.assertEqual(verify_receipt(self.receipt), self.receipt["summary"])

    def test_rehashed_semantic_and_typed_row_tamper(self):
        mutations = [
            lambda row: row["trial"].update(reveal=0),
            lambda row: row["trial"].update(switch=1),
            lambda row: row["trial"].update(stay_win=False),
            lambda row: row["trial"].update(switch_win=True),
            lambda row: row["trial"].update(winner=False),
            lambda row: row["trial"].update(initial=0.0),
            lambda row: row["trial"].update(stay_win=1),
            lambda row: row["trial"].update(terminal=False),
            lambda row: row["trial"].update(open_all=[]),
            lambda row: row["trial"]["open_all"].append({"index": 3, "winner": False}),
            lambda row: row["trial"]["open_all"][0].update(winner=False),
            lambda row: row["trial"].update(extra_claim=True),
            lambda row: row["doors"][0].update(label="wrong"),
            lambda row: row["doors"][0].update(action="successor"),
            lambda row: row["doors"][0].update(target="b"),
            lambda row: row.update(permutation=[1, 0, 2]),
            lambda row: row.update(permutation=[0, 0, 2]),
            lambda row: row.update(permutation=[False, 1, 2]),
            lambda row: row.update(chirality=True),
            lambda row: row.update(chirality=-1),
            lambda row: row.update(site="b"),
            lambda row: row.update(weight=[1, 576]),
            lambda row: row.update(weight=[2, 1728]),
        ]
        for i, mutation in enumerate(mutations):
            with self.subTest(mutation=i):
                receipt = copy.deepcopy(self.receipt)
                mutation(receipt["rows"][0])
                rehash(receipt)
                with self.assertRaises(ValueError):
                    verify_receipt(receipt)

    def test_missing_duplicate_reordered_rows(self):
        for operation in ("missing", "extra", "replacement", "reorder"):
            with self.subTest(operation=operation):
                receipt = copy.deepcopy(self.receipt)
                rows = receipt["rows"]
                if operation == "missing":
                    rows.pop()
                elif operation == "extra":
                    rows.append(copy.deepcopy(rows[0]))
                elif operation == "replacement":
                    rows[1] = copy.deepcopy(rows[0])
                else:
                    rows[0], rows[1] = rows[1], rows[0]
                rehash(receipt)
                with self.assertRaises(ValueError):
                    verify_receipt(receipt)

    def test_summary_metadata_and_digest_tamper(self):
        mutations = [
            lambda r: r["summary"]["weighted"].update(stay=[1, 2]),
            lambda r: r["summary"].update(complement_holds=1),
            lambda r: r.update(noncanonical=1),
            lambda r: r.update(synthetic=False),
            lambda r: r.update(authority_ceiling="promote"),
            lambda r: r.update(extra_claim=True),
        ]
        for i, mutation in enumerate(mutations):
            with self.subTest(mutation=i):
                receipt = copy.deepcopy(self.receipt)
                mutation(receipt)
                rehash(receipt)
                with self.assertRaises(ValueError):
                    verify_receipt(receipt)
        receipt = copy.deepcopy(self.receipt)
        receipt["sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "digest"):
            verify_receipt(receipt)

    def test_external_anchors_reject_complete_input_substitution(self):
        topology = cycle()
        topology["sites"]["a"]["successor"] = "d"
        replacement = enumerate_witness(topology, ("X", "Y", "Z"))
        verify_receipt(replacement)
        with self.assertRaisesRegex(ValueError, "topology anchor"):
            verify_receipt(replacement, expected_topology=cycle())
        with self.assertRaisesRegex(ValueError, "label anchor"):
            verify_receipt(replacement, expected_labels=("A", "B", "C"))

    def test_malformed_topologies(self):
        bad = [None, {}, {"sites": {}, "supports_reflection": True}]
        for mutation in (
            lambda t: t.update(supports_reflection=1),
            lambda t: t.update(extra=True),
            lambda t: t["sites"]["a"].pop("hold"),
            lambda t: t["sites"]["a"].update(extra="a"),
            lambda t: t["sites"]["a"].update(hold="b"),
            lambda t: t["sites"]["a"].update(successor="missing"),
            lambda t: t["sites"]["a"].update(successor=True),
            lambda t: t["sites"].update({"": {"predecessor": "a", "hold": "", "successor": "b"}}),
        ):
            topology = cycle()
            mutation(topology)
            bad.append(topology)
        bad.append({"supports_reflection": False, "sites": {
            str(i): {"predecessor": str(i), "hold": str(i), "successor": str(i)}
            for i in range(MAX_SITES + 1)}})
        for i, topology in enumerate(bad):
            with self.subTest(topology=i), self.assertRaises(ValueError):
                enumerate_witness(topology)

    def test_malformed_labels_and_receipt_types(self):
        for labels in (None, "ABC", ["A", "B"], ["A", "A", "C"], [1, "B", "C"],
                       ["", "B", "C"], ["A" * 65, "B", "C"], ["\ud800", "B", "C"]):
            with self.subTest(labels=labels), self.assertRaises(ValueError):
                enumerate_witness(cycle(), labels)
        for receipt in (None, [], {}):
            with self.assertRaises(ValueError):
                verify_receipt(receipt)
        receipt = copy.deepcopy(self.receipt)
        receipt["rows"][0]["permutation"] = (0, 1, 2)
        rehash(receipt)
        with self.assertRaises(ValueError):
            verify_receipt(receipt)


if __name__ == "__main__":
    unittest.main()
