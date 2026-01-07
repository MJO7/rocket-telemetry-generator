#!/usr/bin/env python3
"""
Replay real Ares hotfire data into Influx at ~10 Hz, starting "now".

- Reads HC4_4_21_Fire2_Pressure.xlsx (400 Hz) and downsamples to 10 Hz
- Reads HC4_4_21_Fire2_Thrust (1).xlsx (80 Hz) and downsamples to 10 Hz
- Maps columns to your PT0–PT9 and Thrust sensors
- Writes points into bucket 'rocket_prometheus_static' with measurement 'telemetry'
- Tags:
    sensor = "PT0 - Fuel Tank", ..., "PT9 - CC", "Thrust"
    type   = "PT" or "LC"
- Fields:
    psi (for PTs)
    lbs (for LC)

Run this while your Grafana dashboard is open with refresh ON and time range "Last 15 minutes".
"""

import time
import math
import pandas as pd
from influxdb_client import InfluxDBClient, Point, WriteOptions

# ========= CONFIGURE THESE VALUES =========

INFLUX_URL = "http://localhost:8086"
INFLUX_TOKEN = "qs80Sx4k0-x0t4KQ_Xn2N_Ivn1sIBRqWcgM7tCsaWwpE_UYienBzH6DL2ipbayWkPuMid2SLs0rNcT7L4dXBzw=="
INFLUX_ORG = "rocketproject"
INFLUX_BUCKET = "rocket_prometheus_static"

PRESSURE_FILE = "HC4_4_21_Fire2_Pressure.xlsx"
THRUST_FILE = "HC4_4_21_Fire2_Thrust (1).xlsx"

# Downsample factors: original ~400 Hz & ~80 Hz → target ~10 Hz
PRESSURE_DECIMATION = 40  # 400 / 10
THRUST_DECIMATION = 8  # 80 / 10

TARGET_HZ = 10.0  # write rate
WRITE_INTERVAL_SEC = 1.0 / TARGET_HZ

# ========= END CONFIG =========


def load_and_downsample_pressure(path: str, decimation: int) -> pd.DataFrame:
    """
    Load the pressure Excel and take every Nth row to approximate 10 Hz.
    Keeps only the columns we care about.
    """
    df = pd.read_excel(path)

    # Expect columns: Time, Fuel Tank, Ox Tank, Throttle Cavity, Low Press,
    #                 Nothing, Ox Manifold, Fuel Manifold, Pneumatics, High Press, CC
    required_cols = [
        "Time",
        "Fuel Tank",
        "Ox Tank",
        "Throttle Cavity",
        "Low Press",
        "Nothing",
        "Ox Manifold",
        "Fuel Manifold",
        "Pneumatics",
        "High Press",
        "CC",
    ]
    missing = [c for c in required_cols if c not in df.columns]
    if missing:
        raise ValueError(f"Pressure file is missing columns: {missing}")

    # Decimate: take every Nth row
    ds = df.iloc[::decimation].reset_index(drop=True)

    return ds


def load_and_downsample_thrust(path: str, decimation: int) -> pd.DataFrame:
    """
    Load the thrust Excel and take every Nth row to approximate 10 Hz.

    The sample you showed had no proper header, so we read with header=None and assign names.
    """
    # Two columns: Time (ms), Thrust (lbs)
    df = pd.read_excel(path, header=None, names=["Time", "Thrust_lbs"])

    ds = df.iloc[::decimation].reset_index(drop=True)

    return ds


def main():
    # Load and downsample data
    pressure = load_and_downsample_pressure(PRESSURE_FILE, PRESSURE_DECIMATION)
    thrust = load_and_downsample_thrust(THRUST_FILE, THRUST_DECIMATION)

    n_pressure = len(pressure)
    n_thrust = len(thrust)
    n_steps = max(n_pressure, n_thrust)

    print(f"Loaded {n_pressure} pressure samples (decimated to ~10 Hz).")
    print(f"Loaded {n_thrust} thrust samples   (decimated to ~10 Hz).")
    print(
        f"Replay steps: {n_steps} (at {TARGET_HZ} Hz this is ~{n_steps / TARGET_HZ:.1f} seconds)."
    )

    # Set up Influx client
    client = InfluxDBClient(url=INFLUX_URL, token=INFLUX_TOKEN, org=INFLUX_ORG)
    write_api = client.write_api(
        write_options=WriteOptions(batch_size=1000, flush_interval=1000)
    )

    # Mapping from pressure DataFrame columns to your PT sensor tag names
    pt_mapping = [
        ("Fuel Tank", "PT0 - Fuel Tank"),
        ("Ox Tank", "PT1 - Ox Tank"),
        ("Throttle Cavity", "PT2 - Throttle Cavity"),
        ("Low Press", "PT3 - Low Press"),
        ("Nothing", "PT4 - Unused"),
        ("Ox Manifold", "PT5 - Ox Manifold"),
        ("Fuel Manifold", "PT6 - Fuel Manifold"),
        ("Pneumatics", "PT7 - Pneumatics"),
        ("High Press", "PT8 - High Press"),
        ("CC", "PT9 - CC"),
    ]

    print("Starting Ares replay at ~10 Hz. Press Ctrl+C to stop.")
    start_time = time.time()

    try:
        for idx in range(n_steps):
            loop_start = time.time()
            points = []

            # ---- Pressure points for this step ----
            if idx < n_pressure:
                row = pressure.iloc[idx]
                for col_name, sensor_name in pt_mapping:
                    val = float(row[col_name])
                    p = (
                        Point("telemetry")
                        .tag("sensor", sensor_name)
                        .tag("type", "PT")
                        .field("psi", val)
                    )
                    points.append(p)

            # ---- Thrust point for this step ----
            if idx < n_thrust:
                thrust_val = float(thrust.iloc[idx]["Thrust_lbs"])
                p_thrust = (
                    Point("telemetry")
                    .tag("sensor", "Thrust")
                    .tag("type", "LC")
                    .field("lbs", thrust_val)
                )
                points.append(p_thrust)

            # Write this "frame" of data with current timestamps
            if points:
                write_api.write(bucket=INFLUX_BUCKET, org=INFLUX_ORG, record=points)

            # Maintain approx 10 Hz
            elapsed = time.time() - loop_start
            sleep_time = WRITE_INTERVAL_SEC - elapsed
            if sleep_time > 0:
                time.sleep(sleep_time)

        total_elapsed = time.time() - start_time
        print(f"Replay finished in {total_elapsed:.1f} seconds.")

    except KeyboardInterrupt:
        print("\nReplay interrupted by user.")

    finally:
        write_api.flush()
        client.close()
        print("Influx client closed.")


if __name__ == "__main__":
    main()
