import unittest

from fermentation_simulator.chemistry.brix import gravity_brix
from fermentation_simulator.process.target import calculate_recipe
from fermentation_simulator.process.workflow import run_recipe


class RecipeTests(unittest.TestCase):
    def test_corrected_gravity_table_and_bounds(self) -> None:
        self.assertEqual(gravity_brix(25.2, "gravity"), 1.10656)
        self.assertEqual(gravity_brix(1.10656, "brix"), 25.2)
        with self.assertRaisesRegex(ValueError, "Original gravity must be between"):
            gravity_brix(1.5, "brix")

    def test_ingredients_set_sugar_for_the_simulator(self) -> None:
        recipe = calculate_recipe(
            5, honey_mass_g=1300, added_sugar_g=100, honey_sugar_percent=81
        )
        self.assertEqual(recipe.sugar_mass_g, 1153)
        self.assertAlmostEqual(recipe.original_gravity, 1.08845, places=5)
        self.assertGreater(recipe.water_mass_g, 0)
        result = run_recipe(recipe, duration_hours=1)
        self.assertAlmostEqual(result.sugar_g_per_l[0], recipe.sugar_mass_g / 5)
        self.assertLess(result.sugar_g_per_l[-1], result.sugar_g_per_l[0])

    def test_target_gravity_can_use_sugar_alone(self) -> None:
        recipe = calculate_recipe(5, target_og=1.08, honey_mass_g=0)
        self.assertEqual(recipe.honey_mass_g, 0)
        self.assertAlmostEqual(recipe.added_sugar_g, 1042.046, places=2)
        from_ingredients = calculate_recipe(5, added_sugar_g=recipe.added_sugar_g)
        self.assertAlmostEqual(from_ingredients.original_gravity, 1.08, places=6)

    def test_target_abv_uses_requested_fg_and_fills_in_honey(self) -> None:
        recipe = calculate_recipe(
            5, target_abv_percent=10, assumed_final_gravity=1.01, added_sugar_g=100
        )
        default_fg_recipe = calculate_recipe(5, target_abv_percent=10)
        self.assertEqual(recipe.assumed_final_gravity, 1.01)
        self.assertAlmostEqual(recipe.estimated_abv_percent, 10)
        self.assertEqual(recipe.added_sugar_g, 100)
        self.assertGreater(recipe.honey_mass_g, 0)
        self.assertGreater(recipe.original_gravity, default_fg_recipe.original_gravity)

    def test_impossible_recipes_have_actionable_errors(self) -> None:
        for inputs, message in (
            ({"target_og": 1.08, "target_abv_percent": 10}, "Choose either"),
            ({"target_og": 1.08, "added_sugar_g": 2000}, "sugar alone exceeds"),
            ({"target_og": 1.08, "honey_sugar_percent": 10}, "cannot fit"),
            ({"honey_mass_g": -1}, "nonnegative amount"),
            ({"target_abv_percent": float("nan")}, "finite"),
        ):
            with self.subTest(inputs=inputs):
                with self.assertRaisesRegex(ValueError, message):
                    calculate_recipe(5, **inputs)

    def test_simulation_requires_headspace(self) -> None:
        recipe = calculate_recipe(5, target_abv_percent=10)
        with self.assertRaisesRegex(ValueError, "leave headspace"):
            run_recipe(recipe, reactor_volume_l=5)
