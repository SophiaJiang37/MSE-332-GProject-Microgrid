import sys
import gurobipy as gp
from gurobipy import GRB

import parameters as p
from data import load_data
from model import build_model


def main():
    """Run a one-day check by default or use --full for the report horizon"""
    full_run = sys.argv[1:] == ["--full"]
    if sys.argv[1:] and not full_run:
        raise SystemExit("Use python run_simulation.py or python run_simulation.py --full")

    hourly_data = load_data()
    if full_run:
        print("Full cost model with wind and demand flexibility")
    else:
        # Use one complete day so demand can still shift within that day
        # Keep all three solar scenarios and model only year one for this check
        hourly_data = hourly_data.iloc[:24]
        p.YEARS_REPRESENTED = {1: [1]}
        print("One-day check with all three solar scenarios")

    # Build and solve the minimum cost model
    model, results = build_model(
        hourly_data, objective="cost", use_wind=True, use_flex=True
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

    if full_run:
        print(f"Total present cost: CAD {model.ObjVal:,.2f}")
    print(f"Panels: {results['panels'].X:.0f}")
    print(f"Battery: {results['battery'].X:,.1f} kWh")
    print(f"Turbines: {results['turbines'].X:.0f}")
    print(f"Solve time: {model.Runtime:.2f} seconds")
    if model.Status == GRB.OPTIMAL:
        print("Full run solved" if full_run else "One-day check passed")


if __name__ == "__main__":
    main()