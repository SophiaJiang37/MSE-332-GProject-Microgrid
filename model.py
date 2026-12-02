import numpy as np
import gurobipy as gp
from gurobipy import GRB
import parameters as p


def build_model(
    hourly_data,
    objective="cost",
    *,
    # cost_limit=None,
    use_wind=True,
    use_flex=True,
    min_battery_kwh=0,
):
    
    """Sets & Parameters"""

    if objective not in ("cost", "grid_energy", "peak"):
        raise ValueError("Choose cost, grid_energy or peak")

    # if objective != "cost" and cost_limit is None:
        # raise ValueError("Set cost_limit when minimizing grid energy or peak")

    hours = range(len(hourly_data))
    years = list(p.YEARS_REPRESENTED)
    scenarios = list(p.SCENARIO_PROBABILITY)
    dt = p.HOURS_PER_STEP

    # Energy uses the number of years represented
    # Cost uses the discounted weight of those years
    year_count, cost_weight = p.year_weights(p.DISCOUNT_RATE)

    base_demand = hourly_data["demand_kW"].to_numpy()
    buy_price = hourly_data["buy_price"].to_numpy()
    sell_price = hourly_data["sell_price"].to_numpy()
    sell_price = np.minimum(sell_price, buy_price)

    # Each solar scenario has its own hourly profile
    solar_cf = {}
    for s in scenarios:
        solar_cf[s] = hourly_data[f"solar_cf_{s}"].to_numpy()

    # All scenarios share one wind profile
    if use_wind:
        wind_cf = hourly_data["CF_wind"].to_numpy()

    # Each group contains the hours that belong to one day
    if use_flex:
        days = hourly_data.groupby(["Month", "Day"], sort=False).indices

    model = gp.Model("UW_microgrid")

    """Design Decision Variables"""

    # Install equipment once for all years and scenarios
    panels = model.addVar(vtype=GRB.INTEGER, ub=p.MAX_PANELS, name="panels") # Constraint No.5: Space limits
    
    # Constraint No.3: Battery limits
    battery = model.addVar(
        lb=min_battery_kwh, ub=p.MAX_BATTERY_KWH, name="battery_kWh"
    )

    # Set turbines to 0 when wind is turned off
    turbine_limit = p.MAX_TURBINES if use_wind else 0 # Constraint No.5: Space limits
    turbines = model.addVar(vtype=GRB.INTEGER, ub=turbine_limit, name="turbines")

    curtail = model.addVars(hours, years, scenarios, name="curtail")

    """Operating Decision Variables"""

    # Each variable is indexed by hour t and modelled year m and solar scenario s
    # Gurobi uses zero as the default lower bound
    grid = model.addVars( 
        hours, years, scenarios, ub=p.GRID_IMPORT_LIMIT_KW, name="grid" # Constraint No.2: Grid limits
    )
    export = model.addVars(
        hours, years, scenarios, ub=p.GRID_EXPORT_LIMIT_KW, name="export"
    )
    charge = model.addVars(
        hours, years, scenarios, ub=p.MAX_BATTERY_POWER_KW, name="charge"
    )
    discharge = model.addVars(
        hours, years, scenarios, ub=p.MAX_BATTERY_POWER_KW, name="discharge"
    )

    # Energy stored in the battery at the end of each hour in kWh
    soc = model.addVars(hours, years, scenarios, name="soc")

    if use_flex:
        shift_up = model.addVars(hours, years, scenarios, name="shift_up")
        shift_down = model.addVars(hours, years, scenarios, name="shift_down")

    if objective == "peak":
        peak = model.addVar(name="peak_kW")

    # Constraints and annual grid operation
    

    # Start both totals at zero
    operating_cost = gp.LinExpr()  # Discounted cost of grid purchases minus export revenue in CAD
    total_grid_energy = gp.LinExpr() # Total electricity bought from the grid in kWh

    for m in years:
        # Demand grows and panel output falls after the first year
        demand = base_demand * (1 + p.DEMAND_GROWTH) ** (m - 1)
        panel_power = p.PANEL_POWER_KW * (1 - p.PV_DEGRADATION) ** (m - 1)

        for s in scenarios:
            for t in hours:
                # On-site generation available during this hour in kW
                onsite = solar_cf[s][t] * panel_power * panels
                if use_wind:
                    onsite += wind_cf[t] * p.TURBINE_POWER_KW * turbines

                # Up to 5 percent of demand can move into or out of this hour
                load = demand[t]
                if use_flex:
                    shift_limit = p.FLEXIBLE_SHARE * demand[t] # Constraint No.6: Hourly demand shift limits
                    shift_up[t, m, s].UB = shift_limit
                    shift_down[t, m, s].UB = shift_limit
                    load = load + shift_up[t, m, s] - shift_down[t, m, s]

                # Constraint No.1: Meet demand after curtailment
                model.addConstr(
                    onsite - curtail[t, m, s] + grid[t, m, s] + discharge[t, m, s]
                    == load + charge[t, m, s] + export[t, m, s]
                )

                # Constraint No.2: Grid limits
                model.addConstr(export[t, m, s] + curtail[t, m, s] <= onsite)
                
                # Battery capacity limits charging power, discharging power and stored energy
                model.addConstr(charge[t, m, s] <= p.BATTERY_C_RATE * battery)
                model.addConstr(discharge[t, m, s] <= p.BATTERY_C_RATE * battery)
                model.addConstr(soc[t, m, s] <= battery)

                # Constraint No.4: Battery state of charge
                # Link the first hour to the last hour so the battery cycle repeats
                previous = t - 1 if t > 0 else len(hours) - 1
                # Update stored energy after charging and discharging losses
                model.addConstr(
                    soc[t, m, s] == soc[previous, m, s]
                    + charge[t, m, s] * p.CHARGE_EFFICIENCY * dt
                    - discharge[t, m, s] * dt / p.DISCHARGE_EFFICIENCY
                )

                # Constraint No.8: Peak grid draw for O3
                if objective == "peak":
                    model.addConstr(grid[t, m, s] <= peak)

            # Constraint No.7: Daily demand shift balance
            if use_flex:
                for day_hours in days.values():
                    model.addConstr(
                        gp.quicksum(shift_up[t, m, s] for t in day_hours)
                        == gp.quicksum(shift_down[t, m, s] for t in day_hours)
                    )
                    

            # Net electricity cost and imported energy for this year and scenario
            annual_cost = gp.quicksum(
                buy_price[t] * grid[t, m, s] - sell_price[t] * export[t, m, s]
                for t in hours
            ) * dt

            annual_energy = gp.quicksum(grid[t, m, s] for t in hours) * dt

            probability = p.SCENARIO_PROBABILITY[s]
            operating_cost += probability * cost_weight[m] * annual_cost
            total_grid_energy += probability * year_count[m] * annual_energy


    """Objective functions"""

    # Equipment is bought at the start of the project
    installation_cost = (
        p.PANEL_COST_CAD * panels
        + p.BATTERY_COST_CAD_PER_KWH * battery
        + p.TURBINE_COST_CAD * turbines
    )

    # Each battery replacement is discounted from its replacement year
    replacement_cost = gp.LinExpr()
    for year in p.REPLACEMENT_YEARS:
        replacement_cost += (
            p.BATTERY_COST_CAD_PER_KWH * battery / (1 + p.DISCOUNT_RATE) ** year
        )
    # Salvage value: credit the unused life of battery and solar panel
    last_battery_year = max(p.REPLACEMENT_YEARS, default=0)
    salvage_value = (
        p.salvage_per_unit(p.PANEL_COST_CAD, p.PANEL_LIFE_YEARS, 0) * panels
        + p.salvage_per_unit(
            p.BATTERY_COST_CAD_PER_KWH, p.BATTERY_LIFE_YEARS, last_battery_year
        ) * battery
        + p.salvage_per_unit(p.TURBINE_COST_CAD, p.TURBINE_LIFE_YEARS, 0) * turbines
    )
    total_cost = installation_cost + replacement_cost - salvage_value  + operating_cost 

    # Grid energy and peak objectives must stay within the allowed budget (decide not to use)
    # if objective != "cost":
        # model.addConstr(total_cost <= cost_limit, name="budget")

    if objective == "cost":
        model.setObjective(total_cost, GRB.MINIMIZE)
    elif objective == "grid_energy":
        model.setObjective(total_grid_energy, GRB.MINIMIZE)
    else:
        model.setObjective(peak, GRB.MINIMIZE)


    """Results Section"""
    
    # run_simulation.py uses these variables and expressions after solving
    results = {
        "curtail": curtail,
        "installation_cost": installation_cost,
        "replacement_cost": replacement_cost,
        "operating_cost": operating_cost,
        "salvage_value": salvage_value,
        "panels": panels,
        "battery": battery,
        "turbines": turbines,
        "grid": grid,
        "export": export,
        "charge": charge,
        "discharge": discharge,
        "soc": soc,
        "total_cost": total_cost,
        "total_grid_energy": total_grid_energy,
    }

    if use_flex:
        results["shift_up"] = shift_up
        results["shift_down"] = shift_down

    if objective == "peak":
        results["peak"] = peak

    return model, results