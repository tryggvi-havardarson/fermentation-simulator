"use strict";

const element = (id) => document.getElementById(id);
const form = element("batch");
const format = (value, digits = 2) => value.toLocaleString(undefined, {
  minimumFractionDigits: digits,
  maximumFractionDigits: digits,
});
let feedstocks = {};

function number(id) {
  const input = element(id);
  return input.value === "" ? undefined : input.valueAsNumber;
}

function show(id, visible) {
  const group = element(id);
  group.hidden = !visible;
  for (const field of group.querySelectorAll("input, select")) {
    field.disabled = !visible;
  }
}

function mode() {
  return form.elements.mode.value;
}

function updateFields() {
  const start = mode();
  const source = element("source").value;
  const target = start !== "ingredients";
  show("ingredients", !target);
  show("targets", target);
  show("og-field", start === "og");
  show("abv-field", start === "abv");
  show("fixed-honey-field", target && source === "fixed-honey");
  show("fixed-sugar-field", target && source === "fixed-sugar");
  show("honey-settings", target ? source !== "sugar" : number("honey") > 0);
}

function recipeInputs() {
  const start = mode();
  const source = element("source").value;
  const recipe = {
    volume_l: number("volume"),
    feedstock: element("feedstock").value,
    assumed_final_gravity: number("final-gravity"),
    honey_sugar_percent: element("honey-settings").hidden ? undefined : number("honey-percent"),
  };
  if (start === "ingredients") {
    recipe.honey_mass_g = number("honey");
    recipe.added_sugar_g = number("sugar");
    return recipe;
  }
  if (start === "og") {
    recipe.target_og = number("og");
  } else {
    recipe.target_abv_percent = number("abv");
  }
  if (source === "sugar") recipe.honey_mass_g = 0;
  if (source === "fixed-honey") recipe.honey_mass_g = number("fixed-honey");
  if (source === "fixed-sugar") recipe.added_sugar_g = number("fixed-sugar");
  return recipe;
}

function simulationInputs() {
  return {
    temperature_c: number("temperature"),
    duration_hours: number("duration"),
    reactor_volume_l: number("capacity"),
    biomass_g: number("biomass"),
  };
}

function setError(message = "") {
  element("error").textContent = message;
  element("error").hidden = !message;
}

function setBusy(busy) {
  for (const id of ["inputs", "simulation-options", "calculate", "simulate", "quit"]) {
    element(id).disabled = busy;
  }
  form.setAttribute("aria-busy", String(busy));
}

function resetSimulation() {
  element("simulation-result").hidden = true;
  element("empty-simulation").hidden = false;
}

function resetRecipe() {
  for (const value of element("recipe").querySelectorAll("dd")) {
    value.textContent = "—";
  }
  element("assumptions").hidden = true;
}

function showRecipe(recipe) {
  element("out-honey").textContent = `${format(recipe.honey_mass_g)} g`;
  element("out-sugar").textContent = `${format(recipe.added_sugar_g)} g`;
  element("out-water").textContent = `${format(recipe.water_volume_l, 3)} L`;
  element("out-og").textContent = format(recipe.original_gravity, 5);
  element("out-total").textContent = `${format(recipe.sugar_mass_g)} g`;
  element("out-abv").textContent = `${format(recipe.estimated_abv_percent)}%`;
  const water = `Water to add ${format(recipe.water_mass_g)} g`;
  const brix = `${format(recipe.degrees_brix)} °Bx at 20 °C`;
  const fg = `ABV assumes final gravity ${format(recipe.assumed_final_gravity, 3)}`;
  element("assumptions").textContent = [water, brix, fg].join(" · ");
  element("assumptions").hidden = false;
}

function showSimulation(result) {
  element("out-time").textContent = `${format(result.duration_hours)} h`;
  element("out-residual").textContent = `${format(result.residual_sugar_g_per_l)} g/L`;
  element("out-ethanol").textContent = `${format(result.ethanol_g_per_l)} g/L`;
  element("out-co2").textContent = `${format(result.escaped_co2_g)} g`;
  element("fermentation-chart").src = result.charts[0];
  element("gas-chart").src = result.charts[1];
  element("empty-simulation").hidden = true;
  element("simulation-result").hidden = false;
}

async function request(path, payload) {
  const options = payload === undefined ? {} : {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify(payload),
  };
  let response;
  try {
    response = await fetch(path, options);
  } catch {
    throw new Error("The local simulator is unavailable. Launch it again to reconnect.");
  }
  const result = await response.json();
  if (!response.ok) throw new Error(result.error);
  return result;
}

async function processBatch(action) {
  const simulate = action === "simulate";
  const payload = {recipe: recipeInputs()};
  if (simulate) payload.simulation = simulationInputs();
  setBusy(true);
  setError();
  element("status").textContent = simulate ? "Running simulation…" : "Calculating…";
  try {
    const result = await request(`/api/${action}`, payload);
    showRecipe(result.recipe);
    if (simulate) showSimulation(result.simulation);
    element("status").textContent = simulate ? "Simulation ready" : "Recipe ready";
  } catch (error) {
    setError(error.message);
    element("status").textContent = "Check batch setup";
  } finally {
    setBusy(false);
  }
}

form.addEventListener("input", (event) => {
  if (event.target.id === "feedstock") {
    element("honey-percent").value = feedstocks[event.target.value];
  }
  updateFields();
  if (!element("settings").contains(event.target)) resetRecipe();
  resetSimulation();
  setError();
  element("status").textContent = "Inputs changed";
});

form.addEventListener("submit", (event) => {
  event.preventDefault();
  const action = event.submitter?.value || "calculate";
  const fields = action === "simulate" ? form : element("inputs");
  for (const field of fields.querySelectorAll("input, select")) {
    if (field.willValidate && !field.validity.valid) {
      if (element("settings").contains(field)) element("settings").open = true;
      field.reportValidity();
      return;
    }
  }
  processBatch(action);
});

element("quit").addEventListener("click", async () => {
  setBusy(true);
  try {
    await request("/api/quit", {});
    document.querySelector(".workspace").hidden = true;
    element("closed").hidden = false;
  } catch (error) {
    setBusy(false);
    setError(error.message);
  }
});

async function initialize() {
  try {
    const config = await request("/api/config");
    feedstocks = config.feedstocks;
    const preset = element("feedstock");
    for (const name of Object.keys(feedstocks)) {
      const label = name.replace(/_honey$/, "").replaceAll("_", " ")
        .replace(/\b\w/g, (letter) => letter.toUpperCase());
      preset.add(new Option(label, name));
    }
    preset.value = config.default_feedstock;
    element("honey-percent").value = feedstocks[preset.value];
    element("final-gravity").value = config.assumed_final_gravity.toFixed(3);
    updateFields();
    await processBatch("calculate");
  } catch (error) {
    setError(error.message);
    element("status").textContent = "Could not load";
  }
}

initialize();
