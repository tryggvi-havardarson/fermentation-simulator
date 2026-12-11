"""Native, offline recipe and simulation window."""

from __future__ import annotations

from contextlib import ExitStack, contextmanager
import logging
import os
from pathlib import Path
from queue import Empty, SimpleQueue
import sys
from tempfile import TemporaryDirectory
from threading import Thread
from typing import TYPE_CHECKING
from zipfile import ZipFile

import tkinter as tk
from tkinter import ttk

from fermentation_simulator.database.databases import feedstock_database
from fermentation_simulator.process.target import (
    DEFAULT_FEEDSTOCK,
    DEFAULT_FINAL_GRAVITY,
    Recipe,
    calculate_recipe,
)
from fermentation_simulator.process.workflow import (
    DEFAULT_BIOMASS_G,
    DEFAULT_DURATION_HOURS,
    DEFAULT_TEMPERATURE_C,
    run_recipe,
)

if TYPE_CHECKING:
    from fermentation_simulator.fermentation_simulator import SimulationResult

FEEDSTOCK_NAMES = {
    name.removesuffix("_honey").replace("_", " ").title(): name
    for name in feedstock_database
}
FEEDSTOCK_LABELS = {name: label for label, name in FEEDSTOCK_NAMES.items()}
BACKGROUND = "#edf4f0"
INK = "#18352d"
ACCENT = "#12614f"
MUTED = "#455e53"


@contextmanager
def desktop_root():
    """Open Tk, with a fallback for Windows installs shipping bundled script archives."""
    with ExitStack() as cleanup:
        try:
            root = tk.Tk()
        except tk.TclError as error:
            libraries = Path(sys.base_prefix) / "tcl"
            archives = [list(libraries.glob(f"lib{library}[0-9]*.zip")) for library in ("tcl", "tk")]
            if (
                sys.platform != "win32"
                or "init.tcl" not in str(error)
                or any(len(matches) != 1 for matches in archives)
            ):
                raise

            directory = cleanup.enter_context(TemporaryDirectory(prefix="fermentation-tk-"))
            for (key, library), (archive,) in zip(
                (("TCL_LIBRARY", "tcl"), ("TK_LIBRARY", "tk")), archives
            ):
                previous = os.environ.get(key)
                if previous is None:
                    cleanup.callback(os.environ.pop, key, None)
                else:
                    cleanup.callback(os.environ.__setitem__, key, previous)
                with ZipFile(archive) as bundle:
                    bundle.extractall(directory)
                os.environ[key] = str(Path(directory) / f"{library}_library")
            root = tk.Tk()

        cleanup.callback(root.destroy)
        yield root


class DesktopApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Fermentation Simulator")
        self.root.minsize(840, 630)
        width = min(1250, root.winfo_screenwidth() - 48)
        height = min(790, root.winfo_screenheight() - 100)
        self.root.geometry(f"{width}x{height}")
        self.root.protocol("WM_DELETE_WINDOW", self.root.quit)
        self._configure_style()

        self.mode = tk.StringVar(root, "Ingredients")
        self.source = tk.StringVar(root, "Honey only")
        self.feedstock = tk.StringVar(root, FEEDSTOCK_LABELS[DEFAULT_FEEDSTOCK])
        self.fields = {
            name: tk.StringVar(root, value)
            for name, value in {
                "volume": "5",
                "honey": "1300",
                "sugar": "100",
                "og": "1.080",
                "abv": "10",
                "fixed_honey": "",
                "fixed_sugar": "",
                "honey_percent": self._preset_sugar_percent(),
                "fg": f"{DEFAULT_FINAL_GRAVITY:.3f}",
                "temperature": str(DEFAULT_TEMPERATURE_C),
                "duration": str(DEFAULT_DURATION_HOURS),
                "capacity": "",
                "biomass": str(DEFAULT_BIOMASS_G),
            }.items()
        }
        self.inputs: list[ttk.Widget] = []
        self.status = tk.StringVar(root)
        self.assumptions = tk.StringVar(root)
        self.recipe_values = self._display_values(("Honey", "Added sugar", "Water to add",
                                                   "Original gravity", "Total sugar", "Estimated ABV"))
        self.simulation_values = self._display_values(("Time simulated", "Residual sugar",
                                                       "Final ethanol", "Escaped CO₂"))
        self.canvas = None
        self.axes = ()

        header = tk.Frame(root, background=INK, padx=20, pady=10)
        header.pack(fill="x")
        tk.Label(
            header, text="Fermentation Simulator", background=INK,
            foreground="white", font=(self.font_family, 17, "bold"),
        ).pack(anchor="w")
        body = ttk.Frame(root, padding=12)
        body.pack(fill="both", expand=True)
        body.columnconfigure(1, weight=1)
        body.rowconfigure(0, weight=1)
        self._build_inputs(body)
        self._build_results(body)

        self.feedstock.trace_add("write", self._update_feedstock)
        for key in ("temperature", "duration", "capacity", "biomass"):
            self.fields[key].trace_add("write", self._simulation_inputs_changed)
        for variable in (
            self.mode, self.source,
            *(self.fields[key] for key in (
                "volume", "honey", "sugar", "og", "abv", "fixed_honey",
                "fixed_sugar", "honey_percent", "fg",
            )),
        ):
            variable.trace_add("write", self._inputs_changed)
        self._update_fields()
        self.calculate()

    def _configure_style(self) -> None:
        self.font_family = "Segoe UI" if sys.platform == "win32" else "sans-serif"
        style = ttk.Style(self.root)
        style.theme_use("clam")
        style.configure(".", background=BACKGROUND, foreground=INK, font=(self.font_family, 10))
        style.configure("Card.TFrame", background="white")
        style.configure("Card.TLabel", background="white")
        style.configure("Title.TLabel", background="white", font=(self.font_family, 13, "bold"))
        style.configure("Note.TLabel", background="white", foreground=MUTED)
        style.configure("Metric.TFrame", background=BACKGROUND)
        style.configure(
            "Metric.TLabel", background=BACKGROUND, foreground=MUTED,
            font=(self.font_family, 9),
        )
        style.configure("Value.TLabel", background=BACKGROUND, font=(self.font_family, 12, "bold"))
        style.configure("TRadiobutton", background="white", padding=(2, 4))
        style.configure("TCheckbutton", background="white", padding=(2, 4))
        style.configure("TEntry", padding=(4, 3))
        style.configure("TCombobox", padding=(4, 3))
        style.configure("TButton", padding=(8, 7))
        style.configure("Primary.TButton", foreground="white", background=ACCENT)
        style.map("Primary.TButton", background=[("disabled", "#587668"), ("active", "#21775e")])

    def _entry(self, parent: ttk.Frame, label: str, key: str, column: int, row: int) -> ttk.Frame:
        field = ttk.Frame(parent, style="Card.TFrame", padding=(0, 0, 6, 4))
        field.grid(column=column, row=row, sticky="ew")
        ttk.Label(field, text=label, style="Card.TLabel").pack(anchor="w")
        entry = ttk.Entry(field, textvariable=self.fields[key], width=13)
        entry.pack(fill="x")
        self.inputs.append(entry)
        return field

    def _combo(self, parent: ttk.Frame, label: str, variable: tk.StringVar, values: tuple[str, ...]) -> None:
        ttk.Label(parent, text=label, style="Card.TLabel").pack(anchor="w")
        combo = ttk.Combobox(parent, textvariable=variable, values=values, state="readonly", width=20)
        combo.pack(fill="x", pady=(0, 5))
        self.inputs.append(combo)

    def _build_inputs(self, body: ttk.Frame) -> None:
        panel = ttk.Frame(body, style="Card.TFrame", padding=12)
        panel.grid(row=0, column=0, sticky="new", padx=(0, 12))
        core = ttk.Frame(panel, style="Card.TFrame")
        core.pack(fill="x")
        core.columnconfigure((0, 1), weight=1)
        ttk.Label(core, text="Batch setup", style="Title.TLabel").grid(row=0, columnspan=2, sticky="w", pady=(0, 5))

        modes = ttk.Frame(core, style="Card.TFrame")
        modes.grid(row=1, columnspan=2, sticky="ew")
        for mode in ("Ingredients", "Target OG", "Target ABV"):
            button = ttk.Radiobutton(modes, text=mode, value=mode, variable=self.mode)
            button.pack(side="left")
            self.inputs.append(button)

        self._entry(core, "Starting volume (L)", "volume", 0, 2)
        self._entry(core, "Assumed final gravity", "fg", 1, 2)
        self.honey_field = self._entry(core, "Honey (g)", "honey", 0, 3)
        self.sugar_field = self._entry(core, "Added sugar (g)", "sugar", 1, 3)
        self.og_field = self._entry(core, "Original gravity", "og", 0, 3)
        self.abv_field = self._entry(core, "Alcohol (% ABV)", "abv", 0, 3)
        self.source_field = ttk.Frame(core, style="Card.TFrame")
        self.source_field.grid(row=4, columnspan=2, sticky="ew")
        self._combo(self.source_field, "Use for the target", self.source, (
            "Honey only", "Plain sugar only", "Fix honey amount", "Fix added sugar",
        ))
        self.fixed_honey = self._entry(core, "Honey to use (g)", "fixed_honey", 0, 5)
        self.fixed_sugar = self._entry(core, "Added sugar to use (g)", "fixed_sugar", 0, 5)
        self.preset = ttk.Frame(core, style="Card.TFrame", padding=(0, 0, 6, 0))
        self.preset.grid(row=6, column=0, sticky="ew")
        self._combo(self.preset, "Honey preset", self.feedstock, tuple(FEEDSTOCK_NAMES))
        self.percent_field = self._entry(core, "Sugar in honey (%)", "honey_percent", 1, 6)

        actions = ttk.Frame(panel, style="Card.TFrame")
        actions.pack(fill="x", pady=(4, 4))
        self.calculate_button = ttk.Button(actions, text="Calculate Recipe", command=self.calculate)
        self.calculate_button.pack(side="left", fill="x", expand=True, padx=(0, 4))
        self.run_button = ttk.Button(actions, text="Run Simulation", command=self.simulate, style="Primary.TButton")
        self.run_button.pack(side="left", fill="x", expand=True, padx=(4, 0))
        ttk.Label(panel, textvariable=self.status, style="Note.TLabel", wraplength=330).pack(fill="x", pady=(4, 0))

        self.settings_open = tk.BooleanVar(self.root)
        ttk.Checkbutton(panel, text="Simulation settings", variable=self.settings_open, command=self._toggle_settings).pack(anchor="w", pady=(7, 0))
        self.settings = ttk.Frame(panel, style="Card.TFrame")
        self.settings.columnconfigure((0, 1), weight=1)
        self._entry(self.settings, "Temperature (°C)", "temperature", 0, 0)
        self._entry(self.settings, "Duration (h)", "duration", 1, 0)
        self._entry(self.settings, "Capacity (L, blank = auto)", "capacity", 0, 1)
        self._entry(self.settings, "Starting yeast (g)", "biomass", 1, 1)

    def _display_values(self, labels: tuple[str, ...]) -> dict[str, tk.StringVar]:
        return {label: tk.StringVar(self.root, "—") for label in labels}

    def _metrics(self, parent: ttk.Frame, values: dict[str, tk.StringVar], columns: int) -> None:
        grid = ttk.Frame(parent, style="Card.TFrame")
        grid.pack(fill="x")
        for column in range(columns):
            grid.columnconfigure(column, weight=1, uniform="metric")
        for index, (label, value) in enumerate(values.items()):
            tile = ttk.Frame(grid, style="Metric.TFrame", padding=(6, 7))
            tile.grid(row=index // columns, column=index % columns, sticky="nsew", padx=3, pady=3)
            ttk.Label(tile, text=label, style="Metric.TLabel").pack(anchor="w")
            ttk.Label(tile, textvariable=value, style="Value.TLabel").pack(anchor="w")

    def _build_results(self, body: ttk.Frame) -> None:
        results = ttk.Frame(body)
        results.grid(row=0, column=1, sticky="nsew")
        recipe = ttk.Frame(results, style="Card.TFrame", padding=12)
        recipe.pack(fill="x", pady=(0, 12))
        ttk.Label(recipe, text="Recipe", style="Title.TLabel").pack(anchor="w", pady=(0, 6))
        self._metrics(recipe, self.recipe_values, 3)
        ttk.Label(recipe, textvariable=self.assumptions, style="Note.TLabel", wraplength=440).pack(anchor="w", pady=(7, 0))

        simulation = ttk.Frame(results, style="Card.TFrame", padding=12)
        simulation.pack(fill="both", expand=True)
        ttk.Label(simulation, text="Simulation", style="Title.TLabel").pack(anchor="w", pady=(0, 6))
        self._metrics(simulation, self.simulation_values, 4)
        self.chart_area = ttk.Frame(simulation, style="Card.TFrame")
        self.chart_area.pack(fill="both", expand=True, pady=(8, 0))
        self.chart_prompt = ttk.Label(
            self.chart_area, text="Run a simulation to see fermentation and gas loss.",
            style="Note.TLabel", wraplength=370,
        )
        self.chart_prompt.pack(anchor="w")

    def _toggle_settings(self) -> None:
        if self.settings_open.get():
            self.settings.pack(fill="x")
        else:
            self.settings.pack_forget()

    def _preset_sugar_percent(self) -> str:
        fraction = feedstock_database[FEEDSTOCK_NAMES[self.feedstock.get()]]["sugar_mass_concentration"]
        return f"{fraction * 100:g}"

    def _update_feedstock(self, *_args: str) -> None:
        self.fields["honey_percent"].set(self._preset_sugar_percent())

    def _update_fields(self) -> None:
        mode = self.mode.get()
        ingredients = mode == "Ingredients"
        source = self.source.get()
        for widget, visible in (
            (self.honey_field, ingredients),
            (self.sugar_field, ingredients),
            (self.og_field, mode == "Target OG"),
            (self.abv_field, mode == "Target ABV"),
            (self.source_field, not ingredients),
            (self.fixed_honey, not ingredients and source == "Fix honey amount"),
            (self.fixed_sugar, not ingredients and source == "Fix added sugar"),
            (self.preset, ingredients or source != "Plain sugar only"),
            (self.percent_field, ingredients or source != "Plain sugar only"),
        ):
            if visible:
                widget.grid()
            else:
                widget.grid_remove()

    def _inputs_changed(self, *_args: str) -> None:
        self._update_fields()
        for value in self.recipe_values.values():
            value.set("—")
        self.assumptions.set("")
        self._clear_simulation()
        self.status.set("Inputs changed. Calculate or run to refresh the results.")

    def _simulation_inputs_changed(self, *_args: str) -> None:
        self._clear_simulation()
        self.status.set("Simulation settings changed. Run to refresh the simulation.")

    def _clear_simulation(self) -> None:
        for value in self.simulation_values.values():
            value.set("—")
        if self.canvas is not None:
            self.canvas.get_tk_widget().pack_forget()
        self.chart_prompt.pack(anchor="w")

    def _number(self, key: str, label: str, default: float | None = None) -> float | None:
        value = self.fields[key].get().strip()
        if not value:
            return default
        try:
            return float(value.replace(",", "."))
        except ValueError as error:
            raise ValueError(f"Enter a number for {label}.") from error

    def _required_number(self, key: str, label: str) -> float:
        number = self._number(key, label)
        if number is None:
            raise ValueError(f"Enter {label}.")
        return number

    def _calculate_recipe(self) -> Recipe:
        mode = self.mode.get()
        source = self.source.get()
        honey = sugar = target_og = target_abv = None
        if mode == "Ingredients":
            honey = self._number("honey", "honey mass")
            sugar = self._number("sugar", "added sugar")
        else:
            if mode == "Target OG":
                target_og = self._required_number("og", "an original gravity")
            else:
                target_abv = self._required_number("abv", "a target ABV")
            if source == "Plain sugar only":
                honey = 0
            elif source == "Fix honey amount":
                honey = self._required_number("fixed_honey", "the honey mass")
            elif source == "Fix added sugar":
                sugar = self._required_number("fixed_sugar", "the added sugar mass")

        return calculate_recipe(
            self._required_number("volume", "the starting volume"),
            feedstock=FEEDSTOCK_NAMES[self.feedstock.get()],
            honey_mass_g=honey,
            added_sugar_g=sugar,
            honey_sugar_percent=None if honey == 0 else self._number("honey_percent", "sugar in honey"),
            target_og=target_og,
            target_abv_percent=target_abv,
            assumed_final_gravity=self._required_number("fg", "the assumed final gravity"),
        )

    def _show_recipe(self, recipe: Recipe) -> None:
        for value, formatted in zip(self.recipe_values.values(), (
            f"{recipe.honey_mass_g:,.2f} g", f"{recipe.added_sugar_g:,.2f} g",
            f"{recipe.water_volume_l:.3f} L", f"{recipe.original_gravity:.5f}",
            f"{recipe.sugar_mass_g:,.2f} g", f"{recipe.estimated_abv_percent:.2f}%",
        )):
            value.set(formatted)
        self.assumptions.set(
            f"Water {recipe.water_mass_g:,.2f} g  ·  {recipe.degrees_brix:.2f} °Bx at 20 °C"
            f"  ·  ABV assumes FG {recipe.assumed_final_gravity:.3f}"
        )

    def calculate(self) -> None:
        try:
            self._show_recipe(self._calculate_recipe())
        except ValueError as error:
            self.status.set(str(error))
        else:
            self.status.set("Recipe ready")

    def _set_busy(self, busy: bool) -> None:
        for widget in (*self.inputs, self.calculate_button, self.run_button):
            widget.state(["disabled" if busy else "!disabled"])

    def simulate(self) -> None:
        try:
            recipe = self._calculate_recipe()
            self._show_recipe(recipe)
            options = {
                "temperature_c": self._number("temperature", "temperature"),
                "duration_hours": self._number("duration", "duration"),
                "reactor_volume_l": self._number("capacity", "fermenter capacity"),
                "biomass_g": self._number("biomass", "starting yeast"),
            }
        except ValueError as error:
            self.status.set(str(error))
            return

        self._clear_simulation()
        self._set_busy(True)
        self.status.set("Running simulation…")
        outcome = SimpleQueue()

        def run() -> None:
            try:
                result = run_recipe(recipe, **{key: value for key, value in options.items() if value is not None})
            except ValueError as error:
                outcome.put(str(error))
            except ImportError:
                outcome.put("Install NumPy and Matplotlib using requirements.txt before running a simulation.")
            except Exception:
                logging.exception("Simulation failed")
                outcome.put("The simulation could not finish. Check the inputs and try again.")
            else:
                outcome.put(result)

        Thread(target=run, daemon=True).start()
        self.root.after(50, self._finish_simulation, outcome)

    def _finish_simulation(self, outcome: SimpleQueue) -> None:
        try:
            result = outcome.get_nowait()
        except Empty:
            self.root.after(50, self._finish_simulation, outcome)
            return
        self._set_busy(False)
        if isinstance(result, str):
            self.status.set(result)
            return
        try:
            self._show_simulation(result)
        except ImportError:
            self.status.set("Install Matplotlib using requirements.txt to display the charts.")
            return
        self.status.set("Simulation ready")

    def _show_simulation(self, result: SimulationResult) -> None:
        from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
        from matplotlib.figure import Figure

        from fermentation_simulator.plotting import plot_escaped_mass, plot_fermentation

        for value, formatted in zip(self.simulation_values.values(), (
            f"{result.duration_hours:.2f} h", f"{result.sugar_g_per_l[-1]:.2f} g/L",
            f"{result.ethanol_g_per_l[-1]:.2f} g/L", f"{result.cumulative_co2_escaped_g[-1]:.2f} g",
        )):
            value.set(formatted)
        if self.canvas is None:
            figure = Figure(figsize=(6.4, 3.3), dpi=100, layout="tight")
            self.axes = figure.subplots(1, 2)
            self.canvas = FigureCanvasTkAgg(figure, master=self.chart_area)
        for ax in self.axes:
            ax.clear()
        left, right = self.axes
        plot_fermentation(left, result.time_hours, result.biomass_g_per_l,
                          result.sugar_g_per_l, result.ethanol_g_per_l)
        plot_escaped_mass(right, result.time_hours, result.cumulative_gas_escaped_g,
                          result.cumulative_co2_escaped_g)
        for ax, title, labels in (
            (left, "Fermentation", ("Biomass", "Sugar", "Ethanol")),
            (right, "Gas loss", ("Total gas", "CO₂")),
        ):
            ax.set_title(title, fontsize=12)
            ax.legend(labels, fontsize=8)
            ax.tick_params(labelsize=8)
        self.chart_prompt.pack_forget()
        self.canvas.get_tk_widget().pack(fill="both", expand=True)
        self.canvas.draw_idle()


def main() -> None:
    with desktop_root() as root:
        DesktopApp(root)
        root.mainloop()


if __name__ == "__main__":
    main()
