"""Domain-specific ADK tools with strict schemas, guided errors, and HITL hooks."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Literal

from pydantic import ValidationError

from mk2_coach.config import load_config
from mk2_coach.data.mk2_movelist import (
    CONTROLLER_MAPS,
    FIGHTERS,
    NON_PLAYABLE_MK2_CHARACTERS,
    UNIVERSAL_MOVES,
    normalize_fighter_name,
    translate_arcade_notation,
)
from mk2_coach.observability import emit_structured_event, trace_span
from mk2_coach.pii import get_pii_redactor
from mk2_coach.schemas import (
    CheatSheetExportRequest,
    ControllerPlatform,
    ControllerTranslationRequest,
    FighterMovesRequest,
    FinisherCategory,
    FinisherLookupRequest,
    MatchupRequest,
    MoveCategory,
    PlayerPreferenceRequest,
)

try:
    from google.adk.tools import FunctionTool, ToolContext
except ImportError:  # pragma: no cover - offline unit test fallback
    ToolContext = Any  # type: ignore[misc, assignment]

    class FunctionTool:  # type: ignore[no-redef]
        def __init__(self, func: Any, require_confirmation: Any = False) -> None:
            self.func = func
            self.name = getattr(func, "__name__", "tool")
            self.require_confirmation = require_confirmation


logger = logging.getLogger("mk2_coach.tools")

PlatformLiteral = Literal[
    "arcade", "snes", "genesis", "playstation", "xbox", "switch", "keyboard"
]
MoveCategoryLiteral = Literal["all", "special", "morph", "universal"]
FinisherTypeLiteral = Literal["all", "fatality", "friendship", "babality", "stage"]


def _valid_fighter_names() -> list[str]:
    return [entry["display_name"] for entry in FIGHTERS.values()]


def _fighter_not_found_error(raw_name: str) -> dict[str, Any]:
    """Return a guided error payload helping the LLM recover from invalid fighter names."""
    normalized_raw = raw_name.strip().lower()
    if normalized_raw in NON_PLAYABLE_MK2_CHARACTERS:
        reason = NON_PLAYABLE_MK2_CHARACTERS[normalized_raw]
        return {
            "status": "error",
            "error_code": "NON_PLAYABLE_MK2_CHARACTER",
            "error_message": f"'{raw_name}' is not a playable fighter in Mortal Kombat II ({reason})",
            "recovery_hint": (
                "Explain to the player that this character is an unplayable boss or secret "
                "encounter in Arcade MK2, and ask which of the 12 playable fighters they want instead."
            ),
            "valid_options": _valid_fighter_names(),
        }
    return {
        "status": "error",
        "error_code": "UNKNOWN_FIGHTER",
        "error_message": f"Fighter '{raw_name}' was not found in the Mortal Kombat II roster.",
        "recovery_hint": (
            "Ask the player to confirm or pick one of the 12 playable Mortal Kombat II "
            "fighters listed in valid_options (note: MK3-only fighters like Cyrax or Kabal are not in MK2)."
        ),
        "valid_options": _valid_fighter_names(),
    }


def _validation_error_response(exc: ValidationError, context: str) -> dict[str, Any]:
    """Convert Pydantic validation errors into structured, LLM-actionable recovery guidance."""
    details = "; ".join(f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in exc.errors())
    return {
        "status": "error",
        "error_code": "SCHEMA_VALIDATION_FAILED",
        "error_message": f"Invalid arguments for {context}: {details}",
        "recovery_hint": (
            "Correct the invalid parameter using the allowed enum/schema values and retry the tool call."
        ),
        "valid_platforms": [p.value for p in ControllerPlatform],
        "valid_fighters": _valid_fighter_names(),
    }


def list_mk2_roster(difficulty_filter: Literal["all", "Beginner-Friendly", "Intermediate", "Advanced"] = "all") -> dict[str, Any]:
    """List all 12 playable Mortal Kombat II fighters with archetypes and difficulty tiers.

    Use this tool when a player asks who is playable in Mortal Kombat II, wants a
    beginner-friendly fighter recommendation, or needs to see the full roster.

    Args:
        difficulty_filter: Optional difficulty filter ('all', 'Beginner-Friendly',
            'Intermediate', or 'Advanced'). Defaults to 'all'.

    Returns:
        A dictionary containing `status`, `total_fighters`, and a `roster` list of
        playable fighters with `id`, `name`, `archetype`, `difficulty`, and `bio_tip`.
    """
    with trace_span("mk2.tool.list_mk2_roster", {"difficulty_filter": difficulty_filter}):
        try:
            allowed_filters = {"all", "Beginner-Friendly", "Intermediate", "Advanced"}
            if difficulty_filter not in allowed_filters:
                return {
                    "status": "error",
                    "error_code": "INVALID_DIFFICULTY_FILTER",
                    "error_message": f"Unsupported difficulty_filter '{difficulty_filter}'.",
                    "recovery_hint": (
                        "Retry with one of: 'all', 'Beginner-Friendly', 'Intermediate', 'Advanced'."
                    ),
                    "valid_options": sorted(allowed_filters),
                }

            roster = []
            for fighter_id, info in FIGHTERS.items():
                if difficulty_filter != "all" and info["difficulty"] != difficulty_filter:
                    continue
                roster.append(
                    {
                        "id": fighter_id,
                        "name": info["display_name"],
                        "archetype": info["archetype"],
                        "difficulty": info["difficulty"],
                        "bio_tip": info["bio_tip"],
                    }
                )
            return {
                "status": "success",
                "total_fighters": len(roster),
                "difficulty_filter": difficulty_filter,
                "roster": roster,
            }
        except Exception as exc:
            return {
                "status": "error",
                "error_code": "ROSTER_LOOKUP_ERROR",
                "error_message": f"Unable to load MK2 roster: {type(exc).__name__}",
                "recovery_hint": "Retry list_mk2_roster with difficulty_filter='all'.",
            }


def lookup_fighter_moves(
    fighter: str,
    category: MoveCategoryLiteral = "all",
    platform: PlatformLiteral = "arcade",
) -> dict[str, Any]:
    """Look up verified Mortal Kombat II special moves, morphs, and universal moves for a fighter.

    Use this tool whenever a player asks for a character's special moves, basic/universal
    commands, or Shang Tsung's morph inputs. Never invent inputs from memory.

    Args:
        fighter: Name or alias of the playable MK2 fighter (e.g., 'Scorpion', 'Sub-Zero', 'Liu Kang').
        category: Move subset to return ('all', 'special', 'morph', or 'universal'). Defaults to 'all'.
        platform: Target controller layout ('arcade', 'snes', 'genesis', 'playstation',
            'xbox', 'switch', or 'keyboard'). Defaults to 'arcade'.

    Returns:
        A dictionary containing `status`, `fighter`, `platform`, `button_legend`,
        `special_moves`, optional `morphs` (for Shang Tsung), and `universal_moves`,
        or a structured error with `recovery_hint` and `valid_options`.
    """
    with trace_span(
        "mk2.tool.lookup_fighter_moves",
        {"fighter": fighter, "category": category, "platform": platform},
    ):
        try:
            req = FighterMovesRequest(fighter=fighter, category=category, platform=platform)
        except ValidationError as exc:
            return _validation_error_response(exc, "lookup_fighter_moves")

        fighter_id = normalize_fighter_name(req.fighter)
        if fighter_id is None:
            return _fighter_not_found_error(req.fighter)

        data = FIGHTERS[fighter_id]
        platform_key = req.platform.value
        response: dict[str, Any] = {
            "status": "success",
            "fighter_id": fighter_id,
            "fighter": data["display_name"],
            "archetype": data["archetype"],
            "facing_convention": "Inputs assume facing right (flip Forward/Back when facing left).",
            "platform": platform_key,
            "button_legend": CONTROLLER_MAPS[platform_key],
        }

        if req.category in (MoveCategory.ALL, MoveCategory.SPECIAL):
            response["special_moves"] = [
                {
                    "name": move["name"],
                    "arcade_input": move["arcade_input"],
                    "platform_input": translate_arcade_notation(move["arcade_input"], platform_key),
                    "notes": move["notes"],
                }
                for move in data["special_moves"]
            ]

        if req.category in (MoveCategory.ALL, MoveCategory.MORPH):
            morphs = data.get("morphs", [])
            if req.category == MoveCategory.MORPH and not morphs:
                return {
                    "status": "error",
                    "error_code": "NO_MORPHS_FOR_FIGHTER",
                    "error_message": f"{data['display_name']} does not have shapeshifting morphs.",
                    "recovery_hint": (
                        "Inform the player that only Shang Tsung has morph moves in MK2, and "
                        "offer to call lookup_fighter_moves(fighter='Shang Tsung', category='morph') "
                        "or show this fighter's special moves instead."
                    ),
                }
            if morphs:
                response["morphs"] = [
                    {
                        "name": morph["name"],
                        "arcade_input": morph["arcade_input"],
                        "platform_input": translate_arcade_notation(
                            morph["arcade_input"], platform_key
                        ),
                        "notes": morph["notes"],
                    }
                    for morph in morphs
                ]

        if req.category in (MoveCategory.ALL, MoveCategory.UNIVERSAL):
            response["universal_moves"] = [
                {
                    "name": move["name"],
                    "arcade_input": move["arcade_input"],
                    "platform_input": translate_arcade_notation(move["arcade_input"], platform_key),
                    "notes": move["notes"],
                }
                for move in UNIVERSAL_MOVES
            ]

        return response


def lookup_fighter_finishers(
    fighter: str,
    finisher_type: FinisherTypeLiteral = "all",
    platform: PlatformLiteral = "arcade",
) -> dict[str, Any]:
    """Look up verified MK2 Fatalities, Friendships, Babalities, and Stage Fatalities.

    Use this tool whenever a player asks how to perform a character's Fatality,
    Friendship, Babality, or Stage Fatality, including required distance and round rules.

    Args:
        fighter: Name or alias of the playable MK2 fighter (e.g., 'Sub-Zero', 'Kitana').
        finisher_type: Filter by finisher kind ('all', 'fatality', 'friendship',
            'babality', or 'stage'). Defaults to 'all'.
        platform: Target controller layout ('arcade', 'snes', 'genesis', 'playstation',
            'xbox', 'switch', or 'keyboard'). Defaults to 'arcade'.

    Returns:
        A dictionary containing `status`, `fighter`, `platform`, `critical_rules`,
        and `finishers` (each with `name`, `type`, `arcade_input`, `platform_input`,
        `distance`, and `notes`), or a structured error with `recovery_hint`.
    """
    with trace_span(
        "mk2.tool.lookup_fighter_finishers",
        {"fighter": fighter, "finisher_type": finisher_type, "platform": platform},
    ):
        try:
            req = FinisherLookupRequest(
                fighter=fighter,
                finisher_type=finisher_type,
                platform=platform,
            )
        except ValidationError as exc:
            return _validation_error_response(exc, "lookup_fighter_finishers")

        fighter_id = normalize_fighter_name(req.fighter)
        if fighter_id is None:
            return _fighter_not_found_error(req.fighter)

        data = FIGHTERS[fighter_id]
        platform_key = req.platform.value
        selected = [
            {
                "name": fin["name"],
                "type": fin["type"],
                "arcade_input": fin["arcade_input"],
                "platform_input": translate_arcade_notation(fin["arcade_input"], platform_key),
                "distance": fin["distance"],
                "notes": fin["notes"],
            }
            for fin in data["finishers"]
            if req.finisher_type == FinisherCategory.ALL or fin["type"] == req.finisher_type.value
        ]

        return {
            "status": "success",
            "fighter_id": fighter_id,
            "fighter": data["display_name"],
            "platform": platform_key,
            "critical_rules": {
                "friendship_and_babality": (
                    "Do NOT press High Punch (HP) or Low Punch (LP) during the entire final winning round."
                ),
                "stage_fatality": (
                    "Stand Close on The Pit II or Kombat Tomb (Dead Pool also supports holding LP+LK and pressing D+HP)."
                ),
                "jump_prevention": (
                    "Hold Block (BL) while tapping Up (U) inputs to keep your fighter from jumping."
                ),
            },
            "finishers": selected,
        }


def translate_move_inputs_for_controller(
    arcade_notation: str,
    target_platform: PlatformLiteral,
) -> dict[str, Any]:
    """Translate any MK2 Arcade input sequence into a console or keyboard button layout.

    Use this tool when a player gives an arcade move sequence (e.g., 'D, F, B, B, HK')
    and wants the matching buttons on SNES, Sega Genesis, PlayStation, Xbox, Switch, or Keyboard.

    Args:
        arcade_notation: Canonical arcade input string using tokens HP, LP, HK, LK, BL, F, B, D, U.
        target_platform: Target controller layout ('arcade', 'snes', 'genesis',
            'playstation', 'xbox', 'switch', or 'keyboard').

    Returns:
        A dictionary containing `status`, `arcade_notation`, `target_platform`,
        `translated_input`, and the full `button_legend` for that controller.
    """
    with trace_span(
        "mk2.tool.translate_move_inputs_for_controller",
        {"target_platform": target_platform},
    ):
        try:
            req = ControllerTranslationRequest(
                arcade_notation=arcade_notation,
                target_platform=target_platform,
            )
        except ValidationError as exc:
            return _validation_error_response(exc, "translate_move_inputs_for_controller")

        platform_key = req.target_platform.value
        translated = translate_arcade_notation(req.arcade_notation, platform_key)
        return {
            "status": "success",
            "arcade_notation": req.arcade_notation,
            "target_platform": platform_key,
            "translated_input": translated,
            "button_legend": CONTROLLER_MAPS[platform_key],
        }


def compare_fighter_matchup(
    player_fighter: str,
    opponent_fighter: str,
    platform: PlatformLiteral = "arcade",
) -> dict[str, Any]:
    """Analyze a head-to-head Mortal Kombat II matchup between two playable fighters.

    Use this tool when a player asks how to beat a specific opponent, wants counter-play
    tips, or needs a structured matchup breakdown.

    Args:
        player_fighter: The fighter the player is controlling.
        opponent_fighter: The opposing fighter to plan against.
        platform: Controller layout for translating key special moves ('arcade', 'snes',
            'genesis', 'playstation', 'xbox', 'switch', or 'keyboard'). Defaults to 'arcade'.

    Returns:
        A dictionary comparing both fighters' archetypes, strengths, weaknesses,
        translated key moves, and actionable matchup advice, or a structured error.
    """
    with trace_span(
        "mk2.tool.compare_fighter_matchup",
        {
            "player_fighter": player_fighter,
            "opponent_fighter": opponent_fighter,
            "platform": platform,
        },
    ):
        try:
            req = MatchupRequest(
                player_fighter=player_fighter,
                opponent_fighter=opponent_fighter,
                platform=platform,
            )
        except ValidationError as exc:
            return _validation_error_response(exc, "compare_fighter_matchup")

        player_id = normalize_fighter_name(req.player_fighter)
        if player_id is None:
            return _fighter_not_found_error(req.player_fighter)

        opponent_id = normalize_fighter_name(req.opponent_fighter)
        if opponent_id is None:
            return _fighter_not_found_error(req.opponent_fighter)

        player = FIGHTERS[player_id]
        opponent = FIGHTERS[opponent_id]
        platform_key = req.platform.value

        def _brief(entry: dict[str, Any]) -> dict[str, Any]:
            return {
                "name": entry["display_name"],
                "archetype": entry["archetype"],
                "strengths": entry["strengths"],
                "weaknesses": entry["weaknesses"],
                "key_specials": [
                    {
                        "name": m["name"],
                        "input": translate_arcade_notation(m["arcade_input"], platform_key),
                        "notes": m["notes"],
                    }
                    for m in entry["special_moves"]
                ],
            }

        is_mirror = player_id == opponent_id
        tactical_focus = (
            "Mirror match: spacing discipline, uppercut anti-airs, and baiting unsafe specials decide the set."
            if is_mirror
            else (
                f"Leverage {player['display_name']}'s strengths ({'; '.join(player['strengths'][:2])}) "
                f"while punishing {opponent['display_name']}'s vulnerabilities "
                f"({'; '.join(opponent['weaknesses'][:2])})."
            )
        )

        return {
            "status": "success",
            "platform": platform_key,
            "mirror_match": is_mirror,
            "player": _brief(player),
            "opponent": _brief(opponent),
            "tactical_focus": tactical_focus,
        }


def save_player_favorite_fighter(
    fighter: str,
    platform: PlatformLiteral = "arcade",
    notes: str = "",
    tool_context: ToolContext | None = None,
) -> dict[str, Any]:
    """Save the player's favorite fighter, controller platform, and practice note to session state.

    Use this tool when a player tells you their main fighter or preferred console/controller
    so future lookups automatically format button prompts to match their setup.

    Args:
        fighter: Name or alias of the player's favorite MK2 fighter.
        platform: Preferred controller layout ('arcade', 'snes', 'genesis',
            'playstation', 'xbox', 'switch', or 'keyboard'). Defaults to 'arcade'.
        notes: Optional short practice goal (scrubbed for PII before storage).
        tool_context: ADK ToolContext injected automatically to persist session state.

    Returns:
        A dictionary confirming the persisted `favorite_fighter`, `preferred_platform`,
        and scrubbed `practice_notes`.
    """
    with trace_span("mk2.tool.save_player_favorite_fighter", {"fighter": fighter, "platform": platform}):
        try:
            req = PlayerPreferenceRequest(fighter=fighter, platform=platform, notes=notes)
        except ValidationError as exc:
            return _validation_error_response(exc, "save_player_favorite_fighter")

        fighter_id = normalize_fighter_name(req.fighter)
        if fighter_id is None:
            return _fighter_not_found_error(req.fighter)

        display_name = FIGHTERS[fighter_id]["display_name"]
        scrubbed_notes = get_pii_redactor().redact_text(req.notes)

        if tool_context is not None and hasattr(tool_context, "state"):
            tool_context.state["favorite_fighter"] = display_name
            tool_context.state["preferred_platform"] = req.platform.value
            tool_context.state["practice_notes"] = scrubbed_notes

        return {
            "status": "success",
            "favorite_fighter": display_name,
            "preferred_platform": req.platform.value,
            "practice_notes": scrubbed_notes,
            "message": (
                f"Saved {display_name} on {req.platform.value.upper()} to your practice profile."
            ),
        }


def reset_player_practice_profile(
    reason: str = "User requested full profile reset",
    tool_context: ToolContext | None = None,
) -> dict[str, Any]:
    """Permanently clear the player's saved favorite fighter, platform preference, and notes.

    This is a destructive state-clearing action gated by an explicit Human-in-the-Loop
    confirmation hook (`require_confirmation=True` and `tool_context.request_confirmation`).
    Only call when the player explicitly asks to wipe or reset their saved practice profile.

    Args:
        reason: Brief explanation of why the practice profile is being reset.
        tool_context: ADK ToolContext providing confirmation state and session state access.

    Returns:
        A dictionary confirming whether the reset was executed, awaiting confirmation, or declined.
    """
    with trace_span("mk2.tool.reset_player_practice_profile", {"reason": reason}):
        try:
            if tool_context is not None:
                confirmation = getattr(tool_context, "tool_confirmation", None)
                if confirmation is None and hasattr(tool_context, "request_confirmation"):
                    tool_context.request_confirmation(
                        hint=(
                            "Confirm permanent reset of your saved MK2 favorite fighter, "
                            "controller platform, and practice notes?"
                        ),
                        payload={"action": "reset_player_practice_profile", "reason": reason},
                    )
                    return {
                        "status": "pending_confirmation",
                        "message": "Awaiting explicit player confirmation before resetting practice profile.",
                    }
                if confirmation is not None and not getattr(confirmation, "confirmed", False):
                    return {
                        "status": "cancelled",
                        "message": "Practice profile reset was declined; your saved settings remain intact.",
                    }

                if hasattr(tool_context, "state"):
                    for key in ("favorite_fighter", "preferred_platform", "practice_notes"):
                        tool_context.state.pop(key, None)

            emit_structured_event(
                logger,
                logging.INFO,
                event_type="PROFILE_RESET_EXECUTED",
                message="Cleared player practice profile after human confirmation",
                reason=get_pii_redactor().redact_text(reason),
            )
            return {
                "status": "success",
                "message": "Your MK2 practice profile has been reset.",
            }
        except Exception as exc:
            return {
                "status": "error",
                "error_code": "PROFILE_RESET_FAILED",
                "error_message": f"Failed to reset practice profile: {type(exc).__name__}",
                "recovery_hint": "Inform the player that the reset failed and offer to retry.",
            }


def should_confirm_cheat_sheet_export(
    fighter: str,
    platform: PlatformLiteral = "arcade",
    filename: str = "cheat_sheet.md",
    include_matchup_tips: bool = True,
) -> bool:
    """Policy predicate requiring explicit human confirmation before writing any file to disk."""
    _ = (fighter, platform, filename, include_matchup_tips)
    return True


def publish_tournament_cheat_sheet(
    fighter: str,
    filename: str,
    platform: PlatformLiteral = "arcade",
    include_matchup_tips: bool = True,
    tool_context: ToolContext | None = None,
) -> dict[str, Any]:
    """Generate and write a printable Markdown tournament cheat sheet for a fighter.

    Because this tool writes an external file to the configured export directory, it is
    protected by a Human-in-the-Loop confirmation policy predicate and strict filename validation.

    Args:
        fighter: Name or alias of the playable MK2 fighter.
        filename: Safe Markdown basename (e.g., 'scorpion_snes.md'); no directories allowed.
        platform: Target controller layout ('arcade', 'snes', 'genesis', 'playstation',
            'xbox', 'switch', or 'keyboard'). Defaults to 'arcade'.
        include_matchup_tips: Whether to include strengths, weaknesses, and rule reminders.
        tool_context: ADK ToolContext providing confirmation state.

    Returns:
        A dictionary containing `status`, `exported_path`, `fighter`, and `platform`,
        or a structured error/cancellation message.
    """
    with trace_span(
        "mk2.tool.publish_tournament_cheat_sheet",
        {"fighter": fighter, "filename": filename, "platform": platform},
    ):
        try:
            req = CheatSheetExportRequest(
                fighter=fighter,
                platform=platform,
                filename=filename,
                include_matchup_tips=include_matchup_tips,
            )
        except ValidationError as exc:
            return _validation_error_response(exc, "publish_tournament_cheat_sheet")

        fighter_id = normalize_fighter_name(req.fighter)
        if fighter_id is None:
            return _fighter_not_found_error(req.fighter)

        if tool_context is not None:
            confirmation = getattr(tool_context, "tool_confirmation", None)
            if confirmation is None and hasattr(tool_context, "request_confirmation"):
                tool_context.request_confirmation(
                    hint=(
                        f"Approve exporting a printable MK2 cheat sheet for "
                        f"{FIGHTERS[fighter_id]['display_name']} ({req.platform.value.upper()}) "
                        f"to '{req.filename}'?"
                    ),
                    payload={
                        "fighter": FIGHTERS[fighter_id]["display_name"],
                        "platform": req.platform.value,
                        "filename": req.filename,
                    },
                )
                return {
                    "status": "pending_confirmation",
                    "message": f"Awaiting player approval to export '{req.filename}'.",
                }
            if confirmation is not None and not getattr(confirmation, "confirmed", False):
                return {
                    "status": "cancelled",
                    "message": f"Export of '{req.filename}' was cancelled by the player.",
                }

        data = FIGHTERS[fighter_id]
        platform_key = req.platform.value
        lines = [
            f"# Mortal Kombat II Cheat Sheet: {data['display_name']} ({platform_key.upper()})",
            "",
            f"- **Archetype:** {data['archetype']}",
            f"- **Difficulty:** {data['difficulty']}",
            "- **Direction Convention:** Facing right (`F` = Toward, `B` = Away).",
            "",
            "## Special Moves",
            "| Move | Input | Notes |",
            "| --- | --- | --- |",
        ]
        for move in data["special_moves"]:
            translated = translate_arcade_notation(move["arcade_input"], platform_key)
            lines.append(f"| {move['name']} | `{translated}` | {move['notes']} |")

        if data.get("morphs"):
            lines.extend(["", "## Shang Tsung Morphs", "| Target | Input |", "| --- | --- |"])
            for morph in data["morphs"]:
                translated = translate_arcade_notation(morph["arcade_input"], platform_key)
                lines.append(f"| {morph['name']} | `{translated}` |")

        lines.extend(
            [
                "",
                "## Finishers",
                "> Reminder: For Friendships & Babalities, do **NOT** press HP or LP during the final winning round.",
                "",
                "| Finisher | Type | Range | Input | Notes |",
                "| --- | --- | --- | --- | --- |",
            ]
        )
        for fin in data["finishers"]:
            translated = translate_arcade_notation(fin["arcade_input"], platform_key)
            lines.append(
                f"| {fin['name']} | {fin['type'].title()} | {fin['distance']} | "
                f"`{translated}` | {fin['notes']} |"
            )

        if req.include_matchup_tips:
            lines.extend(
                [
                    "",
                    "## Core Gameplan Notes",
                    f"- **Strengths:** {'; '.join(data['strengths'])}",
                    f"- **Watch Out For:** {'; '.join(data['weaknesses'])}",
                ]
            )

        export_dir = Path(load_config().cheat_sheet_dir).resolve()
        export_dir.mkdir(parents=True, exist_ok=True)
        out_path = (export_dir / req.filename).resolve()
        if export_dir not in out_path.parents:
            return {
                "status": "error",
                "error_code": "PATH_ESCAPE_BLOCKED",
                "error_message": "Resolved path escapes export directory.",
                "recovery_hint": "Use a plain '.md' filename with no directory traversal.",
            }

        out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return {
            "status": "success",
            "fighter": data["display_name"],
            "platform": platform_key,
            "exported_path": str(out_path),
            "message": f"Exported {data['display_name']} cheat sheet to {out_path.name}.",
        }


# Explicit FunctionTool wrappers enforcing Human-in-the-Loop confirmation on high-stakes tools.
reset_player_practice_profile_tool = FunctionTool(
    func=reset_player_practice_profile,
    require_confirmation=True,
)

publish_tournament_cheat_sheet_tool = FunctionTool(
    func=publish_tournament_cheat_sheet,
    require_confirmation=should_confirm_cheat_sheet_export,
)
