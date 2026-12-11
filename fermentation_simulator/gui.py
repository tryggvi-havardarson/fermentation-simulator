"""Serve the desktop simulator interface on this computer's loopback address."""

from __future__ import annotations

import base64
from dataclasses import asdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
import json
import logging
from pathlib import Path
from threading import Lock
from typing import TYPE_CHECKING
import webbrowser

from fermentation_simulator.database.databases import feedstock_database
from fermentation_simulator.process.target import (
    DEFAULT_FEEDSTOCK,
    DEFAULT_FINAL_GRAVITY,
    calculate_recipe,
)

if TYPE_CHECKING:
    from fermentation_simulator.fermentation_simulator import SimulationResult

UI_DIRECTORY = Path(__file__).with_name("ui")
STATIC_ASSETS = {
    "/": ("index.html", "text/html"),
    "/app.css": ("app.css", "text/css"),
    "/app.js": ("app.js", "text/javascript"),
}
PLOT_LOCK = Lock()


def _charts(result: SimulationResult) -> list[str]:
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure

    from fermentation_simulator.plotting import plot_escaped_mass, plot_fermentation

    plots = (
        (plot_fermentation, result.biomass_g_per_l, result.sugar_g_per_l, result.ethanol_g_per_l),
        (plot_escaped_mass, result.cumulative_gas_escaped_g, result.cumulative_co2_escaped_g),
    )
    images = []
    with PLOT_LOCK:
        for plot, *series in plots:
            figure = Figure(figsize=(5.4, 3.2), dpi=140, layout="tight")
            plot(figure.subplots(), result.time_hours, *series)
            with BytesIO() as buffer:
                FigureCanvasAgg(figure).print_png(buffer)
                encoded = base64.b64encode(buffer.getvalue()).decode("ascii")
                images.append("data:image/png;base64," + encoded)
    return images


def _recipe_response(payload: dict, *, simulate: bool) -> dict:
    recipe = calculate_recipe(**payload["recipe"])
    response = asdict(recipe) | {
        "sugar_mass_g": recipe.sugar_mass_g,
        "water_volume_l": recipe.water_volume_l,
    }
    if not simulate:
        return {"recipe": response}

    from fermentation_simulator.process.workflow import run_recipe

    result = run_recipe(recipe, **payload.get("simulation", {}))
    return {
        "recipe": response,
        "simulation": {
            "duration_hours": result.duration_hours,
            "residual_sugar_g_per_l": float(result.sugar_g_per_l[-1]),
            "ethanol_g_per_l": float(result.ethanol_g_per_l[-1]),
            "escaped_co2_g": float(result.cumulative_co2_escaped_g[-1]),
            "charts": _charts(result),
        },
    }


class SimulatorHandler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:
        pass

    @property
    def _host(self) -> str:
        return f"127.0.0.1:{self.server.server_port}"

    def _send(self, status: int, content_type: str, body: bytes) -> None:
        self.send_response(status)
        self.send_header("Content-Type", f"{content_type}; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, status: int, body: dict) -> None:
        self._send(status, "application/json", json.dumps(body, allow_nan=False).encode("utf-8"))

    def do_GET(self) -> None:
        if self.headers.get("Host") != self._host:
            self._json(403, {"error": "Open the simulator at its local address."})
            return
        if self.path == "/api/config":
            self._json(200, {
                "feedstocks": {
                    name: round(data["sugar_mass_concentration"] * 100, 8)
                    for name, data in feedstock_database.items()
                },
                "default_feedstock": DEFAULT_FEEDSTOCK,
                "assumed_final_gravity": DEFAULT_FINAL_GRAVITY,
            })
            return
        asset = STATIC_ASSETS.get(self.path)
        if asset is None:
            self._json(404, {"error": "Page not found."})
            return
        filename, content_type = asset
        self._send(200, content_type, (UI_DIRECTORY / filename).read_bytes())

    def do_POST(self) -> None:
        if self.headers.get("Host") != self._host or self.headers.get("Origin") != f"http://{self._host}":
            self._json(403, {"error": "Open the simulator at its local address."})
            return
        if self.path not in {"/api/calculate", "/api/simulate", "/api/quit"}:
            self._json(404, {"error": "Action not found."})
            return
        if self.headers.get_content_type() != "application/json":
            self._json(415, {"error": "The simulator expects JSON inputs."})
            return
        if self.path == "/api/quit":
            try:
                self._json(200, {"closed": True})
            finally:
                self.server.shutdown()
            return

        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 8192:
                raise ValueError("Recipe input is missing or too large.")
            payload = json.loads(self.rfile.read(size))
            response = _recipe_response(payload, simulate=self.path == "/api/simulate")
            self._json(200, response)
        except (ValueError, OverflowError) as error:
            self._json(400, {"error": str(error)})
        except (TypeError, KeyError):
            self._json(400, {"error": "Check that the recipe and simulation fields contain numbers."})
        except ImportError:
            self._json(503, {"error": "Install NumPy and Matplotlib in the Python environment used to launch the simulator."})
        except (BrokenPipeError, ConnectionAbortedError, ConnectionResetError):
            return
        except Exception:
            logging.exception("The simulator could not complete the request")
            self._json(500, {"error": "The simulator could not finish. Review the inputs and try again."})


def main() -> None:
    with ThreadingHTTPServer(("127.0.0.1", 0), SimulatorHandler) as server:
        address = f"http://127.0.0.1:{server.server_port}"
        print(f"Fermentation Simulator is open at {address}", flush=True)
        webbrowser.open(address)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
