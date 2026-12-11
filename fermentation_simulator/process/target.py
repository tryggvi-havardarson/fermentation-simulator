from dataclasses import dataclass
from math import isfinite

from fermentation_simulator.chemistry import abv, brix
from fermentation_simulator.database.databases import feedstock_database

DEFAULT_FEEDSTOCK = "rowse_squeezy_honey"
DEFAULT_FINAL_GRAVITY = 1.000


@dataclass(frozen=True)
class Recipe:
    volume_l: float
    feedstock: str
    honey_sugar_fraction: float
    honey_mass_g: float
    added_sugar_g: float
    water_mass_g: float
    original_gravity: float
    degrees_brix: float
    assumed_final_gravity: float
    estimated_abv_percent: float

    @property
    def sugar_mass_g(self) -> float:
        return self.honey_mass_g * self.honey_sugar_fraction + self.added_sugar_g

    @property
    def water_volume_l(self) -> float:
        return self.water_mass_g / brix.WATER_DENSITY_20C_G_PER_L


def calculate_recipe(
    volume_l: float,
    *,
    feedstock: str = DEFAULT_FEEDSTOCK,
    honey_mass_g: float | None = None,
    added_sugar_g: float | None = None,
    honey_sugar_percent: float | None = None,
    target_og: float | None = None,
    target_abv_percent: float | None = None,
    assumed_final_gravity: float = DEFAULT_FINAL_GRAVITY,
) -> Recipe:
    """Size a recipe to the starting liquid volume using a 20 °C sugar solution."""
    if not isfinite(volume_l) or volume_l <= 0:
        raise ValueError("Batch volume must be greater than zero.")
    if not isfinite(assumed_final_gravity) or assumed_final_gravity <= 0:
        raise ValueError("Assumed final gravity must be greater than zero.")
    if feedstock not in feedstock_database:
        raise ValueError(f"Unknown honey feedstock: {feedstock}.")

    honey_sugar_fraction = feedstock_database[feedstock]["sugar_mass_concentration"]
    if honey_sugar_percent is not None:
        if not isfinite(honey_sugar_percent) or not 0 < honey_sugar_percent <= 100:
            raise ValueError("Honey sugar content must be greater than 0% and at most 100%.")
        honey_sugar_fraction = honey_sugar_percent / 100

    for mass, label in ((honey_mass_g, "Honey mass"), (added_sugar_g, "Added sugar")):
        if mass is not None and (not isfinite(mass) or mass < 0):
            raise ValueError(f"{label} must be a finite, nonnegative amount.")
    honey_is_fixed = honey_mass_g is not None
    sugar_is_fixed = added_sugar_g is not None
    honey_g = 0 if honey_mass_g is None else honey_mass_g
    sugar_g = 0 if added_sugar_g is None else added_sugar_g

    if target_abv_percent is not None:
        if target_og is not None:
            raise ValueError("Choose either a target OG or a target ABV.")
        if not isfinite(target_abv_percent) or target_abv_percent < 0:
            raise ValueError("Target ABV must be a finite, nonnegative percentage.")
        target_og = abv.gravity_calculator(target_abv_percent, assumed_final_gravity)

    if target_og is None:
        if not (honey_is_fixed or sugar_is_fixed):
            raise ValueError("Enter ingredient amounts, a target OG, or a target ABV.")
        sugar_mass_g = honey_sugar_fraction * honey_g + sugar_g
        original_gravity = brix.gravity_from_sugar_concentration(sugar_mass_g / volume_l)
    else:
        original_gravity = target_og

    degrees_brix = brix.gravity_brix(original_gravity, "brix")
    if assumed_final_gravity > original_gravity:
        raise ValueError("Assumed final gravity cannot exceed the recipe's original gravity.")
    total_mass_g = original_gravity * brix.WATER_DENSITY_20C_G_PER_L * volume_l

    if target_og is not None:
        if honey_is_fixed and sugar_is_fixed:
            raise ValueError("With a target, fix at most one ingredient amount.")
        target_sugar_g = brix.brix_to_sugar_mass(degrees_brix, total_mass_g)
        if honey_is_fixed:
            honey_sugar_g = honey_g * honey_sugar_fraction
            if honey_sugar_g > target_sugar_g:
                raise ValueError("The specified honey alone exceeds the target.")
            sugar_g = target_sugar_g - honey_sugar_g
        else:
            if sugar_g > target_sugar_g:
                raise ValueError("Added sugar alone exceeds the target.")
            honey_g = (target_sugar_g - sugar_g) / honey_sugar_fraction

    water_mass_g = total_mass_g - honey_g - sugar_g
    if not isfinite(water_mass_g) or water_mass_g < -1e-9:
        raise ValueError("These ingredients cannot fit the requested volume and gravity.")
    return Recipe(
        volume_l=volume_l,
        feedstock=feedstock,
        honey_sugar_fraction=honey_sugar_fraction,
        honey_mass_g=honey_g,
        added_sugar_g=sugar_g,
        water_mass_g=max(0, water_mass_g),
        original_gravity=original_gravity,
        degrees_brix=degrees_brix,
        assumed_final_gravity=assumed_final_gravity,
        estimated_abv_percent=abv.abv_calculator(original_gravity, assumed_final_gravity),
    )


def target_water_volume(m_honey, brix_honey, target_abv):

    FG = DEFAULT_FINAL_GRAVITY

    target_OG = abv.gravity_calculator(target_abv, FG)
    brix_target = brix.gravity_brix(target_OG, "brix")
    volume_of_water_litres = brix.brix_to_volume(m_honey, brix_honey, brix_target)

    print("target og:", target_OG)
    print("target brix:", brix_target)
    print("volume:", volume_of_water_litres)


def target_volume(target_abv, target_volume, brix_honey):
    recipe = calculate_recipe(
        target_volume, target_abv_percent=target_abv, honey_sugar_percent=brix_honey
    )
    return recipe.honey_mass_g, recipe.water_volume_l
