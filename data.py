from pathlib import Path
import pandas as pd
from pathlib import Path


DATA_DIR = Path(__file__).parent / "Excel_data"

def load_data():
    """Return one table with hourly campus demand and three solar scenarios."""
    # Keep both Excel files in the same folder as this Python file
    folder = Path(__file__).parent

    # Step one read campus demand, row 1 is a title. Row 2 contains the column names (header=1 in pandas
    demand = pd.read_excel(
        DATA_DIR / "DemandProfile_UW.xlsx",
        sheet_name="hourly data",
        header=1,
        usecols=["DATE", "TIME", "kW"],
    )

    # Solar data has no calendar year so we match the month & day and hour
    demand["Month"] = demand["DATE"].dt.month
    demand["Day"] = demand["DATE"].dt.day

    # The times label the END of each hour, 01:00 means hour 1
    # Excel reads midnight as hour 0. In this sheet it ends the same day's hour 24
    demand["Hour"] = [time.hour for time in demand["TIME"]]
    demand["Hour"] = demand["Hour"].replace(0, 24)
    demand = demand.rename(columns={"kW": "demand_kW"})
    keys = ["Month", "Day", "Hour"]
    demand = demand[keys + ["demand_kW"]]

    # Step two read the three solar scenarios. Each column is a different weather year
    solar = pd.read_excel(DATA_DIR / "Solar_PV_data.xlsx", sheet_name="PV Capacity Factors")
    solar = solar.rename(columns={
        "Year 1 capacity factor (%)": "solar_cf_1",
        "Year 2 capacity factor (%)": "solar_cf_2",
        "Year 3 capacity factor (%)": "solar_cf_3",
    })
    solar_columns = ["solar_cf_1", "solar_cf_2", "solar_cf_3"]

    # Our assumption: a blank solar reading gives zero generation in that scenario
    # Divide by 100 because the model uses fractions (example: 35% becomes 0.35
    for column in solar_columns:
        solar[column] = solar[column].fillna(0) / 100

    # Step three match the two tables. For example, Oct 1 hour 1 matches Oct 1 hour 1
    # "inner" keeps matching hours. "one_to_one" checks for duplicate hour keys
    hourly_data = demand.merge(solar[keys + solar_columns], on=keys,
                               how="inner", validate="one_to_one")

    # A non-leap year must have 8760 matched hours each with a demand reading
    if len(hourly_data) != 8760:
        raise ValueError("Expected 8,760 matching hours. Check the dates and hours.")
    if hourly_data["demand_kW"].isna().any():
        raise ValueError("The hourly demand sheet contains a missing kW value.")

    # Put Jan 1 hour 1 first and Dec 31 hour 24 last for the model
    hourly_data = hourly_data.sort_values(keys).reset_index(drop=True)
    return hourly_data


# Run this file directly to preview the data for testing purpose
if __name__ == "__main__":
    hourly_data = load_data()
    print("Matched hours:", len(hourly_data))
    print(hourly_data.head())