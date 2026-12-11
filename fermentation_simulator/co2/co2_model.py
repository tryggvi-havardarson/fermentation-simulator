from fermentation_simulator import utils
from fermentation_simulator.batch import Batch
from fermentation_simulator.co2 import henrys_law
from fermentation_simulator.database.databases import chemicals
from fermentation_simulator.reactor import Reactor

GAS_CONSTANT_L_ATM_PER_MOL_K = 0.08206


class CarbonDioxideModel:
    """Track dissolved, headspace, and escaped CO₂ for one batch run."""

    def __init__(self, reactor: Reactor, batch: Batch) -> None:
        self._liquid_volume_l = batch.liquid_volume
        self._water_mass_g = batch.water_mass
        self._temperature_k = utils.celsius_to_kelvin(reactor.T_set)
        headspace_volume_l = reactor.volume - self._liquid_volume_l
        self._headspace_moles = (reactor.P_tot * headspace_volume_l) / (
            self._temperature_k * GAS_CONSTANT_L_ATM_PER_MOL_K
        )

        self._headspace_co2_mole_fraction = 0
        self._dissolved_co2_mol_per_l = 0
        self._cumulative_gas_escaped_g = 0
        self._cumulative_co2_escaped_g = 0
        self.dissolved_co2_history_mol_per_l: list[float] = []
        self.headspace_co2_mole_fraction_history: list[float] = []
        self.cumulative_gas_escaped_history_g: list[float] = []
        self.cumulative_co2_escaped_history_g: list[float] = []

    def _transfer_rate_mol_per_hour(
        self, sugar_g_per_l: float, ethanol_g_per_l: float, production_mol_per_hour: float
    ) -> float:
        ethanol_mass_g = utils.mass_concentration_to_mass(
            ethanol_g_per_l, self._liquid_volume_l
        )
        solvent_mass_g = self._water_mass_g + ethanol_mass_g
        water_mass_fraction = utils.mass_to_mass_fraction(
            self._water_mass_g, solvent_mass_g
        )
        ethanol_mass_fraction = utils.mass_to_mass_fraction(
            ethanol_mass_g, solvent_mass_g
        )
        glucose_mol_per_l = utils.mass_concentration_to_molarity(
            sugar_g_per_l, chemicals["glucose"]["molar_mass"]
        )
        henry_coefficient = henrys_law.calculate_kH_final(
            self._temperature_k,
            glucose_mol_per_l,
            water_mass_fraction,
            ethanol_mass_fraction,
        )
        kla_per_hour = (
            50
            * production_mol_per_hour**0.5
            * (1 + 1.8 * glucose_mol_per_l) ** -0.4
            * (1 + 2.5 * ethanol_mass_fraction) ** 0.3
        )
        return kla_per_hour * self._liquid_volume_l * (
            self._dissolved_co2_mol_per_l
            - (henry_coefficient * self._headspace_co2_mole_fraction)
        )

    def step(
        self,
        time_step_hours: float,
        *,
        sugar_g_per_l: float,
        ethanol_g_per_l: float,
        ethanol_increase_g_per_l: float,
    ) -> None:
        production_mol_per_hour = (
            ethanol_increase_g_per_l / time_step_hours
        ) * (self._liquid_volume_l / chemicals["ethanol"]["molar_mass"])
        transfer_mol_per_hour = self._transfer_rate_mol_per_hour(
            sugar_g_per_l, ethanol_g_per_l, production_mol_per_hour
        )

        gas_fraction_change_per_hour = (
            transfer_mol_per_hour * (1 - self._headspace_co2_mole_fraction)
        ) / self._headspace_moles
        dissolved_change_per_hour = (
            production_mol_per_hour - transfer_mol_per_hour
        ) / self._liquid_volume_l
        self._headspace_co2_mole_fraction += (
            gas_fraction_change_per_hour * time_step_hours
        )
        self._dissolved_co2_mol_per_l += dissolved_change_per_hour * time_step_hours

        # The vent calculation uses the updated headspace composition.
        air_molar_mass = (
            chemicals["oxygen"]["molar_mass"] * 0.21
            + chemicals["nitrogen"]["molar_mass"] * 0.79
        )
        co2_molar_mass = chemicals["carbon_dioxide"]["molar_mass"]
        headspace_molar_mass = (
            air_molar_mass * (1 - self._headspace_co2_mole_fraction)
            + co2_molar_mass * self._headspace_co2_mole_fraction
        )
        gas_escaped_g = transfer_mol_per_hour * headspace_molar_mass * time_step_hours
        co2_escaped_g = transfer_mol_per_hour * (
            co2_molar_mass * self._headspace_co2_mole_fraction
        ) * time_step_hours
        self._cumulative_gas_escaped_g = gas_escaped_g + self._cumulative_gas_escaped_g
        self._cumulative_co2_escaped_g = co2_escaped_g + self._cumulative_co2_escaped_g

        self.dissolved_co2_history_mol_per_l.append(self._dissolved_co2_mol_per_l)
        self.headspace_co2_mole_fraction_history.append(self._headspace_co2_mole_fraction)
        self.cumulative_gas_escaped_history_g.append(self._cumulative_gas_escaped_g)
        self.cumulative_co2_escaped_history_g.append(self._cumulative_co2_escaped_g)
