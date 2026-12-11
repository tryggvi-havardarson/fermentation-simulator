import numpy as np
from matplotlib.axes import Axes
from matplotlib.figure import Figure


def draw_fermentation_graph(
    time_hours: np.ndarray,
    biomass_concentration: np.ndarray,
    sugar_concentration: np.ndarray,
    ethanol_concentration: np.ndarray,
) -> tuple[Figure, Axes]:
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(11, 6))
    plot_fermentation(
        ax, time_hours, biomass_concentration, sugar_concentration, ethanol_concentration
    )
    fig.tight_layout()
    plt.show()
    return fig, ax


def plot_fermentation(
    ax: Axes,
    time_hours: np.ndarray,
    biomass_concentration: np.ndarray,
    sugar_concentration: np.ndarray,
    ethanol_concentration: np.ndarray,
) -> None:
    ax.plot(
        time_hours,
        biomass_concentration,
        linewidth=2.2,
        label="Biomass Concentration",
    )
    ax.plot(
        time_hours,
        sugar_concentration,
        linewidth=2.2,
        label="Sugar Concentration",
    )
    ax.plot(
        time_hours,
        ethanol_concentration,
        linewidth=2.2,
        label="Ethanol Concentration",
    )

    ax.set_title("Fermentation Process Profile", fontsize=15, fontweight="bold")
    ax.set_xlabel("Fermentation time [h]")
    ax.set_ylabel("Concentration [g/L]")

    ax.grid(True, linestyle="--", alpha=0.35)
    ax.legend()
    ax.margins(x=0)


def draw_escaped_mass_graph(
    time_hours: np.ndarray,
    total_mass_escaped: np.ndarray,
    co2_mass_escaped: np.ndarray,
) -> tuple[Figure, Axes]:
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(11, 6))
    plot_escaped_mass(ax, time_hours, total_mass_escaped, co2_mass_escaped)
    fig.tight_layout()
    plt.show()
    return fig, ax


def plot_escaped_mass(
    ax: Axes,
    time_hours: np.ndarray,
    total_mass_escaped: np.ndarray,
    co2_mass_escaped: np.ndarray,
) -> None:
    ax.plot(
        time_hours,
        total_mass_escaped,
        linewidth=2.2,
        label="Total cumulative mass escaped",
    )

    ax.plot(
        time_hours,
        co2_mass_escaped,
        linewidth=2.2,
        label="Cumulative carbon dioxide mass escaped",
    )

    ax.set_title("Fermentation Mass Loss", fontsize=15, fontweight="bold")
    ax.set_xlabel("Fermentation time [h]")
    ax.set_ylabel("Mass [g]")

    ax.grid(True, linestyle="--", alpha=0.35)
    ax.legend()
    ax.margins(x=0)
