from pathlib import Path
import pandas as pd


DATA_DIR = Path(__file__).parent / "Excel_data"

def load_data():
    """Read one year of prepared hourly inputs for the microgrid model"""
    hourly_data = pd.read_csv(DATA_DIR / "model_inputs_hourly.csv")

    # t runs from 1 (Oct 1, hour 1) to 8760 (Sep 30, hour 24）
    # Keep this order because the battery carries energy into the next hour
    if hourly_data["t"].tolist() != list(range(1, 8761)):
        raise ValueError("Expected t = 1 to 8760 in order")

    # Solar and wind capacity factors are already fractions
    # Use the capped export price when calculating revenue from electricity sales
    hourly_data = hourly_data.rename(columns={
        "CF_PV1": "solar_cf_1",
        "CF_PV2": "solar_cf_2",
        "CF_PV3": "solar_cf_3",
        "import_price_per_kWh": "buy_price",
        "export_price_capped_per_kWh": "sell_price",
    })

    # Keep the CSV's Month and Day so hour 24 belongs to the day it ends
    # All three solar scenarios share the same hourly wind data
    columns = ["t", "Month", "Day", "Hour", "demand_kW", "solar_cf_1",
               "solar_cf_2", "solar_cf_3", "CF_wind", "buy_price", "sell_price"]
    hourly_data = hourly_data[columns]
    if hourly_data.isna().any().any():
        raise ValueError("An hourly model input is missing.")
    return hourly_data


# Run this file directly to preview the data for testing purpose
if __name__ == "__main__":
    hourly_data = load_data()
    print("Matched hours:", len(hourly_data))
    print(hourly_data.head())