import argparse
import json
import logging
import os
import signal
import sys
import time
from typing import Any, Dict, Optional

import paho.mqtt.client as mqtt
import requests

LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()
logging.basicConfig(
    level=LOG_LEVEL,
    format="%(asctime)s %(levelname)s %(message)s",
    stream=sys.stdout,
)
LOGGER = logging.getLogger("mqtt_ingestor")


def parse_env() -> Dict[str, Any]:
    return {
        "mqtt_host": os.getenv("MQTT_HOST", "localhost"),
        "mqtt_port": int(os.getenv("MQTT_PORT", "1883")),
        "mqtt_topic": os.getenv("MQTT_TOPIC", "farm/olive/telemetry"),
        "api_base": os.getenv("API_BASE", "http://127.0.0.1:8000"),
        "api_key": os.getenv("API_KEY"),
    }


class MQTTIngestor:
    def __init__(self, dry_run: bool = False) -> None:
        cfg = parse_env()
        self.mqtt_host: str = cfg["mqtt_host"]
        self.mqtt_port: int = cfg["mqtt_port"]
        self.topic: str = cfg["mqtt_topic"]
        self.api_base: str = cfg["api_base"].rstrip("/")
        self.api_key: Optional[str] = cfg["api_key"]
        self.dry_run = dry_run

        # Use default client init to stay compatible across paho-mqtt 1.x/2.x
        self.client = mqtt.Client()
        self.client.on_connect = self.on_connect
        self.client.on_message = self.on_message
        self.client.on_disconnect = self.on_disconnect
        self.client.reconnect_delay_set(min_delay=1, max_delay=30)

        if self.api_key:
            LOGGER.info("event=worker.init api_base=%s masked_api_key=yes", self.api_base)
        else:
            LOGGER.info("event=worker.init api_base=%s", self.api_base)

    def connect(self) -> None:
        while True:
            try:
                LOGGER.info(
                    "event=mqtt.connect host=%s port=%s topic=%s",
                    self.mqtt_host,
                    self.mqtt_port,
                    self.topic,
                )
                self.client.connect(self.mqtt_host, self.mqtt_port, keepalive=60)
                break
            except Exception as exc:  # pragma: no cover - connection retry loop
                LOGGER.error("event=mqtt.connect_failed error=%s", exc)
                time.sleep(5)

    def on_connect(
        self,
        client: mqtt.Client,
        userdata: Any,
        flags: Dict[str, Any],
        reason_code: mqtt.ReasonCodes,
        properties: Optional[mqtt.Properties],
    ) -> None:
        rc_failed = False
        try:
            rc_failed = bool(getattr(reason_code, "is_failure", False))
        except Exception:
            rc_failed = reason_code != 0
        rc_display = getattr(reason_code, "value", reason_code)
        if rc_failed:
            LOGGER.error("event=mqtt.connect status=%s", rc_display)
            return
        LOGGER.info("event=mqtt.connected rc=%s", rc_display)
        client.subscribe(self.topic, qos=0)

    def on_disconnect(
        self,
        client: mqtt.Client,
        userdata: Any,
        reason_code: mqtt.ReasonCodes,
        properties: Optional[mqtt.Properties],
    ) -> None:
        rc_display = getattr(reason_code, "value", reason_code)
        LOGGER.warning("event=mqtt.disconnected rc=%s", rc_display)

    def on_message(
        self,
        client: mqtt.Client,
        userdata: Any,
        message: mqtt.MQTTMessage,
    ) -> None:
        try:
            payload = message.payload.decode("utf-8").strip()
            data = self._parse_csv(payload)
        except Exception as exc:
            LOGGER.error("event=payload.parse_failed error=%s raw=%s", exc, message.payload)
            return

        if self.dry_run:
            LOGGER.info("event=payload.parsed json=%s", json.dumps(data))
            return

        self._post_payload(data)

    def _parse_csv(self, payload: str) -> Dict[str, Any]:
        parts = [p.strip() for p in payload.split(",")]
        if len(parts) < 9:
            raise ValueError("payload missing columns")
        timestamp, plot_id, temp_c, rh_pct, _heat, _cold, _disease, risk_score, _label = parts[:9]
        return {
            "timestamp": timestamp,
            "plot_id": plot_id,
            "temp_c": float(temp_c),
            "rh_pct": float(rh_pct),
            "risk_score": float(risk_score),
        }

    def _post_payload(self, data: Dict[str, Any]) -> None:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"

        url = f"{self.api_base}/ingest"
        retries = 5
        backoff = 1.0
        for attempt in range(1, retries + 1):
            try:
                resp = requests.post(url, json=data, headers=headers, timeout=10)
                if resp.status_code >= 500:
                    raise requests.HTTPError(f"server error {resp.status_code}")
                resp.raise_for_status()
                LOGGER.info(
                    "event=payload.forwarded status=%s plot_id=%s temp_c=%s",
                    resp.status_code,
                    data["plot_id"],
                    data["temp_c"],
                )
                return
            except requests.HTTPError as exc:
                LOGGER.warning(
                    "event=payload.retry attempt=%s status=HTTP error=%s", attempt, exc
                )
            except requests.RequestException as exc:
                LOGGER.error("event=payload.retry attempt=%s error=%s", attempt, exc)

            time.sleep(backoff)
            backoff = min(backoff * 2, 30)

        LOGGER.error("event=payload.failed plot_id=%s", data.get("plot_id"))

    def run(self) -> None:
        self.connect()
        self.client.loop_start()
        stop = False

        def handle_signal(signum: int, frame: Any) -> None:
            nonlocal stop
            LOGGER.info("event=worker.signal signal=%s", signum)
            stop = True

        for sig in (signal.SIGINT, signal.SIGTERM):
            signal.signal(sig, handle_signal)

        try:
            while not stop:
                time.sleep(1)
        finally:
            LOGGER.info("event=worker.shutdown")
            self.client.loop_stop()
            self.client.disconnect()


def main() -> None:
    parser = argparse.ArgumentParser(description="MQTT → FastAPI ingestion worker")
    parser.add_argument("--dry-run", action="store_true", help="Print payload instead of POST")
    args = parser.parse_args()

    worker = MQTTIngestor(dry_run=args.dry_run)
    worker.run()


if __name__ == "__main__":
    main()
