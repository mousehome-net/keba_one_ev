"""Tests for the charger-variant check that gates ena / setenergy.

Loaded by file path so this has no dependency on homeassistant.
"""
import importlib.util
import unittest
from pathlib import Path
from unittest.mock import MagicMock

MODULE_PATH = (
    Path(__file__).resolve().parents[1]
    / "custom_components"
    / "keba_one_ev"
    / "variant.py"
)


def load_variant_module():
    spec = importlib.util.spec_from_file_location("keba_variant", MODULE_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TestHasP30Controls(unittest.TestCase):
    def setUp(self):
        self.variant = load_variant_module()

    def test_kc_p30_units_from_the_issues(self):
        # #5 (Kap3) and #12 (nfaa183) both report this product code
        self.assertTrue(self.variant.has_p30_controls("KC-P30-EC2404B2-E00-SL"))

    def test_one_ev_has_no_controls(self):
        # the maintainer's unit, #10 and #15
        self.assertFalse(self.variant.has_p30_controls("ONE_EV"))

    def test_unknown_product(self):
        self.assertFalse(self.variant.has_p30_controls(""))
        self.assertFalse(self.variant.has_p30_controls(None))


class TestAddP30Entities(unittest.TestCase):
    def setUp(self):
        self.variant = load_variant_module()

    def _coordinator(self, product):
        coordinator = MagicMock()
        coordinator.data = None if product is None else {"product": product}
        return coordinator

    def test_added_at_once_for_a_known_p30(self):
        coordinator, entry, add = self._coordinator("KC-P30-EC2404B2-E00-SL"), MagicMock(), MagicMock()
        self.variant.add_p30_entities(coordinator, entry, add, lambda: ["e"])
        add.assert_called_once_with(["e"])
        coordinator.async_add_listener.assert_not_called()

    def test_never_added_for_one_ev(self):
        coordinator, entry, add = self._coordinator("ONE_EV"), MagicMock(), MagicMock()
        self.variant.add_p30_entities(coordinator, entry, add, lambda: ["e"])
        add.assert_not_called()
        coordinator.async_add_listener.assert_not_called()

    def test_waits_while_report_1_is_missing(self):
        # report 1 is best-effort; a missed one at startup must not hide the
        # controls on a P30 for the whole HA run.
        coordinator, entry, add = self._coordinator(""), MagicMock(), MagicMock()
        unsub = MagicMock()
        coordinator.async_add_listener.return_value = unsub
        self.variant.add_p30_entities(coordinator, entry, add, lambda: ["e"])
        add.assert_not_called()
        listener = coordinator.async_add_listener.call_args[0][0]

        listener()  # still unknown
        add.assert_not_called()
        unsub.assert_not_called()

        coordinator.data = {"product": "KC-P30-EC2404B2-E00-SL"}
        listener()
        add.assert_called_once_with(["e"])
        unsub.assert_called_once()

        listener()  # no second set of entities
        add.assert_called_once()

    def test_listener_is_removed_on_unload(self):
        coordinator, entry, add = self._coordinator(""), MagicMock(), MagicMock()
        unsub = MagicMock()
        coordinator.async_add_listener.return_value = unsub
        self.variant.add_p30_entities(coordinator, entry, add, lambda: ["e"])
        on_unload = entry.async_on_unload.call_args[0][0]
        on_unload()
        unsub.assert_called_once()


class TestEnergyTarget(unittest.TestCase):
    def setUp(self):
        self.variant = load_variant_module()

    def test_kwh_to_protocol_units(self):
        # KEBA guide 4.2.7: setenergy 100000 = 10 kWh (0.1 Wh units)
        self.assertEqual(self.variant.energy_target_01wh(10), 100000)
        self.assertEqual(self.variant.energy_target_01wh(0), 0)
        self.assertEqual(self.variant.energy_target_01wh(7.3), 73000)

    def test_protocol_units_to_kwh(self):
        self.assertEqual(self.variant.energy_target_kwh(100000), 10.0)
        self.assertEqual(self.variant.energy_target_kwh(0), 0.0)
        self.assertIsNone(self.variant.energy_target_kwh(None))


if __name__ == "__main__":
    unittest.main()
