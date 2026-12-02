
# Simulation duration setup
START_YEAR = 2029
PLANNING_YEARS = 20
HOURS_PER_STEP = 1

# Each key is a year we model hour by hour, list tells us which financial years use that year's operating results
# Example: year 5 represents five years of operation years 3 through 7
YEARS_REPRESENTED = {
    1: [1, 2],
    5: [3, 4, 5, 6, 7],
    10: [8, 9, 10, 11, 12],
    15: [13, 14, 15, 16, 17],
    20: [18, 19, 20],
}

# solar_cf_1, solar_cf_2 and solar_cf_3
SCENARIO_PROBABILITY = {1: 1 / 3, 2: 1 / 3, 3: 1 / 3}

# Campus demand and solar panels
DEMAND_GROWTH = 0.02       # Demand grows by 2% each year
PV_DEGRADATION = 0.005     # Panel output falls by 0.5% each year
PANEL_POWER_KW = 0.4       # Rated power of one panel (kW)
PANEL_COST_CAD = 864       # Cost to buy and install one panel (CAD)
PANEL_LIFE_YEARS = 30      # Solar Panel lifetime
MAX_PANELS = 16000         # Maximum number of panels that can be installed

# Battery
CHARGE_EFFICIENCY = 0.922
DISCHARGE_EFFICIENCY = 0.922
BATTERY_C_RATE = 0.25            # A 100 kWh battery can charge or discharge at up to 25 kW
BATTERY_LIFE_YEARS = 15
BATTERY_COST_CAD_PER_KWH = 399   # Cost per kWh of installed or replacement capacity
MAX_BATTERY_KWH = 20000          # Maximum stored energy: 20 MWh
MAX_BATTERY_POWER_KW = 5000      # Maximum charging or discharging power: 5 MW

# Replace the battery when its life ends and the project still has years left
# With a 15-year battery and a 20-year project, this gives [15]
REPLACEMENT_YEARS = list(range(BATTERY_LIFE_YEARS, PLANNING_YEARS, BATTERY_LIFE_YEARS))

# Grid and finance
GRID_IMPORT_LIMIT_KW = 25000               # Maximum power bought from the grid: 25 MW
GRID_EXPORT_LIMIT_KW = GRID_IMPORT_LIMIT_KW # Same connection limit for exports
GRID_EMISSIONS_KG_PER_KWH = 0.074          # 74 g CO2e per kWh imported
DISCOUNT_RATE = 0.07                       # Annual real discount rate: 7%
# Hourly buy and sell prices come from data.py, in CAD/kWh

# Wind turbines (excel data provides CF_wind for each hour
TURBINE_POWER_KW = 15.6       # Rated power of one turbine
TURBINE_COST_CAD = 164400     # Cost to buy and install one turbine
TURBINE_LIFE_YEARS = 20       # Service life for salvage value
MAX_TURBINES = 5

# Demand flexibility
FLEXIBLE_SHARE = 0.05         # Up to 5% of any hour's demand can move within the same day

# Extra budget allowed when minimizing total grid energy or peak grid power
# EXTRA_BUDGET_RATES = [0, 0.05, 0.10, 0.25]

# Advanced-model stress cases (apply one multiplier per run)
HIGH_DEMAND_MULTIPLIER = 1.10
LOW_SOLAR_CF_MULTIPLIER = 0.80

def salvage_per_unit(unit_cost, life_years, installation_year):
    """Present value of the unused service life at the end of the project."""
    age = PLANNING_YEARS - installation_year
    if life_years <= 0 or not 0 <= installation_year <= PLANNING_YEARS:
        raise ValueError("Check equipment life and installation year")
    remaining_fraction = max(0, life_years - age) / life_years
    return unit_cost * remaining_fraction / (1 + DISCOUNT_RATE) ** PLANNING_YEARS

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