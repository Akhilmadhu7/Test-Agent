'''
built for claude desktop
'''

import json
from pathlib import Path

from mcp.server.mcpserver import MCPServer

DEPLOYS_FILE = Path(__file__).parent / "ops_data" / "deploys.json"

mcp = MCPServer("ops")


@mcp.tool()
def get_recent_deploys(service: str) -> str:
    """Get the deployment history for one service (id, time, change description),
    newest first. Use it to check whether a deploy happened shortly before a
    service started failing. Pass the exact service name, e.g. 'payments'."""
    deploys = json.loads(DEPLOYS_FILE.read_text())
    matches = sorted(
        (d for d in deploys if d["service"] == service),
        key=lambda d: d["time"],
        reverse=True,
    )
    if not matches:
        known = sorted({d["service"] for d in deploys})
        # Return the message (don't raise): a raised error reaches the client as a
        # generic "Error executing tool", hiding the list of valid services.
        return f"No deploys found for '{service}'. Known services: {', '.join(known)}"
    return json.dumps(matches, indent=2)


if __name__ == "__main__":
    mcp.run()  # stdio transport by default