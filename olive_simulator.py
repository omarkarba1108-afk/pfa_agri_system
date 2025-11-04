
# Olive field simulator: temperature & humidity
# Usage:
#   python olive_simulator.py --mode csv --outfile data/olive_stream.csv
#   python olive_simulator.py --mode mqtt --broker localhost --topic farm/olive/telemetry
import argparse, time, random, math, csv, sys
from datetime import datetime
try:
    import paho.mqtt.client as mqtt
except Exception:
    mqtt = None

def diurnal_temp(min_t=12.0, max_t=30.0, hour=None):
    if hour is None:
        hour = datetime.now().hour + datetime.now().minute/60.0
    amp = (max_t - min_t)/2.0
    mean = (max_t + min_t)/2.0
    return mean + amp * math.sin(((hour-6)/24.0)*2*math.pi)

def generate_point(tick, seed=None):
    rnd = random.Random(seed+tick if seed is not None else None)
    hour = (tick % (24*12)) / 12.0  # assuming step=5min
    base_t = diurnal_temp(hour=hour)
    temp = base_t + rnd.gauss(0, 1.2)
    if tick in range(800, 824) or tick in range(1500, 1524) or tick in range(2000, 2024):
        temp += 7
    if tick in range(350, 362):
        temp -= 6
    rh = 75 - 0.8*(temp-21) + rnd.gauss(0, 3.0)
    rh = max(25, min(100, rh))
    if tick in range(120, 156) or tick in range(2600, 2636):
        rh = min(100, rh + 15)
    heat_stress = 1 if temp >= 35 else 0
    cold_stress = 1 if temp <= -2 else 0
    disease_risk = 1 if (rh >= 85 and 15 <= temp <= 26) else 0
    risk_score = min(1.0, 0.6*heat_stress + 0.3*disease_risk + 0.2*cold_stress)
    anomaly = 1 if (heat_stress or cold_stress or disease_risk) else 0
    return {
        "timestamp": datetime.utcnow().isoformat(),
        "plot_id": "OLIVE_PLOT_A",
        "temp_c": round(temp, 2),
        "rh_pct": round(rh, 1),
        "heat_stress": heat_stress,
        "cold_stress": cold_stress,
        "disease_risk": disease_risk,
        "risk_score": round(risk_score, 2),
        "label_anomaly": anomaly
    }

def run_csv(outfile, step_sec=1.0, steps=120):
    fieldnames = ["timestamp","plot_id","temp_c","rh_pct","heat_stress","cold_stress","disease_risk","risk_score","label_anomaly"]
    with open(outfile, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        for i in range(steps):
            row = generate_point(i)
            w.writerow(row)
            time.sleep(step_sec)

def run_mqtt(broker, topic, step_sec=1.0, steps=120):
    if mqtt is None:
        print("paho-mqtt not installed. Use --mode csv instead.", file=sys.stderr)
        sys.exit(1)
    client = mqtt.Client()
    client.connect(broker)
    client.loop_start()
    try:
        for i in range(steps):
            row = generate_point(i)
            payload = ",".join([str(row[k]) for k in ["timestamp","plot_id","temp_c","rh_pct","heat_stress","cold_stress","disease_risk","risk_score","label_anomaly"]])
            client.publish(topic, payload, qos=0, retain=False)
            time.sleep(step_sec)
    finally:
        client.loop_stop()
        client.disconnect()

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["csv","mqtt"], default="csv")
    ap.add_argument("--outfile", default="data/olive_stream.csv")
    ap.add_argument("--broker", default="localhost")
    ap.add_argument("--topic", default="farm/olive/telemetry")
    ap.add_argument("--step-sec", type=float, default=0.5)
    ap.add_argument("--steps", type=int, default=300)
    args = ap.parse_args()
    if args.mode == "csv":
        run_csv(args.outfile, step_sec=args.step_sec, steps=args.steps)
    else:
        run_mqtt(args.broker, args.topic, step_sec=args.step_sec, steps=args.steps)

