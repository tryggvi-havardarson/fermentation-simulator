import unittest

import numpy as np

from fermentation_simulator.batch import Batch
from fermentation_simulator.fermentation_simulator import FermentationSimulator
from fermentation_simulator.reactor import Reactor


class FermentationSimulatorTests(unittest.TestCase):
    def setUp(self) -> None:
        self.reactor = Reactor(5, 8, 15, 1)
        self.batch = Batch("yeast_proxy", "rowse_squeezy_honey", 4.8, 3200, 1388, 5)

    def test_default_run_preserves_baseline_on_one_time_grid(self) -> None:
        result = FermentationSimulator(self.reactor, self.batch, 144).run()

        self.assertEqual(len(result.time_hours), 30816)
        self.assertAlmostEqual(result.duration_hours, 85.59722222222223)
        self.assertEqual(result.time_hours[0], 0)
        for series in (
            result.biomass_g_per_l,
            result.sugar_g_per_l,
            result.ethanol_g_per_l,
            result.dissolved_co2_mol_per_l,
            result.headspace_co2_mole_fraction,
            result.cumulative_gas_escaped_g,
            result.cumulative_co2_escaped_g,
        ):
            self.assertEqual(series.shape, result.time_hours.shape)
            self.assertTrue(np.isfinite(series).all())

        self.assertAlmostEqual(result.ethanol_g_per_l[-1], 101.57067722255535)
        self.assertAlmostEqual(result.cumulative_co2_escaped_g[-1], 454.46434307230146)

    def test_repeated_runs_start_with_fresh_gas_state(self) -> None:
        simulator = FermentationSimulator(self.reactor, self.batch, 2)

        first = simulator.run()
        second = simulator.run()

        self.assertGreater(first.cumulative_co2_escaped_g[-1], 0)
        np.testing.assert_array_equal(first.time_hours, second.time_hours)
        np.testing.assert_array_equal(first.ethanol_g_per_l, second.ethanol_g_per_l)
        np.testing.assert_array_equal(
            first.headspace_co2_mole_fraction, second.headspace_co2_mole_fraction
        )
        np.testing.assert_array_equal(
            first.cumulative_co2_escaped_g, second.cumulative_co2_escaped_g
        )

    def test_run_reads_current_batch_sugar(self) -> None:
        simulator = FermentationSimulator(self.reactor, self.batch, 1)
        self.batch.sugar_mass = 0

        result = simulator.run()

        np.testing.assert_array_equal(result.time_hours, [0])
        np.testing.assert_array_equal(result.sugar_g_per_l, [0])
        np.testing.assert_array_equal(result.cumulative_co2_escaped_g, [0])
