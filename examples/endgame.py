"""Inspect the current endgame schedules, including unreleased Odyssey data."""

import asyncio

from nanoka import Nanoka


async def main() -> None:
    async with Nanoka.HSR() as hsr:
        print("Forgotten Hall", await hsr.list_forgottenhall())
        print("Apocalyptic Shadow", await hsr.list_apocalyptic_shadow())
        print("Anomaly Arbitration", await hsr.list_anomaly())
        ids = await hsr.list_odyssey()
        print("Odyssey", ids)
        if ids.all:
            season = await hsr.fetch_odyssey(ids.all[-1])
            for difficulty in season.difficulty:
                print(difficulty.name, difficulty.avatar_count, len(difficulty.level))


if __name__ == "__main__":
    asyncio.run(main())
