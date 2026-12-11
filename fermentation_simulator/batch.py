from fermentation_simulator.database import databases
from fermentation_simulator.yeast import Yeast


class Batch:
    """Starting batch inputs, with liquid volume in liters and masses in grams."""

    def __init__(
        self,
        yeast: str,
        feedstock: str,
        liquid_volume: float,
        water_mass: float,
        honey_mass: float,
        biomass_mass: float,
        *,
        added_sugar_mass: float = 0,
        honey_sugar_fraction: float | None = None,
    ) -> None:
        self.yeast = Yeast(yeast)
        self.feedstock = feedstock
        self.liquid_volume = liquid_volume
        self.water_mass = water_mass
        self.honey_mass = honey_mass
        self.biomass_mass = biomass_mass
        self.added_sugar_mass = added_sugar_mass

        feedstock_data = databases.feedstock_database[str(feedstock)]
        if honey_sugar_fraction is None:
            honey_sugar_fraction = feedstock_data["sugar_mass_concentration"]
        self.sugar_mass = honey_sugar_fraction * self.honey_mass + self.added_sugar_mass

