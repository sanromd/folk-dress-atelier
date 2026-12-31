"""Assembly steps (atelier-studio plan, section 6): the wording of the D1 to D4 steps is the approved reference
(tests/golden/steps.json, written by tools/freeze_golden.py --steps after the owner approves a change)."""
import json
import os

from tools.freeze_golden import steps_snapshot

GOLDEN = os.path.join(os.path.dirname(__file__), "golden", "steps.json")


def test_step_wording_matches_golden():
    assert steps_snapshot() == json.load(open(GOLDEN, encoding="utf-8"))


def test_no_design_prefix_in_component_steps():
    from dressgen.steps import STEPS
    for k, v in STEPS.items():
        assert not v.startswith(("D1", "D2", "D3", "D4")) and "Kraków version" not in v, k
