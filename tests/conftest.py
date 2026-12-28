"""Small local CDN with all supported Nanoka document shapes."""

from __future__ import annotations

import asyncio
from collections import Counter, defaultdict
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

import pytest
from aiohttp import web
from aiohttp.test_utils import TestServer

from nanoka import HSRClient

LIVE = "4.8"
BETA = "4.8.10+15"
VERSIONS = [LIVE, "4.8.9", "4.8.10+5", BETA]
LANGUAGES = ["en", "ja", "ko", "zh"]


class CDN:
    def __init__(self, cache: Path) -> None:
        self.cache = cache
        self.base_url = ""
        self.calls: Counter[str] = Counter()
        self.conditional: Counter[str] = Counter()
        self.active = self.maximum = 0
        self.delay = 0.0
        self.errors: dict[str, list[int]] = defaultdict(list)
        self.documents: dict[str, Any] = {
            "manifest.json": {
                "hsr": {"live": LIVE, "latest": BETA, "available": list(reversed(VERSIONS))},
                "other": {"live": "9.0"},
            }
        }
        for version in VERSIONS:
            self._build(version)

    def _build(self, version: str) -> None:
        beta = version != LIVE
        start = "2000-01-01 00:00:00"
        end = "2100-01-01 00:00:00"
        names = {"en": "Ellen", "zh": "艾莲", "ja": "エレン", "ko": "엘렌"}
        window = {"live_begin": start, "live_end": end, "begin": end}
        doc: dict[str, Any] = {
            "character.json": {"1514": {**names, "baseType": "Warrior", "damageType": "Ice"}},
            "monster.json": {"90": {"en": "Icy Lance", "weak": ["Fire"], "child": [90, 901]}},
            "relicset.json": {"134": {"en": "The Heretic"}},
            "lightcone.json": {"20000": {"en": "Arrows", "ja": "{RUBY_B#や}矢{RUBY_E#}じり"}},
            "maze.json": {
                "13": {"en": "Hall", **window},
                "10": {"en": "Static Hall", "begin": "", "live_begin": "", "live_end": ""},
                "17": {"en": "Future", "live_begin": end, "live_end": "2101-01-01", "begin": start},
                "12": {"en": "Past", "live_begin": "1999-01-01", "live_end": start},
            },
            "maze_boss.json": {"3023": {"en": "Storm", **window}},
            "maze_peak.json": {"9": {"en": "Earlier"}, "12": {"en": "King"}},
            "maze_extra.json": {"2028": {"en": "Story", **window}},
            "HardLevelGroup.json": [{"Level": 90}],
        }
        if beta:
            doc["maze_odyssey.json"] = {
                "4001": {"en": "First Stellar Voyage", "begin": start, "end": end}
            }
            doc["maze_peak.json"]["13"] = {"en": "Wayward Child"}
            doc["character.json"]["1601"] = {"en": "New character"}
        for lang in LANGUAGES:
            item = {
                "1": {
                    "id": 1,
                    "item_name": "Stellar Jade" if lang == "en" else "星玉",
                    "item_figure_icon_path": "SpriteOutput/ItemFigures/900001.png",
                    "item_desc": "Shining jade" if beta else "Jade",
                    "rarity": "SuperRare",
                    "item_comefrom": [{"id": 1, "desc": "Mission rewards"}],
                }
            }
            level = [
                {
                    "id": 12,
                    "name": "Stage",
                    "challenge_special": {"param": 3},
                    "event_id_list1": [
                        {"level": 90, "monster_list": [{"monster0": 90, "monster1": 90}]}
                    ],
                }
            ]
            local: dict[str, Any] = {
                "item.json": item,
                "item_all.json": item,
                "achievement/achievement.json": {
                    "1": {"name": lang, "priority": 3, "list": [{"id": 11, "name": "Start"}]}
                },
                "character/1514.json": {
                    "name": names[lang],
                    "rarity": "CombatPowerAvatarRarityType5",
                    "desc": "At the start" if not beta else "When combat starts",
                    "chara_info": {"camp": "Another World" if beta else None},
                    "skills": {
                        "151401": {
                            "id": 151401,
                            "name": "Saw Teeth",
                            "desc": "Deals <unbreak>#1[i]%</unbreak>.",
                            "level": {"6": {"level": 6, "param_list": [1.2 if beta else 1]}},
                        }
                    },
                    "ranks": {"1": {"id": 151401, "icon": "SkillIcon_1514_Rank1.png"}},
                    "skill_trees": {
                        "point01": {
                            "1": {
                                "level_up_skill_id": [151401],
                                "icon": "SkillIcon_1514_Normal.png",
                                "material_list": [{"item_id": 2, "item_num": 5000}],
                            }
                        }
                    },
                    "stats": {"0": {"hp_base": 103}},
                    "future/mechanic~": {"points": [0, 1] if beta else [0]},
                },
                "lightcone/20000.json": {
                    "name": "Arrows" if lang != "ja" else "矢じり",
                    "base_type": "Rogue",
                    "refinements": {
                        "desc": "Gain #1[i]%.",
                        "level": {"1": {"param_list": [0.2 if beta else 0.1]}},
                    },
                    "stats": [{"equipment_id": 20000, "max_level": 20}],
                },
                "relicset/134.json": {
                    "name": "The Heretic",
                    "icon": "SpriteOutput/ItemIcon/71061.png",
                    "parts": {"31341": {"name": "Crown", "story": "Here" if beta else None}},
                    "require_num": {"2": {"desc": "ATK #1[i]%", "param_list": [0.1]}},
                },
                "monster/90.json": {
                    "id": 90,
                    "name": "Icy Lance",
                    "hp_base": 70 if beta else 69,
                    "image_path": "SpriteOutput/MonsterFigure/Monster_90.png",
                    "child": [{"id": 901, "stance_weak_list": ["Fire"], "skill_list": [{"id": 1}]}],
                },
                "boss/3023.json": {"id": 3023, "level": level, "buff_list1": [{"desc": "Bonus"}]},
                "story/2028.json": {"id": 2028, "level": level, "option": [{"name": "Grit"}]},
                "maze/version.json": {"static": [10], "4.8": [12, 13]},
                "peak/version.json": {"4.8": [12]},
            }
            for identifier in doc["maze.json"]:
                local[f"maze/{identifier}.json"] = level
            for identifier in doc["maze_peak.json"]:
                local[f"peak/{identifier}.json"] = {
                    "id": int(identifier),
                    "pre_level": level,
                    "boss_level": {"id": 99},
                    "boss_config": {"hard_name": "Plight"},
                }
            if beta:
                local["odyssey/4001.json"] = {
                    "id": 4001,
                    "trial_avatar": [1514],
                    "ban_path": ["Rogue"],
                    "reward": [{"star": 1, "hcoin": 90, "item_list": [{"id": 2, "count": 30000}]}],
                    "difficulty": [{"id": 1, "name": "Easy", "level": [{"id": 8, "order": 1}]}],
                }
                local["character/1601.json"] = {"name": "New character"}
            doc.update({f"{lang}/{key}": data for key, data in local.items()})
        self.documents.update({f"hsr/{version}/{key}": data for key, data in doc.items()})

    def client(self, **options: Any) -> HSRClient:
        return HSRClient(cache_dir=self.cache, base_url=self.base_url, **options)

    async def handle(self, request: web.Request) -> web.Response:
        key = request.path.lstrip("/")
        self.calls[key] += 1
        self.active += 1
        self.maximum = max(self.maximum, self.active)
        try:
            if self.delay:
                await asyncio.sleep(self.delay)
            if self.errors[key]:
                return web.Response(status=self.errors[key].pop(0))
            if key not in self.documents:
                return web.Response(status=404)
            data = self.documents[key]
            if isinstance(data, bytes):
                return web.Response(body=data)
            if request.headers.get("If-None-Match") == '"revision"':
                self.conditional[key] += 1
                return web.Response(status=304)
            return web.json_response(data, headers={"ETag": '"revision"'})
        finally:
            self.active -= 1


@pytest.fixture
async def cdn(tmp_path: Path) -> AsyncIterator[CDN]:
    source = CDN(tmp_path / "cache")
    app = web.Application()
    app.router.add_get("/{path:.*}", source.handle)
    async with TestServer(app) as server:
        source.base_url = str(server.make_url("/"))
        yield source
