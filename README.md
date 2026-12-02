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
| `export_results.py` | Writes the results for each case to Excel file |

## Setup

Open the project folder in VS Code and run this command in the terminal:

```bash
python -m pip install pandas gurobipy openpyxl
```

Makes ure `model_inputs_hourly.csv` is in the `Excel_data` folder. This CSV contains all hourly inputs needed to run the model.

## Run the model

For a quick check, run:

```bash
python run_simulation.py
```

This uses the first 24 hours of data, one modelled year, and all three solar scenarios. Look for `One-day check passed` in the terminal. Use this run to check the setup before running the full model.

Note that full run requires a Gurobi license that supports the model size.

For the full 20-year cost model:

| Objective | What the solver minimizes |
|---|---|
| O1 | Total present cost (CAD) |
| O2 | Expected total electricity bought from the grid (kWh) |
| O3 | Maximum hourly power bought from the grid (kW) |

**Baseline** uses solar PV and battery storage with wind and demand flexibility disabled. The three commands run O1, O2 and O3 respectively.

```bash
python run_simulation.py --full --model baseline --objective O1
python run_simulation.py --full --model baseline --objective O2
python run_simulation.py --full --model baseline --objective O3
```

**Advanced** enables wind and demand flexibility. The first command is equivalent to `python run_simulation.py --full`.

```bash
python run_simulation.py --full --model advanced --objective O1
python run_simulation.py --full --model advanced --objective O2
python run_simulation.py --full --model advanced --objective O3
```

### Run the stress cases

Use the advanced model and compare the same objective across cases. Each command reoptimizes equipment sizing and hourly operation. The default scenario is `normal`.

| Case | Change to hourly inputs |
|---|---|
| `normal` | Uses the original data |
| `high-demand` | Increases every hourly demand value by 10% |
| `low-solar` | Multiplies the hourly solar capacity factors in all three solar scenarios by 0.80 |

```bash
python run_simulation.py --full --model advanced --objective O1 --scenario normal
python run_simulation.py --full --model advanced --objective O1 --scenario high-demand
python run_simulation.py --full --model advanced --objective O1 --scenario low-solar
```

Replace `O1` with `O2` or `O3` to repeat the comparison for grid energy or peak grid power.

### Minimum battery capacity case

The default minimum is 0 kWh while model can choose any battery capacity. For example to require at least 100 kWh in the advanced O1 normal case, run:

```bash
python run_simulation.py --full --model advanced --objective O1 --min-battery-kwh 100
```

Replace `100` with the desired minimum in kWh, up to `MAX_BATTERY_KWH` in `parameters.py`. 

#### Command help
To see all command options, run:

```bash
python run_simulation.py --help
```
