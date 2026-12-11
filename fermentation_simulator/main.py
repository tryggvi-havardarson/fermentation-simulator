from __future__ import annotations

import argparse
from typing import TYPE_CHECKING

from fermentation_simulator.database.databases import feedstock_database
from fermentation_simulator.process.target import (
    DEFAULT_FEEDSTOCK,
    DEFAULT_FINAL_GRAVITY,
    Recipe,
    calculate_recipe,
)

if TYPE_CHECKING:
    from fermentation_simulator.fermentation_simulator import SimulationResult


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Calculate a recipe or simulate fermentation.")
    recipe_inputs = argparse.ArgumentParser(add_help=False)
    recipe_inputs.add_argument("--volume-l", type=float, required=True, help="starting liquid volume")
    recipe_inputs.add_argument(
        "--feedstock", choices=feedstock_database, default=DEFAULT_FEEDSTOCK,
        help="honey preset (default: %(default)s)",
    )
    recipe_inputs.add_argument(
        "--honey-g", type=float, help="honey mass in grams (0 for sugar only)"
    )
    recipe_inputs.add_argument("--sugar-g", type=float, help="added sugar in grams")
    recipe_inputs.add_argument(
        "--honey-sugar-percent", type=float, help="override the honey preset's sugar percentage"
    )
    targets = recipe_inputs.add_mutually_exclusive_group()
    targets.add_argument("--target-og", type=float, help="target starting SG, e.g. 1.080")
    targets.add_argument("--target-abv", type=float, help="target alcohol as a percent, e.g. 10")
    recipe_inputs.add_argument(
        "--final-gravity", type=float, default=DEFAULT_FINAL_GRAVITY,
        help="assumed final gravity for ABV estimates (default: 1.000)",
    )

    commands = parser.add_subparsers(dest="command")
    commands.add_parser(
        "calculate", parents=[recipe_inputs], help="show the recipe and estimates"
    )
    simulate = commands.add_parser(
        "simulate", parents=[recipe_inputs], help="use the recipe to run the simulator"
    )
    simulate.add_argument(
        "--reactor-volume-l", type=float, help="fermenter capacity (default: 125%% of liquid volume)"
    )
    simulate.add_argument("--temperature-c", type=float, default=15, help="fixed temperature")
    simulate.add_argument("--biomass-g", type=float, default=5, help="starting yeast biomass")
    simulate.add_argument("--hours", type=float, default=144, help="simulation duration in hours")
    simulate.add_argument("--no-plot", action="store_true", help="print results without opening plots")
    return parser


def _print_recipe(recipe: Recipe) -> None:
    print(f"Starting volume    {recipe.volume_l:g} L")
    if recipe.honey_mass_g:
        print(
            f"Honey              {recipe.honey_mass_g:.2f} g "
            f"({recipe.feedstock}, {recipe.honey_sugar_fraction:.1%} sugar)"
        )
    else:
        print("Honey              0 g")
    print(f"Added sugar        {recipe.added_sugar_g:.2f} g")
    print(f"Total sugar        {recipe.sugar_mass_g:.2f} g")
    print(f"Water to add       {recipe.water_mass_g:.2f} g ({recipe.water_volume_l:.3f} L)")
    print(f"Original gravity   {recipe.original_gravity:.5f} ({recipe.degrees_brix:.2f} °Bx at 20 °C)")
    print(f"Estimated ABV      {recipe.estimated_abv_percent:.2f}% (assumed FG {recipe.assumed_final_gravity:.3f})")


def _show_plots(result: SimulationResult) -> None:
    from fermentation_simulator import plotting

    plotting.draw_fermentation_graph(
        result.time_hours,
        result.biomass_g_per_l,
        result.sugar_g_per_l,
        result.ethanol_g_per_l,
    )
    plotting.draw_escaped_mass_graph(
        result.time_hours,
        result.cumulative_gas_escaped_g,
        result.cumulative_co2_escaped_g,
    )


def _run_example() -> None:
    from fermentation_simulator.batch import Batch
    from fermentation_simulator.fermentation_simulator import FermentationSimulator
    from fermentation_simulator.reactor import Reactor

    reactor = Reactor(volume=5, radius=8, T_set=15, P_tot=1)
    batch = Batch(
        yeast="yeast_proxy",
        feedstock="rowse_squeezy_honey",
        liquid_volume=4.8,
        water_mass=3200,
        honey_mass=1388,
        biomass_mass=5,
    )
    simulator = FermentationSimulator(reactor, batch, simulation_time=144)

    print("Simulation is now running")
    _show_plots(simulator.run())


def main(argv: list[str] | None = None) -> None:
    parser = _parser()
    args = parser.parse_args(argv)
    if args.command is None:
        _run_example()
        return

    try:
        recipe = calculate_recipe(
            args.volume_l,
            feedstock=args.feedstock,
            honey_mass_g=args.honey_g,
            added_sugar_g=args.sugar_g,
            honey_sugar_percent=args.honey_sugar_percent,
            target_og=args.target_og,
            target_abv_percent=args.target_abv,
            assumed_final_gravity=args.final_gravity,
        )
        if args.command == "calculate":
            _print_recipe(recipe)
            return

        from fermentation_simulator.process.workflow import run_recipe

        result = run_recipe(
            recipe,
            reactor_volume_l=args.reactor_volume_l,
            temperature_c=args.temperature_c,
            biomass_g=args.biomass_g,
            duration_hours=args.hours,
        )
    except ValueError as error:
        parser.error(str(error))

    _print_recipe(recipe)
    print(f"\nSimulated time     {result.duration_hours:.2f} h")
    print(f"Residual sugar     {result.sugar_g_per_l[-1]:.2f} g/L")
    print(f"Final ethanol      {result.ethanol_g_per_l[-1]:.2f} g/L")
    print(f"Escaped CO₂        {result.cumulative_co2_escaped_g[-1]:.2f} g")
    if not args.no_plot:
        _show_plots(result)


if __name__ == "__main__":
    main()
