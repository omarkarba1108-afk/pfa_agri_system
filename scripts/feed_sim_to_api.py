#!/usr/bin/env python
import argparse, time, requests, importlib.util, sys

def import_simulator(sim_path):
    spec = importlib.util.spec_from_file_location("olive_simulator", sim_path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["olive_simulator"] = mod
    spec.loader.exec_module(mod)
    return mod

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--api", default="http://127.0.0.1:8000", help="FastAPI base URL")
    ap.add_argument("--steps", type=int, default=300)
    ap.add_argument("--step-sec", type=float, default=0.5)
    ap.add_argument("--sim-path", default="olive_simulator.py", help="Path to olive_simulator.py")
    args = ap.parse_args()

    sim = import_simulator(args.sim_path)

    for i in range(args.steps):
        row = sim.generate_point(i)
        payload = {
            "timestamp": row["timestamp"],
            "plot_id": row["plot_id"],
            "temp_c": row["temp_c"],
            "rh_pct": row["rh_pct"],
            "risk_score": row["risk_score"]
        }
        try:
            r = requests.post(f"{args.api}/ingest", json=payload, timeout=5)
            r.raise_for_status()
            data = r.json()
            print(f"[{i:04d}] posted: T={data['temp_c']}°C RH={data['rh_pct']}% risk={data['risk_score']} anomaly={data['anomaly']}")
        except Exception as e:
            print(f"ERROR posting step {i}: {e}")
        time.sleep(args.step_sec)

if __name__ == "__main__":
    main()