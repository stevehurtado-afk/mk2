"""Strict Pydantic v2 schemas and enums for MK2 Kombat Coach tools and agents."""

from __future__ import annotations

from enum import Enum
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


class FighterId(str, Enum):
    """Canonical identifiers for all 12 playable Mortal Kombat II fighters."""

    BARAKA = "baraka"
    JAX = "jax"
    JOHNNY_CAGE = "johnny_cage"
    KITANA = "kitana"
    KUNG_LAO = "kung_lao"
    LIU_KANG = "liu_kang"
    MILEENA = "mileena"
    RAIDEN = "raiden"
    REPTILE = "reptile"
    SCORPION = "scorpion"
    SHANG_TSUNG = "shang_tsung"
    SUB_ZERO = "sub_zero"


class ControllerPlatform(str, Enum):
    """Supported arcade and console controller layouts."""

    ARCADE = "arcade"
    SNES = "snes"
    GENESIS = "genesis"
    PLAYSTATION = "playstation"
    XBOX = "xbox"
    SWITCH = "switch"
    KEYBOARD = "keyboard"


class MoveCategory(str, Enum):
    """Categories of fighter moves available for lookup."""

    ALL = "all"
    SPECIAL = "special"
    MORPH = "morph"
    UNIVERSAL = "universal"


class FinisherCategory(str, Enum):
    """Categories of finishing moves in Mortal Kombat II."""

    ALL = "all"
    FATALITY = "fatality"
    FRIENDSHIP = "friendship"
    BABALITY = "babality"
    STAGE = "stage"


class FighterMovesRequest(BaseModel):
    """Validated input schema for looking up a fighter's special moves."""

    model_config = ConfigDict(extra="forbid")

    fighter: str = Field(
        ...,
        min_length=2,
        max_length=40,
        description="Name of the playable MK2 fighter (e.g., 'Scorpion', 'Sub-Zero').",
    )
    category: MoveCategory = Field(
        default=MoveCategory.ALL,
        description="Subset of moves to return: 'all', 'special', 'morph', or 'universal'.",
    )
    platform: ControllerPlatform = Field(
        default=ControllerPlatform.ARCADE,
        description="Controller layout to render button inputs in.",
    )


class FinisherLookupRequest(BaseModel):
    """Validated input schema for looking up fatalities, friendships, and babalities."""

    model_config = ConfigDict(extra="forbid")

    fighter: str = Field(
        ...,
        min_length=2,
        max_length=40,
        description="Name of the playable MK2 fighter.",
    )
    finisher_type: FinisherCategory = Field(
        default=FinisherCategory.ALL,
        description="Type of finisher: 'all', 'fatality', 'friendship', 'babality', or 'stage'.",
    )
    platform: ControllerPlatform = Field(
        default=ControllerPlatform.ARCADE,
        description="Controller layout to render button inputs in.",
    )


class ControllerTranslationRequest(BaseModel):
    """Validated input schema for translating arcade notation to a target controller."""

    model_config = ConfigDict(extra="forbid")

    arcade_notation: str = Field(
        ...,
        min_length=1,
        max_length=200,
        description="Arcade notation string using tokens like F, B, D, U, HP, LP, HK, LK, BL.",
    )
    target_platform: ControllerPlatform = Field(
        ...,
        description="Destination controller platform ('snes', 'genesis', 'playstation', 'xbox', 'switch', 'keyboard', 'arcade').",
    )


class MatchupRequest(BaseModel):
    """Validated input schema for head-to-head fighter matchup comparisons."""

    model_config = ConfigDict(extra="forbid")

    player_fighter: str = Field(
        ...,
        min_length=2,
        max_length=40,
        description="The fighter controlled by the player.",
    )
    opponent_fighter: str = Field(
        ...,
        min_length=2,
        max_length=40,
        description="The opposing fighter to plan against.",
    )
    platform: ControllerPlatform = Field(
        default=ControllerPlatform.ARCADE,
        description="Controller layout for recommended punish/finisher inputs.",
    )


class PlayerPreferenceRequest(BaseModel):
    """Validated input schema for saving a player's favorite fighter and platform."""

    model_config = ConfigDict(extra="forbid")

    fighter: str = Field(
        ...,
        min_length=2,
        max_length=40,
        description="Favorite MK2 fighter to save to the player's practice profile.",
    )
    platform: ControllerPlatform = Field(
        default=ControllerPlatform.ARCADE,
        description="Player's preferred controller layout.",
    )
    notes: str = Field(
        default="",
        max_length=240,
        description="Optional short practice goal (e.g., 'Master Sub-Zero Ice Shatter spacing').",
    )


class CheatSheetExportRequest(BaseModel):
    """Validated input schema for exporting a tournament cheat sheet to disk."""

    model_config = ConfigDict(extra="forbid")

    fighter: str = Field(
        ...,
        min_length=2,
        max_length=40,
        description="Playable MK2 fighter whose moves and finishers will be exported.",
    )
    platform: ControllerPlatform = Field(
        default=ControllerPlatform.ARCADE,
        description="Controller layout to format the cheat sheet for.",
    )
    filename: str = Field(
        ...,
        min_length=3,
        max_length=64,
        description="Safe basename ending in .md (letters, digits, hyphens, underscores only).",
    )
    include_matchup_tips: bool = Field(
        default=True,
        description="Whether to include core zoning, anti-air, and punish notes.",
    )

    @field_validator("filename")
    @classmethod
    def validate_safe_filename(cls, value: str) -> str:
        """Reject path traversal or non-markdown filenames."""
        cleaned = value.strip()
        if "/" in cleaned or "\\" in cleaned or ".." in cleaned:
            raise ValueError("Filename must be a plain basename without directory separators.")
        if not cleaned.endswith(".md"):
            raise ValueError("Filename must end with '.md'.")
        allowed = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_.")
        if any(ch not in allowed for ch in cleaned):
            raise ValueError("Filename may only contain ASCII letters, digits, '-', '_', and '.'.")
        return cleaned


class MoveEntry(BaseModel):
    """Structured representation of a single move or finisher."""

    name: str
    category: str
    arcade_input: str
    platform_input: str
    distance: Optional[str] = None
    notes: str = ""


class KombatCriticReport(BaseModel):
    """Structured output schema for the self-evaluation critic agent."""

    model_config = ConfigDict(extra="forbid")

    approved: bool = Field(
        ...,
        description="True only if all move inputs, distances, and MK2 rules are accurate and complete.",
    )
    accuracy_score: int = Field(
        ...,
        ge=1,
        le=5,
        description="1-5 score for accuracy against tool-verified MK2 move data.",
    )
    issues_found: list[str] = Field(
        default_factory=list,
        description="Specific input, distance, or rule mismatches found in the draft.",
    )
    revision_instructions: str = Field(
        default="",
        description="Actionable instructions for the strategy coach if approved is False.",
    )
    verdict: Literal["PASS", "REVISE"] = Field(
        ...,
        description="PASS when approved is True; REVISE when another loop iteration is needed.",
    )
