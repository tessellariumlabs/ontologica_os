"""Write two fully synthetic, replay-checked witness receipts to standard output."""

import json

from ontologica_os.trivalent import enumerate_witness, verify_receipt


def main() -> None:
    # An abstract four-site cycle. Names convey no physical geometry.
    cycle = {
        "supports_reflection": True,
        "sites": {
            "a": {"predecessor": "d", "hold": "a", "successor": "b"},
            "b": {"predecessor": "a", "hold": "b", "successor": "c"},
            "c": {"predecessor": "b", "hold": "c", "successor": "d"},
            "d": {"predecessor": "c", "hold": "d", "successor": "a"},
        },
    }
    # A different directed topology, including repeated action targets.
    supplied = {
        "supports_reflection": False,
        "sites": {
            "hub": {"predecessor": "leaf", "hold": "hub", "successor": "hub"},
            "leaf": {"predecessor": "leaf", "hold": "leaf", "successor": "rim"},
            "rim": {"predecessor": "hub", "hold": "rim", "successor": "leaf"},
        },
    }
    receipts = {}
    for name, topology in (("four_site_cycle", cycle), ("supplied_directed", supplied)):
        receipt = enumerate_witness(topology)
        verify_receipt(receipt, expected_topology=topology, expected_labels=("A", "B", "C"))
        receipts[name] = receipt
    print(json.dumps(receipts, sort_keys=True, separators=(",", ":")))


if __name__ == "__main__":
    main()
