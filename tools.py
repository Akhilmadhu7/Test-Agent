import json
from pathlib import Path

from claude_agent_sdk import create_sdk_mcp_server, tool

DEPLOYS_FILE = Path(__file__).parent / "ops_data" / "deploys.json"


def lookup_deploys(service: str) -> list[dict]:
    """Return deploys for one service, newest first."""
    deploys = json.loads(DEPLOYS_FILE.read_text())
    matches = [d for d in deploys if d["service"] == service]
    return sorted(matches, key=lambda d: d["time"], reverse=True)

print(lookup_deploys("payments"))

@tool(
    "get_recent_deploys",
    "Get the deployment history for one service (id, time, change description), "
    "newest first. Use it to check whether a deploy happened shortly before a "
    "service started failing. Pass the exact service name, e.g. 'payments'.",
    {"service": str},
)
async def get_recent_deploys(args: dict) -> dict:
    service = args["service"]
    deploys = lookup_deploys(service)
    if not deploys:
        known = sorted({d["service"] for d in json.loads(DEPLOYS_FILE.read_text())})
        text = f"No deploys found for '{service}'. Known services: {', '.join(known)}"
        return {"content": [{"type": "text", "text": text}], "is_error": True}
    return {"content": [{"type": "text", "text": json.dumps(deploys, indent=2)}]}


ops_server = create_sdk_mcp_server(
    name="ops", version="1.0.0", tools=[get_recent_deploys]
)