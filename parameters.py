"""Note: Parameters missing are set to NONE right now"""

# Simulation duration setup
START_YEAR = 2029
PLANNING_YEARS = 20
HOURS_PER_STEP = 1

# Each key is a year we model hour by hour, list tells us which financial years use that year's operating results
# Example: year 5 represents five years of operation (years 3 through 7)
YEARS_REPRESENTED = {
    1: [1, 2],
    5: [3, 4, 5, 6, 7],
    10: [8, 9, 10, 11, 12],
    15: [13, 14, 15, 16, 17],
    20: [18, 19, 20],
}

# Scenarios 1, 2 and 3 use solar_cf_1, solar_cf_2 and solar_cf_3 from data.py
SCENARIO_PROBABILITY = {1: 1 / 3, 2: 1 / 3, 3: 1 / 3}

# Demand and solar panels
DEMAND_GROWTH = 0.02       # Demand increases by 2% per year
PV_DEGRADATION = 0.005     # Each panel loses 0.5% of its output per year
PANEL_POWER_KW = None      # Rated power of one panel
PANEL_COST_CAD = None      # Installed cost per panel in 2029 CAD
MAX_PANELS = None          # Maximum number that fits on the available roofs

# Battery
CHARGE_EFFICIENCY = 0.922
DISCHARGE_EFFICIENCY = 0.922
BATTERY_C_RATE = 0.25      # A 100 kWh battery can charge or discharge at up to 25 kW
BATTERY_LIFE_YEARS = 15
BATTERY_COST_CAD_PER_KWH = None  # Convert the report's 279 USD/kWh to 2029 CAD
MAX_BATTERY_KWH = None           # Largest allowed battery capacity
MAX_BATTERY_POWER_KW = None      # Inverter limit for charging and discharging

# Replace the battery at the end of its life, only if the project will continue
# With a 15-year battery and a 20-year project, this gives [15]
REPLACEMENT_YEARS = list(range(BATTERY_LIFE_YEARS, PLANNING_YEARS, BATTERY_LIFE_YEARS))

# Grid and costs
GRID_IMPORT_LIMIT_KW = None
GRID_EXPORT_LIMIT_KW = GRID_IMPORT_LIMIT_KW  # Same connection limit in the base case
GRID_EMISSIONS_KG_PER_KWH = 0.053  # Draft estimate: 53 g CO2e per kWh imported
DISCOUNT_RATE = None               # Annual real discount rate, written as a decimal
# Hourly purchase and export prices belong with the hourly inputs in data.py

# Wind and flexible demand
TURBINE_POWER_KW = 15.6
MAX_TURBINES = 5
WIND_SETUP_COST_CAD = 50000        # Paid once if any wind turbines are built
TURBINE_COST_CAD = None            # Convert about 115,000 USD per turbine to 2029 CAD
WIND_SHEAR_EXPONENT = 0.22         # Used to adjust wind speed to turbine height
COOLING_MONTHS = None              # Enter the months chosen for the cooling season
FLEXIBLE_SHARE = 0.05              # Up to 5% can move in cooling hours, 0% otherwise

# Alternative objectives can be tested with these extra cost allowances
EXTRA_BUDGET_RATES = [0, 0.05, 0.10, 0.25]


def year_weights(discount_rate):
    """Return the number of years and the cost weight for each modelled year."""
    if discount_rate is None:
        raise ValueError("Set DISCOUNT_RATE before calculating cost weights.")

    year_count = {}
    cost_weight = {}
    for model_year, years in YEARS_REPRESENTED.items():
        # For energy totals: count how many years this profile represents
        year_count[model_year] = len(years)

        # For cost: discount each financial year separately then add the weights
        cost_weight[model_year] = 0
        for year in years:
            cost_weight[model_year] += 1 / (1 + discount_rate) ** year

    return year_count, cost_weight


# A quick preview for testing purpose
if __name__ == "__main__":
    print("Modelled years:", list(YEARS_REPRESENTED))
    print("Battery replacement years:", REPLACEMENT_YEARS)