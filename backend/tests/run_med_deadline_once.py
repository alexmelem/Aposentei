# Helper (iter 70): runs the deadline loop step once, so tests don't wait 5 min for _reminder_loop
import asyncio
import sys

sys.path.insert(0, "/app/backend")
import server  # noqa: E402


async def main():
    await server._med_deadline_once()
    await asyncio.sleep(3)  # let background admin notice finish
    print("med_deadline_once ok")

asyncio.run(main())
