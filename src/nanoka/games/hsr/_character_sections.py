"""Project enriched character snapshots and comparisons onto one typed section."""

from ..._compare import changes
from ...errors import InvalidArgumentError
from ...models import Comparison
from .models.character_sections import (
    CharacterCharaInfo,
    CharacterEnhanced,
    CharacterExRanks,
    CharacterLightcones,
    CharacterMemosprite,
    CharacterRanks,
    CharacterRelics,
    CharacterSection,
    CharacterSectionComparison,
    CharacterSectionDetail,
    CharacterSkills,
    CharacterSkillTrees,
    CharacterSkin,
    CharacterStats,
    CharacterTeams,
    CharacterUnique,
)
from .models.characters import CharacterDetail, CharacterGeneral

_MODELS: dict[CharacterSection, type[CharacterSectionDetail]] = {
    "general": CharacterGeneral,
    "chara_info": CharacterCharaInfo,
    "skills": CharacterSkills,
    "ranks": CharacterRanks,
    "skill_trees": CharacterSkillTrees,
    "ex_ranks": CharacterExRanks,
    "enhanced": CharacterEnhanced,
    "memosprite": CharacterMemosprite,
    "unique": CharacterUnique,
    "stats": CharacterStats,
    "relics": CharacterRelics,
    "lightcones": CharacterLightcones,
    "teams": CharacterTeams,
    "skin": CharacterSkin,
}

_COMPARISONS: dict[CharacterSection, type[CharacterSectionComparison]] = {
    "general": Comparison[CharacterGeneral],
    "chara_info": Comparison[CharacterCharaInfo],
    "skills": Comparison[CharacterSkills],
    "ranks": Comparison[CharacterRanks],
    "skill_trees": Comparison[CharacterSkillTrees],
    "ex_ranks": Comparison[CharacterExRanks],
    "enhanced": Comparison[CharacterEnhanced],
    "memosprite": Comparison[CharacterMemosprite],
    "unique": Comparison[CharacterUnique],
    "stats": Comparison[CharacterStats],
    "relics": Comparison[CharacterRelics],
    "lightcones": Comparison[CharacterLightcones],
    "teams": Comparison[CharacterTeams],
    "skin": Comparison[CharacterSkin],
}


def validate_section(section: CharacterSection | None) -> None:
    if section is not None and (not isinstance(section, str) or section not in _MODELS):
        raise InvalidArgumentError(f"section must be None or one of {list(_MODELS)}.")


def _project(detail: CharacterDetail, section: CharacterSection) -> CharacterSectionDetail:
    if section == "general":
        nested: set[str] = {key for key in _MODELS if key != "general"}
        fields = detail.model_dump(round_trip=True, exclude=nested)
        # Keep future provider scalars without carrying new nested kit sections.
        fields = {
            key: value for key, value in fields.items() if not isinstance(value, (dict, list))
        }
    else:
        fields = detail.model_dump(round_trip=True, include={"id", "version", "lang", section})
    return _MODELS[section].model_validate(fields)


def select_section(
    result: CharacterDetail | Comparison[CharacterDetail], section: CharacterSection | None
) -> (
    CharacterDetail
    | Comparison[CharacterDetail]
    | CharacterSectionDetail
    | CharacterSectionComparison
):
    if section is None:
        return result
    if isinstance(result, CharacterDetail):
        return _project(result, section)
    before = _project(result.before, section) if result.before is not None else None
    after = _project(result.after, section) if result.after is not None else None
    return _COMPARISONS[section](
        versions=result.versions, before=before, after=after, changes=changes(before, after)
    )
