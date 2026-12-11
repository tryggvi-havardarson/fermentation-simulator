# Fermentation Simulator

A Python-based batch fermentation simulator for chemical engineering, process modeling, and biochemical reaction simulation.

## Project Goal

The goal of this project is to build a fermentation simulator that models microbial growth and product formation in a batch bioreactor. As the project develops, the simulator will incorporate more realistic biological and engineering phenomena while serving as a tool to strengthen my Python programming and chemical engineering modeling skills.

## Current Features

- Batch fermentation with Monod growth kinetics, a Rosso temperature model, and Euler integration.
- Biomass, sugar, and ethanol histories, plus dissolved, headspace, and escaped CO₂.
- Fermentation and gas-loss plots.
- Yeast and feedstock data, unit conversions, and recipe calculations from ingredient amounts, target OG, or target ABV.
- A desktop window for recipe calculation and simulation.

## Planned Features

- Fermenter weight estimates.
- Process flow diagram.
- Fermentation heat generation model.
- Improved biological realism through growth-phase modeling.

## Run the Simulator

On Windows, double-click **Launch Simulator.cmd**. On Linux, open **Launch Simulator.sh** as a program. In VS Code, select **Run Simulator**. The app opens its own window and works offline after setup.

Choose **Ingredients**, **Target OG**, or **Target ABV**, enter your batch volume, then click **Calculate Recipe** or **Run Simulation**. The ingredient quantities, estimated ABV, and simulation charts appear beside the setup form.

### One-time setup

The desktop window uses Python with Tkinter. Install the simulation dependencies with the following commands from the project folder. If you already have working Python, NumPy, and Matplotlib, you can use the launcher immediately.

**Windows**

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

**Linux**

Install Tkinter and Python's virtual environment support through your distribution. On Debian or Ubuntu, the packages are `python3-tk` and `python3-venv`. Then run:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
chmod +x "Launch Simulator.sh"
```

If your Linux file manager opens shell scripts as text, choose **Run as Program** or run `sh "Launch Simulator.sh"` from the project folder. Both launchers use the project virtual environment if present.

### Command-line access

Run these commands from the repository root.

```text
python -m fermentation_simulator.main calculate --volume-l 5 --honey-g 1300 --sugar-g 100
python -m fermentation_simulator.main calculate --volume-l 5 --target-abv 10
python -m fermentation_simulator.main simulate --volume-l 5 --target-og 1.080
```

Both commands accept the same recipe inputs. `--volume-l` is the starting batch volume after mixing. For a target, honey is the default sugar source. Use `--honey-g 0` for a plain-sugar recipe, or specify one ingredient amount to calculate the other. Set `--feedstock` to select a honey preset and `--honey-sugar-percent` to use a known sugar percentage. Run either command with `--help` for all options.

Recipes estimate gravity from a sugar solution at 20 °C. Estimated ABV uses an assumed final gravity of 1.000 by default. Set `--final-gravity` to use a different assumption. The simulation predicts ethanol over time from the recipe's sugar content.

Add `--no-plot` to print simulation results without opening charts. To see the built-in example, run `python -m fermentation_simulator.main` without arguments.

The local browser interface is also available via `python -m fermentation_simulator.gui`.

For scripts and other interfaces, use `calculate_recipe()` from `fermentation_simulator.process.target` and pass the returned recipe to `run_recipe()` from `fermentation_simulator.process.workflow`.

Run the regression checks with `python -m unittest discover -s tests`.

## Current Assumptions

- Batch fermentation.
- Well-mixed bioreactor.
- Constant reactor temperature.
- Constant reactor volume.

## Current Limitations

- Uses simplified fermentation kinetics.
- Uses proxy yeast parameters.
- The model omits pH, nutrient limitations, contamination, maintenance metabolism, and changing reactor conditions.
