#!/usr/bin/env python3
import time
import random
from math import isfinite

from influxdb_client import InfluxDBClient, Point, WriteOptions

# ======== CONFIGURE THESE ========

INFLUX_URL = "http://localhost:8086"
INFLUX_TOKEN = "qs80Sx4k0-x0t4KQ_Xn2N_Ivn1sIBRqWcgM7tCsaWwpE_UYienBzH6DL2ipbayWkPuMid2SLs0rNcT7L4dXBzw=="
INFLUX_ORG = "rocketproject"
INFLUX_BUCKET = "rocket_prometheus_static"

# Gaussian parameters for each sensor: (name, type, mean, std_dev)
PT_SENSORS = [
    ("PT0 - Fuel Tank", "PT", 300.0, 20.0),
    ("PT1 - Ox Tank", "PT", 450.0, 25.0),
    ("PT2 - Throttle Cavity", "PT", 200.0, 15.0),
    ("PT3 - Low Press", "PT", 50.0, 10.0),
    ("PT4 - Unused", "PT", 0.0, 5.0),
    ("PT5 - Ox Manifold", "PT", 600.0, 30.0),
    ("PT6 - Fuel Manifold", "PT", 550.0, 25.0),
    ("PT7 - Pneumatics", "PT", 120.0, 10.0),
    ("PT8 - High Press", "PT", 3000.0, 150.0),
    ("PT9 - CC", "PT", 800.0, 40.0),
]

THRUST_MEAN = 500.0  # lb
THRUST_STD = 40.0  # lb

WRITE_INTERVAL_SEC = 1.0  # time between updates

# ======== DO NOT EDIT BELOW UNLESS YOU KNOW WHAT YOU'RE DOING ========


def main():
    client = InfluxDBClient(url=INFLUX_URL, token=INFLUX_TOKEN, org=INFLUX_ORG)
    write_api = client.write_api(
        write_options=WriteOptions(batch_size=100, flush_interval=1000)
    )

    print("Starting Gaussian writer. Press Ctrl+C to stop.")
    try:
        while True:
            points = []

            # Pressure transducers
            for name, sensor_type, mean, sigma in PT_SENSORS:
                val = random.gauss(mean, sigma)
                if not isfinite(val):
                    continue

                p = (
                    Point("telemetry")
                    .tag("sensor", name)
                    .tag("type", sensor_type)  # "PT"
                    .field("psi", float(val))
                )
                points.append(p)

            # Thrust load cell
            thrust_val = random.gauss(THRUST_MEAN, THRUST_STD)
            if isfinite(thrust_val):
                p_thrust = (
                    Point("telemetry")
                    .tag("sensor", "Thrust")
                    .tag("type", "LC")
                    .field("lbs", float(thrust_val))
                )
                points.append(p_thrust)

            if points:
                write_api.write(bucket=INFLUX_BUCKET, org=INFLUX_ORG, record=points)

            time.sleep(WRITE_INTERVAL_SEC)

    except KeyboardInterrupt:
        print("\nStopped Gaussian writer.")
    finally:
        write_api.flush()
        client.close()


if __name__ == "__main__":
    main()
