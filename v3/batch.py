from v3.database import databases
from v3.yeast import Yeast


class Batch:
    def __init__(
        self,
        yeast: Yeast,
        feedstock: str,
        liquid_volume: float,
        water_mass: float,
        honey_mass: float,
        biomass_mass: float,
    ) -> None:
        self.yeast = Yeast(yeast)
        self.feedstock = feedstock
        self.liquid_volume = liquid_volume
        self.water_mass = water_mass
        self.honey_mass = honey_mass
        self.biomass_mass = biomass_mass

        self.sugar_mass = databases.feedstock_database[str(self.feedstock)]["sugar_mass_concentration"]*self.honey_mass

    def op(self):
        print(databases.__file__)
        print(databases.feedstock_database["rowse_squeezy_honey"])

