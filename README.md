# MSE-332-GProject-Microgrid

# MSE 332 – University of Waterloo Microgrid Model

This project uses Python and Gurobi to plan a campus microgrid over a 20-year period starting in 2029. The model chooses how many solar panels and wind turbines to install, how much battery storage to build to meet campus demand each hour.

The full run minimizes total discounted cost with wind and demand flexibility enabled. It uses five modelled operating years and three solar scenarios given by professor which same equipment and condition.

## Project files

| File | Purpose |
|---|---|
| `Excel_data/model_inputs_hourly.csv` | Contains 8760 hours of hourly data |
| `data.py` | Reads the hourly CSV and prepares the columns used by the model |
| `parameters.py` | Stores constant model inputs |
| `model.py` | Defines decision variables, constraints and objective functions |
| `run_simulation.py` | Run the simulatio with command and prints out the results |

## Setup

Open the project folder in VS Code and run this command in the terminal:

```bash
python -m pip install pandas gurobipy
```

Makes ure `model_inputs_hourly.csv` is in the `Excel_data` folder. This CSV contains all hourly inputs needed to run the model.

## Run the model

For a quick check, run:

```bash
python run_simulation.py
```

This uses the first 24 hours of data, one modelled year, and all three solar scenarios. Look for `One-day check passed` in the terminal. Use this run to check the setup before running the full model.

For the full 20-year cost model, run:

```bash
python run_simulation.py --full
```

The terminal reports the total present cost in CAD, number of solar panels, battery capacity in kWh, number of wind turbines, and solver time in seconds.
