from __future__ import annotations

from math import isfinite
from typing import TYPE_CHECKING

from fermentation_simulator.process.target import Recipe

if TYPE_CHECKING:
    from fermentation_simulator.fermentation_simulator import SimulationResult

DEFAULT_TEMPERATURE_C = 15
DEFAULT_BIOMASS_G = 5
DEFAULT_DURATION_HOURS = 144


def run_recipe(
    recipe: Recipe,
    *,
    reactor_volume_l: float | None = None,
    temperature_c: float = DEFAULT_TEMPERATURE_C,
    biomass_g: float = DEFAULT_BIOMASS_G,
    duration_hours: float = DEFAULT_DURATION_HOURS,
) -> SimulationResult:
    """Run a calculated recipe with a fixed temperature and a vented headspace."""
    if reactor_volume_l is None:
        reactor_volume_l = recipe.volume_l * 1.25
    if not isfinite(reactor_volume_l) or reactor_volume_l <= recipe.volume_l:
        raise ValueError("Fermenter capacity must exceed the liquid volume to leave headspace.")
    if not isfinite(temperature_c) or temperature_c <= -273.15:
        raise ValueError("Temperature must be finite and above absolute zero.")
    if not isfinite(biomass_g) or biomass_g < 0:
        raise ValueError("Starting biomass must be a finite, nonnegative mass.")
    if not isfinite(duration_hours) or duration_hours <= 0:
        raise ValueError("Simulation duration must be finite and greater than zero.")
    if recipe.water_mass_g <= 0:
        raise ValueError("The simulation requires a recipe with added water.")

    import numpy as np

    from fermentation_simulator.batch import Batch
    from fermentation_simulator.fermentation_simulator import FermentationSimulator
    from fermentation_simulator.reactor import Reactor

    reactor = Reactor(volume=reactor_volume_l, radius=8, T_set=temperature_c, P_tot=1)
    batch = Batch(
        yeast="yeast_proxy",
        feedstock=recipe.feedstock,
        liquid_volume=recipe.volume_l,
        water_mass=recipe.water_mass_g,
        honey_mass=recipe.honey_mass_g,
        biomass_mass=biomass_g,
        added_sugar_mass=recipe.added_sugar_g,
        honey_sugar_fraction=recipe.honey_sugar_fraction,
    )
    try:
        with np.errstate(over="raise", invalid="raise", divide="raise"):
            return FermentationSimulator(reactor, batch, duration_hours).run()
    except FloatingPointError as error:
        raise ValueError(
            "The simulation became unstable with these settings. Check the fermenter "
            "headspace, temperature, and starting biomass."
        ) from error
