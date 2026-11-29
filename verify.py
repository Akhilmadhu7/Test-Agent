import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).parent
INCIDENT = ROOT / "workspace" / "incident.json"
EXPECTED = ROOT / "expected.json"

FIELDS = ("root_cause_service", "first_error_time", "suspected_deploy_id")
ISO_UTC = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")

HINTS = {
    "root_cause_service": (
        "root_cause_service is incorrect. Compare when errors first appear in "
        "each service, and separate the root cause from downstream effects."
    ),
    "first_error_time": (
        "first_error_time is incorrect. It should be the earliest ERROR "
        "timestamp of the root-cause service, copied exactly from its log."
    ),
    "suspected_deploy_id": (
        "suspected_deploy_id is incorrect. Check each candidate deploy's time "
        "against the first error, and whether its change relates to the error "
        "message. Use null if no deploy is a plausible cause."
    ),
}


def verify(incident_path: Path = INCIDENT, expected_path: Path = EXPECTED) -> tuple[bool, list[str]]:
    """Return (passed, feedback). Feedback is empty when passed."""
    if not incident_path.exists():
        return False, ["incident.json was not written to the workspace folder."]
    try:
        actual = json.loads(incident_path.read_text())
    except json.JSONDecodeError as e:
        return False, [f"incident.json is not valid JSON: {e}"]
    if not isinstance(actual, dict):
        return False, ["incident.json must contain a JSON object."]

    expected = json.loads(expected_path.read_text())
    feedback: list[str] = []

    for name in FIELDS:
        if name not in actual:
            feedback.append(f"Missing field: {name}")
    for name in actual:
        if name not in FIELDS:
            feedback.append(f"Unexpected field: {name} (allowed: {', '.join(FIELDS)})")

    for name in FIELDS:
        if name not in actual:
            continue
        value = actual[name]
        if name == "first_error_time" and not (isinstance(value, str) and ISO_UTC.match(value)):
            feedback.append(
                "first_error_time must be an ISO 8601 UTC string in the same "
                "format as the log timestamps (YYYY-MM-DDTHH:MM:SSZ)."
            )
        elif value != expected[name]:
            feedback.append(HINTS[name])

    return (not feedback), feedback


if __name__ == "__main__":
    ok, feedback = verify()
    if ok:
        print("PASS")
        sys.exit(0)
    print("FAIL")
    for line in feedback:
        print(f"- {line}")
    sys.exit(1)