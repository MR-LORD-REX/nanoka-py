"""Compare a character in any two available builds."""

import asyncio
import sys

from nanoka import HSRClient, compare_text


async def main() -> None:
    client = HSRClient()
    try:
        before, after = sys.argv[1:3] if len(sys.argv) == 3 else ("live", "beta")
        pair = await client.fetch_character_details(1514, (before, after))
        print(pair.versions, len(pair.changes), "changes")
        for key, edits in pair.sections.items():
            print(key, len(edits))
        if pair.before and pair.after:
            for key, skill in pair.after.skills.items():
                old_skill = pair.before.skills.get(key)
                if old_skill is None:
                    continue
                level = 6 if skill.type == "Normal" else 10
                old = old_skill.description_at(level)
                new = skill.description_at(level)
                if old and new and old != new:
                    print(skill.name, "level", level)
                    for span in compare_text(old, new):
                        if span.kind != "unchanged":
                            print(span.kind, repr(span.text))
                    break
    finally:
        await client.close()


if __name__ == "__main__":
    asyncio.run(main())
