"""Write one solved microgrid case to an Excel workbook."""
from pathlib import Path
from tempfile import NamedTemporaryFile
from math import isfinite

from openpyxl import Workbook
from gurobipy import GRB
import parameters as p


def export_results(path, model, results, hourly_data, *, objective, scenario,
                   use_wind, min_battery_kwh=0, demand_multiplier=1.0,
                   solar_cf_multiplier=1.0):
    """Pass the same hourly_data used to build the model (stress already applied).

    Multipliers are recorded for reference. Call before changing the model parameters.
    """
    if not model.SolCount:
        raise ValueError("A feasible solution is required for export")

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    years, weights = p.year_weights(p.DISCOUNT_RATE)
    flex = "shift_up" in results
    dt = p.HOURS_PER_STEP
    tol = model.Params.FeasibilityTol
    panels, battery, turbines = (results[k].X for k in ("panels", "battery", "turbines"))
    peak_limit = results["peak"].X if "peak" in results else None

    book = Workbook(write_only=True)
    summary = book.create_sheet("Summary")
    settings = book.create_sheet("Case inputs")
    annual = book.create_sheet("Year and scenario")
    checks = book.create_sheet("Constraint checks")
    hourly = book.create_sheet("Hourly decisions")
    summary.append(["Outcome", "Value", "Unit"])
    settings.append(["Parameter", "Value"])
    for name, value in (
        ("Objective", objective), ("Scenario", scenario), ("Hours per profile", len(hourly_data)),
        ("Wind enabled", use_wind), ("Demand flexibility enabled", flex),
        ("Demand multiplier applied to input", demand_multiplier),
        ("Solar CF multiplier applied to input", solar_cf_multiplier),
        ("Minimum BESS capacity (kWh)", min_battery_kwh),
    ):
        settings.append([name, value])
    for name, value in vars(p).items():
        if name.isupper():
            settings.append([name, value if isinstance(value, (int, float, str)) else str(value)])

    annual.append(["Model year", "PV scenario", "Probability", "Years represented",
                   "Discount weight", "Grid imports (kWh)", "Exports (kWh)",
                   "Peak imports (kW)", "Net grid cost (CAD)", "Grid emissions (kg CO2e)"])
    hourly.append(["Model year", "PV scenario", "t", "Month", "Day", "Hour",
                   "Demand before shifting (kW)", "PV available (kW)", "Wind available (kW)",
                   "Grid imports (kW)", "Exports (kW)", "Charge (kW)", "Discharge (kW)",
                   "SOC (kWh)", "Shift up (kW)", "Shift down (kW)", "Adjusted demand (kW)",
                   "Buy price (CAD/kWh)", "Sell price (CAD/kWh)"])

    # Track the largest violation over all hours. Inactive constraints stay blank.
    violations = {}

    def check(name, unit, *errors):
        key = (name, unit)
        violations[key] = max(violations.get(key, 0.0), *errors)

    check("3 Battery limits", "kWh", min_battery_kwh - battery, battery - p.MAX_BATTERY_KWH)
    check("5 Space limits", "count", -panels, panels - p.MAX_PANELS, -turbines,
          turbines - (p.MAX_TURBINES if use_wind else 0))
    check("Integer design variables", "count", abs(panels - round(panels)),
          abs(turbines - round(turbines)))
    records = list(hourly_data.itertuples(index=False))
    max_import = 0.0
    for m in years:
        growth = (1 + p.DEMAND_GROWTH) ** (m - 1)
        panel_kw = panels * p.PANEL_POWER_KW * (1 - p.PV_DEGRADATION) ** (m - 1)
        expected_emissions = 0.0
        for s, probability in p.SCENARIO_PROBABILITY.items():
            imports = exports = grid_cost = peak = 0.0
            daily_shift = {}
            previous_soc = results["soc"][len(records) - 1, m, s].X
            for i, row in enumerate(records):
                key = (i, m, s)
                grid, export, charge, discharge, soc = (
                    results[k][key].X for k in ("grid", "export", "charge", "discharge", "soc")
                )
                up = results["shift_up"][key].X if flex else 0.0
                down = results["shift_down"][key].X if flex else 0.0
                demand = row.demand_kW * growth
                adjusted = demand + up - down
                solar = getattr(row, f"solar_cf_{s}") * panel_kw
                wind = row.CF_wind * turbines * p.TURBINE_POWER_KW if use_wind else 0.0
                onsite = solar + wind
                curtail = results["curtail"][key].X
                balance = onsite - curtail + grid + discharge - adjusted - charge - export
                check("1 Meet demand", "kW", abs(balance))
                check("2 Grid limits", "kW", export + curtail - onsite,
                      grid - p.GRID_IMPORT_LIMIT_KW, export - p.GRID_EXPORT_LIMIT_KW,
                      -grid, -export, -curtail)
                check("3 Battery limits", "kW", max(charge, discharge) - p.MAX_BATTERY_POWER_KW,
                      max(charge, discharge) - p.BATTERY_C_RATE * battery, -charge, -discharge)
                check("3 Battery limits", "kWh", soc - battery, -soc)
                predicted_soc = previous_soc + dt * (
                    p.CHARGE_EFFICIENCY * charge - discharge / p.DISCHARGE_EFFICIENCY)
                check("4 Battery state of charge", "kWh", abs(soc - predicted_soc))
                previous_soc = soc
                if flex:
                    check("6 Hourly demand shift limits", "kW", max(up, down) - p.FLEXIBLE_SHARE * demand,
                          -up, -down)
                    day = (row.Month, row.Day)
                    daily_shift[day] = daily_shift.get(day, 0.0) + up - down
                if peak_limit is not None:
                    check("8 Peak grid draw", "kW", grid - peak_limit)
                imports += grid * dt
                exports += export * dt
                grid_cost += (row.buy_price * grid - row.sell_price * export) * dt
                peak = max(peak, grid)
                hourly.append([m, s, row.t, row.Month, row.Day, row.Hour, demand, solar, wind,
                               grid, export, charge, discharge, soc, up if flex else None,
                               down if flex else None, adjusted, row.buy_price, row.sell_price])
            if flex:
                check("7 Daily demand shift balance", "kWh", max(abs(v) * dt for v in daily_shift.values()))
            emissions = imports * p.GRID_EMISSIONS_KG_PER_KWH
            expected_emissions += probability * emissions
            max_import = max(max_import, peak)
            annual.append([m, s, probability, years[m], weights[m], imports, exports, peak,
                           grid_cost, emissions])
        summary.append([f"Expected grid emissions, model year {m}", expected_emissions, "kg CO2e"])

    checks.append(["Constraint", "Unit", "Maximum violation", "Tolerance", "Result"])
    for (name, unit), value in sorted(violations.items()):
        threshold = model.Params.IntFeasTol if name == "Integer design variables" else tol
        checks.append([name, unit, value, threshold, "PASS" if value <= threshold else "FAIL"])
    for name, unit in [("6 Hourly demand shift limits", "kW"), ("7 Daily demand shift balance", "kWh"),
                       ("8 Peak grid draw", "kW")]:
        if (name, unit) not in violations:
            checks.append([name, unit, None, None, "N/A"])

    energy = results["total_grid_energy"].getValue()
    for name, value, unit in [
        ("Solar panels", panels, "count"), ("BESS capacity", battery, "kWh"),
        ("Wind turbines", turbines, "count"), ("Expected total grid imports", energy, "kWh"),
        ("Maximum hourly grid import", max_import, "kW"),
        ("Expected total grid emissions", energy * p.GRID_EMISSIONS_KG_PER_KWH, "kg CO2e"),
        ("Objective value", model.ObjVal, {"cost": "CAD", "grid_energy": "kWh", "peak": "kW"}[objective]),
        ("Solver status", "OPTIMAL" if model.Status == GRB.OPTIMAL else model.Status, None),
        ("Solve time", model.Runtime, "seconds"),
        ("MIP gap", 100 * model.MIPGap if isfinite(model.MIPGap) else None, "%"),
    ]:
        summary.append([name, value, unit])
    if peak_limit is not None:
        summary.append(["Peak decision variable", peak_limit, "kW"])
    for name in ("installation_cost", "replacement_cost", "operating_cost", "salvage_value", "total_cost"):
        summary.append([name.replace("_", " ").capitalize(), results[name].getValue(), "CAD, present value"])

    # Replace the destination only after the complete workbook has been saved.
    with NamedTemporaryFile(dir=path.parent, suffix=".xlsx", delete=False) as temp:
        temp_path = Path(temp.name)
    try:
        book.save(temp_path)
        temp_path.replace(path)
    finally:
        temp_path.unlink(missing_ok=True)
    return path