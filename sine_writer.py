#!/usr/bin/env python3
import time
import math
from influxdb_client import InfluxDBClient, Point, WriteOptions

# ======== CONFIGURE THESE ========

INFLUX_URL = "http://localhost:8086"
INFLUX_TOKEN = "qs80Sx4k0-x0t4KQ_Xn2N_Ivn1sIBRqWcgM7tCsaWwpE_UYienBzH6DL2ipbayWkPuMid2SLs0rNcT7L4dXBzw=="
INFLUX_ORG = "rocketproject"
INFLUX_BUCKET = "rocket_prometheus_static"

# For each PT: (name, type, baseline, amplitude, period_seconds)
PT_SENSORS = [
    ("PT0 - Fuel Tank", "PT", 300.0, 40.0, 30.0),
    ("PT1 - Ox Tank", "PT", 450.0, 50.0, 35.0),
    ("PT2 - Throttle Cavity", "PT", 200.0, 30.0, 20.0),
    ("PT3 - Low Press", "PT", 50.0, 15.0, 25.0),
    ("PT4 - Unused", "PT", 0.0, 10.0, 15.0),
    ("PT5 - Ox Manifold", "PT", 600.0, 60.0, 40.0),
    ("PT6 - Fuel Manifold", "PT", 550.0, 50.0, 28.0),
    ("PT7 - Pneumatics", "PT", 120.0, 20.0, 22.0),
    ("PT8 - High Press", "PT", 3000.0, 300.0, 60.0),
    ("PT9 - CC", "PT", 800.0, 70.0, 32.0),
]

# Thrust: (baseline, amplitude, period_seconds)
THRUST_BASELINE = 500.0
THRUST_AMPLITUDE = 150.0
THRUST_PERIOD = 40.0

WRITE_INTERVAL_SEC = 1.0

# ======== DO NOT EDIT BELOW UNLESS YOU KNOW WHAT YOU'RE DOING ========


def main():
    client = InfluxDBClient(url=INFLUX_URL, token=INFLUX_TOKEN, org=INFLUX_ORG)
    write_api = client.write_api(
        write_options=WriteOptions(batch_size=100, flush_interval=1000)
    )

    t0 = time.time()
    print("Starting sinusoidal writer. Press Ctrl+C to stop.")

    try:
        while True:
            now = time.time()
            t = now - t0

            points = []

            # PTs as sinusoids
            for name, sensor_type, base, amp, period in PT_SENSORS:
                phase = 2.0 * math.pi * (t % period) / period
                val = base + amp * math.sin(phase)

                p = (
                    Point("telemetry")
                    .tag("sensor", name)
                    .tag("type", sensor_type)
                    .field("psi", float(val))
                )
                points.append(p)

            # Thrust as sinusoid
            thrust_phase = 2.0 * math.pi * (t % THRUST_PERIOD) / THRUST_PERIOD
            thrust_val = THRUST_BASELINE + THRUST_AMPLITUDE * math.sin(thrust_phase)

            p_thrust = (
                Point("telemetry")
                .tag("sensor", "Thrust")
                .tag("type", "LC")
                .field("lbs", float(thrust_val))
            )
            points.append(p_thrust)

            write_api.write(bucket=INFLUX_BUCKET, org=INFLUX_ORG, record=points)

            time.sleep(WRITE_INTERVAL_SEC)

    except KeyboardInterrupt:
        print("\nStopped sinusoidal writer.")
    finally:
        write_api.flush()
        client.close()


if __name__ == "__main__":
    main()
