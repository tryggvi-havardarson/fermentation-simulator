import unittest
from unittest.mock import patch

from fermentation_simulator.gui import _recipe_response


class InterfaceTests(unittest.TestCase):
    def test_calculate_returns_only_recipe(self) -> None:
        with patch(
            "fermentation_simulator.process.workflow.run_recipe",
            side_effect=AssertionError("Calculator should not run fermentation"),
        ):
            result = _recipe_response(
                {"recipe": {"volume_l": 5, "target_abv_percent": 10}}, simulate=False
            )

        self.assertEqual(set(result), {"recipe"})
        self.assertEqual(result["recipe"]["estimated_abv_percent"], 10)

    def test_simulate_returns_same_recipe_and_results(self) -> None:
        inputs = {
            "recipe": {"volume_l": 5, "target_og": 1.08, "honey_mass_g": 0},
            "simulation": {"duration_hours": 1},
        }
        recipe = _recipe_response(inputs, simulate=False)
        with patch("fermentation_simulator.gui._charts", return_value=["profile", "gas"]):
            result = _recipe_response(inputs, simulate=True)

        self.assertEqual(result["recipe"], recipe["recipe"])
        self.assertEqual(result["simulation"]["duration_hours"], 1)
        self.assertGreater(result["simulation"]["ethanol_g_per_l"], 0)
        self.assertEqual(result["simulation"]["charts"], ["profile", "gas"])
