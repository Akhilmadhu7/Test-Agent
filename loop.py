import asyncio
import sys
import json
from dataclasses import dataclass, field
from typing import Awaitable, Callable

from agent import GOAL, AgentAuthError, run_agent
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
        print('='*15)
        print('='*15)
        print(result)
        print('='*15)
        print('='*15)
    except AgentAuthError as e:
        print(f"[auth error] {e}")
        sys.exit(1)
    # except AgentBillingError as e:
    #     print(f"[billing error] {e}")
    #     sys.exit(1)
    print(f"\nFinal: {'PASSED' if result.passed else 'FAILED'} after {result.attempts} attempt(s)")
    sys.exit(0 if result.passed else 2)



    LoopResult(
        passed=True, 
        attempts=1, 
        history=[], 
        incident={
            'root_cause_service': 'payments', 
            'first_error_time': '2026-11-29T10:03:07Z', 
            'suspected_deploy_id': 'd-42'
        }, 
        agent_message='I wrote `incident.json`. The root cause is the **payments** service, and the deploy I suspect is **d-42**.\n\n```json\n{\n  "root_cause_service": "payments",\n  "first_error_time": "2026-11-29T10:03:07Z",\n  "suspected_deploy_id": "d-42"\n}\n```\n\n**Why payments:**\n- The first error in any log is in payments at **10:03:07Z**: `NullPointerException in ChargeHandler` on `/charge`. The errors keep coming until the logs end at about 10:10.\n- api-gateway\'s first error is at 10:03:25Z, 18 seconds later. Every gateway error is `upstream paymentstimeout` on `/api/pay`, so the gateway is failing because payments is.\n- The orders service has no errors, only a few "slow response" warnings.\n\n**Why d-42:** payments had two deploys shortly before the errors started:\n- **d-42** (10:01:00Z): "refactor ChargeHandler input parsing". This changed the same component that is throwing the exception, and the errorsonly happen on `/charge`. I picked it for that reason.\n- **d-45** (10:02:00Z): "Updated webhook for handling payment rejections". This one is closer in time, but nothing in the errors points to webhooks or rejections.\n\nThis is based on whateach deploy says it changed, not on reading the code. If rolling back d-42 doesn\'t fix it, try d-45 next.\n\n**Auth errors:** none. Every file and deploy lookup succeeded, and no log line mentions an auth or permission failure, so there was nothing to raise.')