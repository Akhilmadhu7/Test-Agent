import json
import random
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import List, Dict


ROOT = Path(__file__).parent
WORKSPACE = ROOT / "workspace"
LOGS = WORKSPACE / "logs"
OPS = ROOT / "ops_data"

BASE = datetime(2026, 11, 29, 9, 55, 0, tzinfo=timezone.utc)
FAULT_START = datetime(2026, 11, 29, 10, 3, 7, tzinfo=timezone.utc)     # payments breaks
GATEWAY_START = datetime(2026, 11, 29, 10, 3, 25, tzinfo=timezone.utc)  # downstream effect
END = datetime(2026, 11, 29, 10, 10, 0, tzinfo=timezone.utc)
ISO = "%Y-%m-%dT%H:%M:%SZ"


def write_log(name: str, records: List[Dict]) -> None:
    records.sort(key=lambda r: r["timestamp"])
    with open(LOGS/f"{name}.log", "w") as f:
        for r in records:
            f.write(json.dumps(r)+"\n")

def noise(service: str, rng: random.Random, paths: list[str]) -> list[dict]:
    """Healthy INFO traffic plus an occasional harmless WARN."""
    out, t = [], BASE
    while t < END:
        level = "WARN" if rng.random() < 0.03 else "INFO"
        msg = "slow response" if level == "WARN" else "request ok"
        out.append({"timestamp": t.strftime(ISO), "service": service,
                    "level": level, "path": rng.choice(paths), "message": msg})
        t += timedelta(seconds=rng.randint(5, 20))
    return out

def main(seed: int = 7) -> None:
    rng = random.Random(seed)
    shutil.rmtree(WORKSPACE, ignore_errors=True)
    shutil.rmtree(OPS, ignore_errors=True)
    LOGS.mkdir(parents=True)
    OPS.mkdir(parents=True)

    payments = noise("payments", rng, ["/charge", "/refund"])
    orders = noise("orders", rng, ["/orders", "/orders/{id}"])
    gateway = noise("api-gateway", rng, ["/api/pay", "/api/orders"])

    # Real fault: payments errors begin at FAULT_START and continue.
    t = FAULT_START
    while t < END:
        payments.append({"timestamp": t.strftime(ISO), "service": "payments",
                         "level": "ERROR", "path": "/charge",
                         "message": "NullPointerException in ChargeHandler"})
        t += timedelta(seconds=rng.randint(4, 9))

    # Downstream effect: the gateway fails later, because payments is failing.
    t = GATEWAY_START
    while t < END:
        gateway.append({"timestamp": t.strftime(ISO), "service": "api-gateway",
                        "level": "ERROR", "path": "/api/pay",
                        "message": "upstream payments timeout"})
        t += timedelta(seconds=rng.randint(5, 12))

    write_log("payments", payments)
    write_log("orders", orders)
    write_log("api-gateway", gateway)

    deploys = [
        {"id": "d-17", "service": "orders", "time": "2026-11-29T09:30:00Z",
         "change": "bump logging library"},
        {"id": "d-42", "service": "payments", "time": "2026-11-29T10:01:00Z",
         "change": "refactor ChargeHandler input parsing"},
        {"id": "d-31", "service": "api-gateway", "time": "2026-11-29T09:20:00Z",
         "change": "update rate-limit config"},
    ]
    (OPS / "deploys.json").write_text(json.dumps(deploys, indent=2))

    expected = {"root_cause_service": "payments",
                "first_error_time": FAULT_START.strftime(ISO),
                "suspected_deploy_id": "d-42"}
    (ROOT / "expected.json").write_text(json.dumps(expected, indent=2))
    print("seeded:", sorted(p.name for p in LOGS.iterdir()))


if __name__ == "__main__":
    main()
        