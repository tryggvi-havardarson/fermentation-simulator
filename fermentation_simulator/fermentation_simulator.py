from dataclasses import dataclass

import numpy as np

from fermentation_simulator import kinetics, utils
from fermentation_simulator.batch import Batch
from fermentation_simulator.co2.co2_model import CarbonDioxideModel
from fermentation_simulator.database.databases import chemicals
from fermentation_simulator.reactor import Reactor

TIME_STEP_HOURS = 1 / 3.6e2
SUGAR_DEPLETION_G_PER_L = 1e-6


@dataclass(frozen=True)
class SimulationResult:
    """Fermentation and gas histories sampled on the same time grid."""

    time_hours: np.ndarray
    biomass_g_per_l: np.ndarray
    sugar_g_per_l: np.ndarray
    ethanol_g_per_l: np.ndarray
    dissolved_co2_mol_per_l: np.ndarray
    headspace_co2_mole_fraction: np.ndarray
    cumulative_gas_escaped_g: np.ndarray
    cumulative_co2_escaped_g: np.ndarray
    max_growth_rate_per_hour: float

    @property
    def duration_hours(self) -> float:
        return float(self.time_hours[-1])


class FermentationSimulator:
    """Run a batch fermentation for a requested duration in hours."""

    def __init__(
        self, reactor: Reactor, batch: Batch, simulation_time: float
    ) -> None:
        self.reactor = reactor
        self.batch = batch
        self.simulation_time = simulation_time
        self._validate_inputs()

    def _validate_inputs(self) -> None:
        if self.batch.sugar_mass < 0:
            raise ValueError("Sugar mass cannot be negative.")

        if self.batch.biomass_mass < 0:
            raise ValueError("Biomass cannot be negative.")

        if self.simulation_time <= 0:
            raise ValueError("Simulation time must be greater than zero.")

    def run(self) -> SimulationResult:
        """Integrate fermentation and CO₂ together from the current batch inputs."""
        self._validate_inputs()
        reactor = self.reactor
        batch = self.batch
        yeast = batch.yeast
        time_step_hours = TIME_STEP_HOURS
        step_limit = self.simulation_time / time_step_hours
        co2 = CarbonDioxideModel(reactor, batch)

        mu_max = kinetics.rosso_cardinal(
            reactor.T_set,
            yeast.T_min,
            yeast.T_max,
            yeast.T_opt,
            yeast.mu_opt,
        )
        biomass_g_per_l = utils.mass_to_concentration(
            batch.biomass_mass, batch.liquid_volume
        )
        initial_sugar_g_per_l = utils.mass_to_concentration(
            batch.sugar_mass, batch.liquid_volume
        )
        sugar_g_per_l = initial_sugar_g_per_l
        ethanol_g_per_l = 0
        ethanol_glucose_molar_mass_ratio = (
            chemicals["ethanol"]["molar_mass"] / chemicals["glucose"]["molar_mass"]
        )

        biomass_history = [biomass_g_per_l]
        sugar_history = [sugar_g_per_l]
        ethanol_history = [ethanol_g_per_l]
        co2.step(
            time_step_hours,
            sugar_g_per_l=sugar_g_per_l,
            ethanol_g_per_l=ethanol_g_per_l,
            ethanol_increase_g_per_l=0,
        )

        steps = 0
        while steps < step_limit and sugar_g_per_l > SUGAR_DEPLETION_G_PER_L:
            monod_denominator = yeast.Ks + sugar_g_per_l
            next_biomass_g_per_l = biomass_g_per_l + (
                time_step_hours * (biomass_g_per_l * mu_max * sugar_g_per_l)
            ) / monod_denominator
            next_sugar_g_per_l = sugar_g_per_l - (
                time_step_hours * (mu_max * biomass_g_per_l * sugar_g_per_l)
            ) / (yeast.Y_xs * monod_denominator)

            biomass_g_per_l = next_biomass_g_per_l
            sugar_g_per_l = max(next_sugar_g_per_l, 0)
            sugar_for_ethanol_g_per_l = (initial_sugar_g_per_l - sugar_g_per_l) * (
                1 - yeast.Y_xs
            )
            next_ethanol_g_per_l = (
                2 * sugar_for_ethanol_g_per_l * ethanol_glucose_molar_mass_ratio
            )
            co2.step(
                time_step_hours,
                sugar_g_per_l=sugar_g_per_l,
                ethanol_g_per_l=next_ethanol_g_per_l,
                ethanol_increase_g_per_l=next_ethanol_g_per_l - ethanol_g_per_l,
            )
            ethanol_g_per_l = next_ethanol_g_per_l

            biomass_history.append(biomass_g_per_l)
            sugar_history.append(sugar_g_per_l)
            ethanol_history.append(ethanol_g_per_l)
            steps += 1

        return SimulationResult(
            time_hours=np.arange(steps + 1) * time_step_hours,
            biomass_g_per_l=np.array(biomass_history),
            sugar_g_per_l=np.array(sugar_history),
            ethanol_g_per_l=np.array(ethanol_history),
            dissolved_co2_mol_per_l=np.array(co2.dissolved_co2_history_mol_per_l),
            headspace_co2_mole_fraction=np.array(co2.headspace_co2_mole_fraction_history),
            cumulative_gas_escaped_g=np.array(co2.cumulative_gas_escaped_history_g),
            cumulative_co2_escaped_g=np.array(co2.cumulative_co2_escaped_history_g),
            max_growth_rate_per_hour=mu_max,
        )
