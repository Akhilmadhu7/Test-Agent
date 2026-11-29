import asyncio
import sys
import json
from dataclasses import dataclass, field
from typing import Awaitable, Callable

from agent import GOAL, AgentAuthError, AgentBillingError, run_agent
from verify import INCIDENT, verify

AgentFn = Callable[[str], Awaitable[None]]


@dataclass
class LoopResult:
    passed: bool
    attempts: int
    history: list[list[str]] = field(default_factory=list)  # feedback per failed attempt
    incident: dict | None = None       # the structured answer
    agent_message: str | None = None   # the agent's closing prose


def read_incident() -> dict | None:
    try:
        return json.loads(INCIDENT.read_text())
    except (OSError, json.JSONDecodeError):
        return None



def build_prompt(goal: str, feedback: list[str] | None) -> str:
    if not feedback:
        return goal
    issues = "\n".join(f"- {line}" for line in feedback)
    return (
        f"{goal}\n"
        "Your previous attempt was checked and failed:\n"
        f"{issues}\n"
        "Investigate again, fix these issues, and rewrite incident.json."
    )


async def run_with_verification(
    agent_fn: AgentFn, goal: str = GOAL, max_attempts: int = 3
) -> LoopResult:
    feedback: list[str] | None = None
    history: list[list[str]] = []

    for attempt in range(1, max_attempts + 1):
        INCIDENT.unlink(missing_ok=True)  # never let a stale file from a past attempt count
        print(f"\n=== attempt {attempt}/{max_attempts} ===")
        message = await agent_fn(build_prompt(goal, feedback))  # auth/billing errors propagate

        ok, feedback = verify()
        if ok:
            print(f"[verifier] PASS on attempt {attempt}")
            return LoopResult(True, attempt, history, read_incident(), message)
        print("[verifier] FAIL")
        for line in feedback:
            print(f"  - {line}")
        history.append(feedback)

    # Gave up: return the last attempt as UNVERIFIED, so a human can look at it.
    return LoopResult(False, max_attempts, history, read_incident(), message)


if __name__ == "__main__":
    try:
        result = asyncio.run(run_with_verification(run_agent))
    except AgentAuthError as e:
        print(f"[auth error] {e}")
        sys.exit(1)
    except AgentBillingError as e:
        print(f"[billing error] {e}")
        sys.exit(1)
    print(f"\nFinal: {'PASSED' if result.passed else 'FAILED'} after {result.attempts} attempt(s)")
    sys.exit(0 if result.passed else 2)