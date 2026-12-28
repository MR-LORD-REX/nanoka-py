"""Run with python examples/lookup.py after installing nanoka-py."""

import asyncio

from nanoka import Nanoka, RamCache


async def main() -> None:
    ram = RamCache(max_entries=64)
    async with Nanoka(ram_cache=ram) as client:
        hsr = client.hsr
        versions = await hsr.get_versions()
        print("Published builds", versions.available)
        character = await hsr.fetch_character_details(1514)
        print(character.version, character.name, character.art)
        for skill in character.skills.values():
            if skill.type == "Normal":
                print(skill.name, skill.description_at(6))
                break
        jade = await hsr.fetch_item_details("Stellar Jade", versions="live")
        print(jade.name, jade.icon)

    async with Nanoka.HSR(offline=True, ram_cache=ram) as cached:
        again = await cached.fetch_character_details(character.id)
        print("Read offline", again.name, len(ram))


if __name__ == "__main__":
    asyncio.run(main())
