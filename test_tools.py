import asyncio

from tools import get_recent_deploys, lookup_deploys

print("plain function:", lookup_deploys("payments"))

async def main():
    ok = await get_recent_deploys.handler({"service": "payments"})
    print("tool, valid service:\n", ok["content"][0]["text"])
    bad = await get_recent_deploys.handler({"service": "paymnts"})
    print("tool, typo:", bad)

asyncio.run(main())