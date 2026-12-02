import argparse
from datetime import datetime
from pathlib import Path

from export_results import export_results
import gurobipy as gp
from gurobipy import GRB

import parameters as p
from data import load_data
from model import build_model


def main():
    """Run a one-day check by default or use --full for the report horizon"""
    parser = argparse.ArgumentParser()
    parser.add_argument("--full", action="store_true")
    parser.add_argument("--model", choices=["baseline", "advanced"], default="advanced")
    parser.add_argument("--objective", type=str.upper, choices=["O1", "O2", "O3"], default="O1")
    parser.add_argument("--scenario", choices=["normal", "high-demand", "low-solar"], default="normal")
    parser.add_argument("--min-battery-kwh", type=float, default=0)
    args = parser.parse_args()

    full_run = args.full
    advanced = args.model == "advanced"
    if not advanced and args.scenario != "normal":
        parser.error("Use the advanced model for stress cases.")
    if not 0 <= args.min_battery_kwh <= p.MAX_BATTERY_KWH:
        parser.error(f"Minimum battery capacity must be between 0 and {p.MAX_BATTERY_KWH} kWh.")

    hourly_data = load_data()
    if full_run:
        print(f"Full run: {args.model}, {args.objective}, {args.scenario}")
    else:
        # Use one complete day so demand can still shift within that day
        # Keep all three solar scenarios and model only year one for this check
        hourly_data = hourly_data.iloc[:24].copy()
        p.YEARS_REPRESENTED = {1: [1]}
        print("One-day check with all three solar scenarios")

    # Change one input for each stress case
    demand_multiplier = 1.0
    solar_multiplier = 1.0
    if args.scenario == "high-demand":
        demand_multiplier = p.HIGH_DEMAND_MULTIPLIER
        hourly_data["demand_kW"] *= demand_multiplier
    elif args.scenario == "low-solar":
        solar_multiplier = p.LOW_SOLAR_CF_MULTIPLIER
        for s in p.SCENARIO_PROBABILITY:
            hourly_data[f"solar_cf_{s}"] *= solar_multiplier

    # Build and solve the selected model
    objectives = {"O1": "cost", "O2": "grid_energy", "O3": "peak"}
    objective = objectives[args.objective]
    model, results = build_model(
        hourly_data,
        objective=objective,
        use_wind=advanced,
        use_flex=advanced,
        min_battery_kwh=args.min_battery_kwh,
    )
    
    model.Params.MIPGap = 0.005
    try:
        model.Params.Threads = 1
        model.Params.Method = 1
        model.optimize()
    except gp.GurobiError as error:
        if error.errno == GRB.Error.SIZE_LIMIT_EXCEEDED:
            raise SystemExit("The full model needs a Gurobi license for larger models") from error
        raise

    # Read the solution only after the solver finds one
    if model.SolCount == 0:
        print("No solution found, Gurobi status", model.Status)
        return

    units = {"O1": "CAD", "O2": "kWh", "O3": "kW"}
    print(f"{args.objective} objective: {model.ObjVal:,.2f} {units[args.objective]}")
    print(f"Total present cost: CAD {results['total_cost'].getValue():,.2f}")
    print(f"Panels: {results['panels'].X:.0f}")
    print(f"Battery: {results['battery'].X:,.1f} kWh")
    print(f"Turbines: {results['turbines'].X:.0f}")
    print(f"Solve time: {model.Runtime:.2f} seconds")
    if model.Status == GRB.OPTIMAL:
        print("Full run solved" if full_run else "One-day check passed")
        
    # Save the results for this case
    horizon = "full" if full_run else "one-day"
    case = f"{horizon}_{args.model}_{args.objective}_{args.scenario}"
    if args.min_battery_kwh:
        case += f"_bess-{args.min_battery_kwh:g}kWh"

    folder = Path(__file__).resolve().parent / "results"
    folder.mkdir(exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    path = folder / f"{case}_{stamp}.xlsx"
    export_results(
        path, model, results, hourly_data,
        objective=objective,
        scenario=args.scenario,
        use_wind=advanced,
        min_battery_kwh=args.min_battery_kwh,
        demand_multiplier=demand_multiplier,
        solar_cf_multiplier=solar_multiplier,
    )
    print("Excel:", path)


if __name__ == "__main__":
    main()