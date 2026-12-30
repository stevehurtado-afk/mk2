"""Mortal Kombat II (1993 Arcade) verified move list, finishers, matchups & controller maps."""

from __future__ import annotations

import re
from typing import Any

# Universal button mapping from canonical Arcade notation to platform-specific labels.
CONTROLLER_MAPS: dict[str, dict[str, str]] = {
    "arcade": {
        "HP": "HP (High Punch)",
        "LP": "LP (Low Punch)",
        "HK": "HK (High Kick)",
        "LK": "LK (Low Kick)",
        "BL": "BL (Block)",
        "F": "Forward (→)",
        "B": "Back (←)",
        "D": "Down (↓)",
        "U": "Up (↑)",
    },
    "snes": {
        "HP": "Y (High Punch)",
        "LP": "B (Low Punch)",
        "HK": "X (High Kick)",
        "LK": "A (Low Kick)",
        "BL": "L/R (Block)",
        "F": "→",
        "B": "←",
        "D": "↓",
        "U": "↑",
    },
    "genesis": {
        "HP": "X (High Punch)",
        "LP": "A (Low Punch)",
        "HK": "Z (High Kick)",
        "LK": "C (Low Kick)",
        "BL": "B/Y (Block)",
        "F": "→",
        "B": "←",
        "D": "↓",
        "U": "↑",
    },
    "playstation": {
        "HP": "Square (High Punch)",
        "LP": "Cross (Low Punch)",
        "HK": "Triangle (High Kick)",
        "LK": "Circle (Low Kick)",
        "BL": "R2/L2 (Block)",
        "F": "→",
        "B": "←",
        "D": "↓",
        "U": "↑",
    },
    "xbox": {
        "HP": "X (High Punch)",
        "LP": "A (Low Punch)",
        "HK": "Y (High Kick)",
        "LK": "B (Low Kick)",
        "BL": "RT/LT (Block)",
        "F": "→",
        "B": "←",
        "D": "↓",
        "U": "↑",
    },
    "switch": {
        "HP": "Y (High Punch)",
        "LP": "B (Low Punch)",
        "HK": "X (High Kick)",
        "LK": "A (Low Kick)",
        "BL": "ZR/ZL (Block)",
        "F": "→",
        "B": "←",
        "D": "↓",
        "U": "↑",
    },
    "keyboard": {
        "HP": "J (High Punch)",
        "LP": "U (Low Punch)",
        "HK": "K (High Kick)",
        "LK": "I (Low Kick)",
        "BL": "Space (Block)",
        "F": "D (→)",
        "B": "A (←)",
        "D": "S (↓)",
        "U": "W (↑)",
    },
}

UNIVERSAL_MOVES: list[dict[str, str]] = [
    {
        "name": "Uppercut",
        "arcade_input": "D + HP",
        "notes": "Signature high-damage anti-air and punish; knocks opponents across screen.",
    },
    {
        "name": "Sweep",
        "arcade_input": "B + LK",
        "notes": "Low knockdown attack; must be blocked crouching (D + BL).",
    },
    {
        "name": "Roundhouse Kick",
        "arcade_input": "B + HK",
        "notes": "High-knockback kick great for resetting spacing against jump-ins.",
    },
    {
        "name": "Throw",
        "arcade_input": "LP (Close)",
        "notes": "Unblockable grab at point-blank range; beats turtling opponents.",
    },
    {
        "name": "Dead Pool Acid Bath (Universal Stage Finisher)",
        "arcade_input": "Hold LP + LK, D + HP (Close on Dead Pool)",
        "notes": "Universal uppercut into the acid vat on the Dead Pool stage.",
    },
]

# Non-playable MK2 bosses and secret fighters (used for helpful guided error hints).
NON_PLAYABLE_MK2_CHARACTERS: dict[str, str] = {
    "shao kahn": "Final boss of MK2 (unplayable in Arcade).",
    "kintaro": "Sub-boss of MK2 (unplayable in Arcade).",
    "smoke": "Hidden secret fight in MK2 (unplayable in Arcade).",
    "jade": "Hidden secret fight in MK2 (unplayable in Arcade).",
    "noob saibot": "Hidden secret fight in MK2 (unplayable in Arcade).",
}

# Complete verified roster of all 12 playable Mortal Kombat II fighters.
FIGHTERS: dict[str, dict[str, Any]] = {
    "baraka": {
        "display_name": "Baraka",
        "archetype": "Close-Range Brawler / Anti-Air Specialist",
        "difficulty": "Beginner-Friendly",
        "bio_tip": "Punishes reckless jump-ins with Blade Fury and controls mid-range with Blade Spark.",
        "strengths": ["Fast Blade Fury shreds jump-ins", "Strong close-range blade reach", "Simple projectile"],
        "weaknesses": ["Blade Fury is unsafe on block", "Slower movement than ninjas"],
        "special_moves": [
            {"name": "Blade Spark", "arcade_input": "D, B, HP", "notes": "Fast mid-height projectile."},
            {"name": "Blade Fury (Shredder)", "arcade_input": "B, B, B, LP", "notes": "Multi-hit anti-air and corner trap; keep tapping LP to extend."},
            {"name": "Blade Swipe", "arcade_input": "B + HP", "notes": "High-damage close-range slash."},
            {"name": "Double Kick", "arcade_input": "HK, HK (Close)", "notes": "Quick two-hit close-range kick combo."},
        ],
        "finishers": [
            {"name": "Blade Decapitation", "type": "fatality", "arcade_input": "B, B, B, B, HP", "distance": "Close", "notes": "Classic Tarkatan blade slice."},
            {"name": "Blade Lift (Impalement)", "type": "fatality", "arcade_input": "B, F, D, F, LP", "distance": "Close", "notes": "Lifts opponent onto blades."},
            {"name": "Present Gift", "type": "friendship", "arcade_input": "U, F, F, HK", "distance": "Anywhere", "notes": "No punch buttons (HP/LP) during the final winning round. Hold BL during U to avoid jumping."},
            {"name": "Babality", "type": "babality", "arcade_input": "F, F, F, HK", "distance": "Anywhere", "notes": "No punch buttons (HP/LP) during the final winning round."},
            {"name": "Stage Fatality", "type": "stage", "arcade_input": "F, F, D, HK", "distance": "Close", "notes": "Works on Pit II and Kombat Tomb."},
        ],
    },
    "jax": {
        "display_name": "Jax",
        "archetype": "Grappler / Powerhouse",
        "difficulty": "Intermediate",
        "bio_tip": "Dominates knockdown pressure with Ground Pound, Gotcha Grab, and Air Back Breaker.",
        "strengths": ["Unblockable Ground Pound forces jumps", "Huge Air Back Breaker damage", "High-priority Energy Wave"],
        "weaknesses": ["Charge-based Ground Pound takes practice", "Large hurtbox"],
        "special_moves": [
            {"name": "Energy Wave", "arcade_input": "F, D, B, HK", "notes": "Fast sonic projectile for mid-screen zoning."},
            {"name": "Gotcha Grab", "arcade_input": "F, F, LP (tap LP repeatedly)", "notes": "Close-range grab delivering multiple rapid punches."},
            {"name": "Ground Pound", "arcade_input": "Hold LK (3 sec), release LK", "notes": "Unblockable ground shockwave; opponent must jump."},
            {"name": "Quad Slam", "arcade_input": "LP (Close, tap HP repeatedly)", "notes": "Multi-slam throw extension."},
            {"name": "Air Back Breaker", "arcade_input": "BL (In air, close)", "notes": "Punishes airborne opponents with massive damage."},
        ],
        "finishers": [
            {"name": "Arm Rip", "type": "fatality", "arcade_input": "Hold BL, F, F, D, F, release BL, LP", "distance": "Sweep", "notes": "Classic Jax signature fatality."},
            {"name": "Head Clap", "type": "fatality", "arcade_input": "Hold LP, F, F, F, release LP", "distance": "Close", "notes": "Charge LP during the walk-up."},
            {"name": "Paper Dolls", "type": "friendship", "arcade_input": "D, D, U, U, LK", "distance": "Anywhere", "notes": "No punch buttons (HP/LP) during the final winning round. Hold BL during U inputs."},
            {"name": "Babality", "type": "babality", "arcade_input": "D, U, D, U, LK", "distance": "Anywhere", "notes": "No punch buttons (HP/LP) during the final winning round. Hold BL during U inputs."},
            {"name": "Stage Fatality", "type": "stage", "arcade_input": "U, U, D, LK", "distance": "Close", "notes": "Hold BL while pressing U, U on Pit II or Kombat Tomb."},
        ],
    },
    "johnny_cage": {
        "display_name": "Johnny Cage",
        "archetype": "Balanced Striker / High-Low Zoner",
        "difficulty": "Beginner-Friendly",
        "bio_tip": "Mixes High and Low Green Bolts with quick Shadow Kicks to punish whiffs.",
        "strengths": ["High & Low fireball mixup", "Shadow Kick punishes recovery frames", "Nut Punch stops rushdown"],
        "weaknesses": ["Shadow Kick is punishable on block", "Predictable anti-air"],
        "special_moves": [
            {"name": "High Green Bolt", "arcade_input": "F, D, B, HP", "notes": "Hits standing and jumping opponents."},
            {"name": "Low Green Bolt", "arcade_input": "F, D, B, LP", "notes": "Low trajectory projectile; mixes up with High Bolt."},
            {"name": "Shadow Kick", "arcade_input": "B, F, LK", "notes": "Fast horizontal dash kick; great whiff punisher."},
            {"name": "Shadow Uppercut", "arcade_input": "B, D, B, HP", "notes": "Rising anti-air uppercut."},
            {"name": "Nut Punch (Low Blow)", "arcade_input": "LP + BL", "notes": "Stuns male fighters (does not hit female fighters in MK2)."},
        ],
        "finishers": [
            {"name": "Torso Rip", "type": "fatality", "arcade_input": "D, D, F, F, LP", "distance": "Close", "notes": "Quick and reliable close-range input."},
            {"name": "Decapitation Uppercut", "type": "fatality", "arcade_input": "F, F, D, U", "distance": "Close", "notes": "Hold D + LP + LK + BL right after for the classic Triple Head Punch secret!"},
            {"name": "Autographed Photo", "type": "friendship", "arcade_input": "D, D, D, D, HK", "distance": "Anywhere", "notes": "No punch buttons (HP/LP) during the final winning round."},
            {"name": "Babality", "type": "babality", "arcade_input": "B, B, B, HK", "distance": "Anywhere", "notes": "No punch buttons (HP/LP) during the final winning round."},
            {"name": "Stage Fatality", "type": "stage", "arcade_input": "D, D, D, HK", "distance": "Close", "notes": "Works on Pit II and Kombat Tomb."},
        ],
    },
    "kitana": {
        "display_name": "Kitana",
        "archetype": "Top-Tier Combo & Air Control",
        "difficulty": "Intermediate",
        "bio_tip": "Fan Lift sets up huge juggle combos and Air Fan Throw dominates vertical space.",
        "strengths": ["Fan Lift creates massive juggles", "Air Fan Throw controls air space", "Fast recovery"],
        "weaknesses": ["Square Wave Punch can be punished if whiffed", "Requires juggle timing"],
        "special_moves": [
            {"name": "Fan Throw", "arcade_input": "F, F, HP + LP", "notes": "Usable on ground or in air; great combo ender."},
            {"name": "Fan Lift", "arcade_input": "B, B, B, HP", "notes": "Suspends opponent mid-air for free jump-kick + Fan Throw combos."},
            {"name": "Square Wave Punch", "arcade_input": "F, D, B, HP", "notes": "Flying aerial punch for escaping corners or punishing fireballs."},
            {"name": "Fan Swipe", "arcade_input": "B + HP", "notes": "Fast close-range anti-air slash."},
        ],
        "finishers": [
            {"name": "Kiss of Death", "type": "fatality", "arcade_input": "Hold LK, F, F, D, F, release LK", "distance": "Close", "notes": "Inflates opponent until they explode."},
            {"name": "Fan Decapitation", "type": "fatality", "arcade_input": "BL, BL, BL, HK", "distance": "Close", "notes": "Tap Block 3 times rapidly then High Kick."},
            {"name": "Birthday Cake", "type": "friendship", "arcade_input": "D, D, D, U, LK", "distance": "Anywhere", "notes": "No punch buttons (HP/LP) during the final winning round. Hold BL during U."},
            {"name": "Babality", "type": "babality", "arcade_input": "D, D, D, LK", "distance": "Anywhere", "notes": "No punch buttons (HP/LP) during the final winning round."},
            {"name": "Stage Fatality", "type": "stage", "arcade_input": "F, D, F, HK", "distance": "Close", "notes": "Works on Pit II and Kombat Tomb."},
        ],
    },
    "kung_lao": {
        "display_name": "Kung Lao",
        "archetype": "Agile Trickster / Anti-Air Master",
        "difficulty": "Intermediate",
        "bio_tip": "Combines Teleport mixups, Dive Kick pressure, and Whirlwind Spin anti-airs.",
        "strengths": ["Teleport escapes zoning", "Dive Kick alters jump arc", "Steerable Hat Throw"],
        "weaknesses": ["Whirlwind Spin whiffs leave openings", "Requires sharp spacing"],
        "special_moves": [
            {"name": "Hat Throw", "arcade_input": "B, F, LP", "notes": "Hold U or D after throwing to angle the hat trajectory."},
            {"name": "Teleport", "arcade_input": "D, U", "notes": "Reappears behind opponent; strong counter to fireball spam."},
            {"name": "Whirlwind Spin", "arcade_input": "U, U, LK (tap LK repeatedly)", "notes": "Hold BL during U, U to spin without jumping."},
            {"name": "Dive Kick", "arcade_input": "D + HK (In air)", "notes": "Fast diagonal dive; great pressure tool."},
        ],
        "finishers": [
            {"name": "Hat Slice", "type": "fatality", "arcade_input": "F, F, F, LK", "distance": "Sweep", "notes": "Slices opponent vertically in half."},
            {"name": "Hat Decapitation", "type": "fatality", "arcade_input": "Hold LP, B, F, release LP (tap U to aim)", "distance": "Full Screen", "notes": "Aim upward with U as the hat approaches the head."},
            {"name": "Rabbit Out of Hat", "type": "friendship", "arcade_input": "B, B, B, D, HK", "distance": "Anywhere", "notes": "No punch buttons (HP/LP) during the final winning round."},
            {"name": "Babality", "type": "babality", "arcade_input": "B, B, F, F, HK", "distance": "Anywhere", "notes": "No punch buttons (HP/LP) during the final winning round."},
            {"name": "Stage Fatality", "type": "stage", "arcade_input": "F, F, F, HP", "distance": "Close", "notes": "Works on Pit II and Kombat Tomb."},
        ],
    },
    "liu_kang": {
        "display_name": "Liu Kang",
        "archetype": "All-Around Rushdown & Zoning Champion",
        "difficulty": "Beginner-Friendly",
        "bio_tip": "Best all-around kit for new players: High, Low, and Air Fireballs plus Flying Kick.",
        "strengths": ["Low Fireball ducks under high projectiles", "Air Fireball controls jumps", "Easy inputs"],
        "weaknesses": ["Blocked Flying Kick eats an uppercut", "Bicycle Kick requires 4-second LK charge"],
        "special_moves": [
            {"name": "High Fireball", "arcade_input": "F, F, HP", "notes": "Can also be thrown in mid-air!"},
            {"name": "Low Fireball", "arcade_input": "F, F, LP", "notes": "Ducks beneath opponent high projectiles while firing."},
            {"name": "Flying Kick", "arcade_input": "F, F, HK", "notes": "Fast full-screen punish; avoid using on blocking foes."},
            {"name": "Bicycle Kick", "arcade_input": "Hold LK (4 sec), release LK", "notes": "Multi-hit rush kick; charge LK while jumping or blocking."},
        ],
        "finishers": [
            {"name": "Dragon Morph", "type": "fatality", "arcade_input": "D, F, B, B, HK", "distance": "Close", "notes": "Transforms into a dragon for the iconic finisher."},
            {"name": "Cartwheel Uppercut", "type": "fatality", "arcade_input": "Hold BL, F, U, B, D, release BL", "distance": "Half Screen", "notes": "Rotate stick 360 degrees away from opponent while holding BL."},
            {"name": "Disco Dance", "type": "friendship", "arcade_input": "F, B, B, B, LK", "distance": "Anywhere", "notes": "No punch buttons (HP/LP) during the final winning round."},
            {"name": "Babality", "type": "babality", "arcade_input": "D, D, F, B, LK", "distance": "Anywhere", "notes": "No punch buttons (HP/LP) during the final winning round."},
            {"name": "Stage Fatality", "type": "stage", "arcade_input": "B, F, F, LK", "distance": "Close", "notes": "Works on Pit II and Kombat Tomb."},
        ],
    },
    "mileena": {
        "display_name": "Mileena",
        "archetype": "Top-Tier Zoner & Mixup Assassin",
        "difficulty": "Intermediate",
        "bio_tip": "Rapid Sai Throws and Ground Roll juggles make Mileena one of MK2's strongest characters.",
        "strengths": ["Fastest chargeable projectile in MK2", "Teleport Kick counters zoning", "Roll starts juggles"],
        "weaknesses": ["Blocked Teleport Kick or Roll is heavily punishable"],
        "special_moves": [
            {"name": "Sai Throw", "arcade_input": "Hold HP (2 sec), release HP", "notes": "Usable on ground or in air; hold HP during blocks to stay loaded."},
            {"name": "Teleport Kick", "arcade_input": "F, F, LK", "notes": "Drops from the sky behind opponent to punish fireballs."},
            {"name": "Ground Roll", "arcade_input": "B, B, D, HK", "notes": "Ducks high attacks and launches opponent for an uppercut or Air Sai."},
        ],
        "finishers": [
            {"name": "Sai Stab Frenzy", "type": "fatality", "arcade_input": "F, B, F, LP", "distance": "Close", "notes": "Rapid close-range sai flurry."},
            {"name": "Man-Eater", "type": "fatality", "arcade_input": "Hold HK (3 sec), release HK", "distance": "Close", "notes": "Charge HK as the final round ends for instant execution."},
            {"name": "Flower Plant", "type": "friendship", "arcade_input": "D, D, D, U, HK", "distance": "Anywhere", "notes": "No punch buttons (HP/LP) during the final winning round. Hold BL during U."},
            {"name": "Babality", "type": "babality", "arcade_input": "D, D, D, HK", "distance": "Anywhere", "notes": "No punch buttons (HP/LP) during the final winning round."},
            {"name": "Stage Fatality", "type": "stage", "arcade_input": "F, D, F, LK", "distance": "Close", "notes": "Works on Pit II and Kombat Tomb."},
        ],
    },
    "raiden": {
        "display_name": "Raiden",
        "archetype": "Teleport Trickster / Corner Punisher",
        "difficulty": "Intermediate",
        "bio_tip": "Uses instant Teleport mind-games and Torpedo punishes to keep opponents guessing.",
        "strengths": ["Instant Teleport punishes projectiles", "Torpedo pushes opponents to corner", "Shock grab"],
        "weaknesses": ["Blocked Torpedo is very unsafe", "Hold-button fatalities need early charge"],
        "special_moves": [
            {"name": "Lightning Bolt", "arcade_input": "D, F, LP", "notes": "Standard horizontal projectile."},
            {"name": "Teleport", "arcade_input": "D, U", "notes": "Instantly warps behind opponent."},
            {"name": "Torpedo (Electric Fly)", "arcade_input": "B, B, F", "notes": "Usable on ground or in air; carries opponent to the corner."},
            {"name": "Electrocution Grab", "arcade_input": "Hold HP (3 sec), release HP (Close)", "notes": "Shocks close opponents for heavy damage."},
        ],
        "finishers": [
            {"name": "Super Electrocution", "type": "fatality", "arcade_input": "Hold LK (5 sec), release LK, tap BL + LK rapidly", "distance": "Close", "notes": "Start holding LK before landing the final hit."},
            {"name": "Exploding Uppercut", "type": "fatality", "arcade_input": "Hold HP (6 sec), release HP", "distance": "Close", "notes": "Charge HP early, walk close, and release."},
            {"name": "Kidd Thunder", "type": "friendship", "arcade_input": "D, B, F, HK", "distance": "Anywhere", "notes": "No punch buttons (HP/LP) during the final winning round."},
            {"name": "Babality", "type": "babality", "arcade_input": "D, D, U, HK", "distance": "Anywhere", "notes": "No punch buttons (HP/LP) during the final winning round. Hold BL during U."},
            {"name": "Stage Fatality", "type": "stage", "arcade_input": "U, U, U, HP", "distance": "Close", "notes": "Hold BL during U, U, U on Pit II or Kombat Tomb."},
        ],
    },
    "reptile": {
        "display_name": "Reptile",
        "archetype": "Setup & Trap Specialist",
        "difficulty": "Advanced",
        "bio_tip": "Slow Force Ball + Acid Spit traps force opponents into uppercuts and slides.",
        "strengths": ["Force Ball launches for big combos", "Fast Slide punishes sweeps", "Invisibility mind-games"],
        "weaknesses": ["Lower raw projectile speed than Liu Kang/Mileena", "Complex setup execution"],
        "special_moves": [
            {"name": "Acid Spit", "arcade_input": "F, F, HP", "notes": "Fast green projectile."},
            {"name": "Force Ball", "arcade_input": "B, B, HP + LP", "notes": "Slow glowing orb that lifts opponents right into an uppercut!"},
            {"name": "Slide", "arcade_input": "B + LP + LK + BL", "notes": "Fast low slide; ducks under high projectiles."},
            {"name": "Invisibility", "arcade_input": "Hold BL, U, U, D, release BL, HP", "notes": "Turns Reptile invisible until hit; required for Hidden Chomp fatality."},
        ],
        "finishers": [
            {"name": "Yummy! (Tongue Decapitation)", "type": "fatality", "arcade_input": "B, B, D, LP", "distance": "Half Screen", "notes": "Removes mask and eats opponent's head from half screen."},
            {"name": "Hidden Chomp (While Invisible)", "type": "fatality", "arcade_input": "F, F, D, HK", "distance": "Close", "notes": "Must activate Invisibility first!"},
            {"name": "Reptile Doll", "type": "friendship", "arcade_input": "B, B, D, LK", "distance": "Anywhere", "notes": "No punch buttons (HP/LP) during the final winning round."},
            {"name": "Babality", "type": "babality", "arcade_input": "D, B, B, LK", "distance": "Anywhere", "notes": "No punch buttons (HP/LP) during the final winning round."},
            {"name": "Stage Fatality", "type": "stage", "arcade_input": "D, F, F, BL", "distance": "Close", "notes": "Works on Pit II and Kombat Tomb."},
        ],
    },
    "scorpion": {
        "display_name": "Scorpion",
        "archetype": "Punish & Mind-Game Ninja",
        "difficulty": "Beginner-Friendly",
        "bio_tip": "Punishes whiffs with Spear ('Get over here!'), Air Throw, and Air Teleport Punch.",
        "strengths": ["Spear guarantees free uppercut or combo", "Air Throw shuts down jump-ins", "Easy finishers"],
        "weaknesses": ["Blocked Spear is heavily punishable", "No traditional fireball"],
        "special_moves": [
            {"name": "Spear", "arcade_input": "B, B, LP", "notes": "Stuns and pulls opponent in for a guaranteed free uppercut!"},
            {"name": "Teleport Punch", "arcade_input": "D, B, HP", "notes": "Usable on ground or in air; wraps around screen edge."},
            {"name": "Leg Takedown (Scissors)", "arcade_input": "F, D, B, LK", "notes": "Low-hitting scissor sweep."},
            {"name": "Air Throw", "arcade_input": "BL (In air, close)", "notes": "Best air-to-air defense in the ninja toolkit."},
        ],
        "finishers": [
            {"name": "Toasty! (Fire Breath)", "type": "fatality", "arcade_input": "Hold BL, U, U, release BL, HP", "distance": "Half Screen", "notes": "Hold BL during U, U to stay grounded. Alt version: Hold BL, D, D, U, U, HP."},
            {"name": "Spear Slice", "type": "fatality", "arcade_input": "Hold HP, D, F, F, F, release HP", "distance": "Close", "notes": "Hold HP while stepping close, then release."},
            {"name": "Scorpion Doll", "type": "friendship", "arcade_input": "B, B, D, HK", "distance": "Anywhere", "notes": "No punch buttons (HP/LP) during the final winning round."},
            {"name": "Babality", "type": "babality", "arcade_input": "D, B, B, HK", "distance": "Anywhere", "notes": "No punch buttons (HP/LP) during the final winning round."},
            {"name": "Stage Fatality", "type": "stage", "arcade_input": "D, F, F, BL", "distance": "Close", "notes": "Works on Pit II and Kombat Tomb."},
        ],
    },
    "shang_tsung": {
        "display_name": "Shang Tsung",
        "archetype": "Zoner & Shapeshifter",
        "difficulty": "Advanced",
        "bio_tip": "Controls full screen with 1-, 2-, or 3-Skull Fireballs and morphs into counter-picks mid-round.",
        "strengths": ["Triple Skull pressures full screen", "Can morph into all 11 other fighters", "Three unique fatalities"],
        "weaknesses": ["Triple Skull has longer recovery if jumped", "High execution ceiling for morph combos"],
        "special_moves": [
            {"name": "1 Flaming Skull", "arcade_input": "B, B, HP", "notes": "Fast single projectile."},
            {"name": "2 Flaming Skulls", "arcade_input": "B, B, F, HP", "notes": "Medium burst; catches late jumps."},
            {"name": "3 Flaming Skulls", "arcade_input": "B, B, F, F, HP", "notes": "Heavy chip damage and corner lockdown."},
        ],
        "morphs": [
            {"name": "Morph: Baraka", "arcade_input": "D, D, LK", "notes": "Transform into Baraka temporarily."},
            {"name": "Morph: Jax", "arcade_input": "D, F, B, HK", "notes": "Transform into Jax temporarily."},
            {"name": "Morph: Johnny Cage", "arcade_input": "B, B, D, LP", "notes": "Transform into Johnny Cage temporarily."},
            {"name": "Morph: Kitana", "arcade_input": "BL, BL, BL", "notes": "Tap Block 3 times rapidly."},
            {"name": "Morph: Kung Lao", "arcade_input": "B, D, B, HK", "notes": "Transform into Kung Lao temporarily."},
            {"name": "Morph: Liu Kang", "arcade_input": "B, F, F, BL", "notes": "Transform into Liu Kang temporarily."},
            {"name": "Morph: Mileena", "arcade_input": "Hold HP (2 sec), release HP", "notes": "Transform into Mileena temporarily."},
            {"name": "Morph: Raiden", "arcade_input": "D, B, F, LK", "notes": "Transform into Raiden temporarily."},
            {"name": "Morph: Reptile", "arcade_input": "Hold BL, U, D, release BL, HP", "notes": "Transform into Reptile temporarily."},
            {"name": "Morph: Scorpion", "arcade_input": "Hold BL, U, U, release BL", "notes": "Transform into Scorpion temporarily."},
            {"name": "Morph: Sub-Zero", "arcade_input": "F, D, F, HP", "notes": "Transform into Sub-Zero temporarily."},
        ],
        "finishers": [
            {"name": "Inner Ear / Soul Explosion", "type": "fatality", "arcade_input": "Hold HK (2 sec), release HK", "distance": "Sweep", "notes": "Simplest fatality in MK2 to remember."},
            {"name": "Soul Steal", "type": "fatality", "arcade_input": "Hold BL, U, D, U, release BL, LK", "distance": "Close", "notes": "Drains opponent's soul at close range."},
            {"name": "Kintaro Morph", "type": "fatality", "arcade_input": "Hold LP (30 sec during match), release LP", "distance": "Sweep", "notes": "Hold LP starting mid-round through the Finish Him screen!"},
            {"name": "Rainbow", "type": "friendship", "arcade_input": "B, B, D, F, HK", "distance": "Anywhere", "notes": "No punch buttons (HP/LP) during the final winning round."},
            {"name": "Babality", "type": "babality", "arcade_input": "B, F, D, HK", "distance": "Anywhere", "notes": "No punch buttons (HP/LP) during the final winning round."},
            {"name": "Stage Fatality", "type": "stage", "arcade_input": "Hold BL, D, D, U, release BL, D", "distance": "Close", "notes": "Works on Pit II and Kombat Tomb."},
        ],
    },
    "sub_zero": {
        "display_name": "Sub-Zero",
        "archetype": "Space Control & Freeze Trap Specialist",
        "difficulty": "Beginner-Friendly",
        "bio_tip": "Controls pace with Ice Ball, traps rushers with Ground Freeze, and punishes high fireballs with Slide.",
        "strengths": ["Ice Freeze guarantees free combo", "Slide ducks high fireballs", "Ground Freeze creates corner traps"],
        "weaknesses": ["Double-freezing an already frozen opponent freezes Sub-Zero!", "Blocked Slide is punishable"],
        "special_moves": [
            {"name": "Ice Freeze (Ice Ball)", "arcade_input": "D, F, LP", "notes": "Freezes opponent for a free jump-kick/uppercut. Never freeze a frozen opponent twice!"},
            {"name": "Ground Freeze (Ice Puddle)", "arcade_input": "D, B, LK", "notes": "Makes the floor slippery so rushing opponents slide helplessly."},
            {"name": "Slide", "arcade_input": "B + LP + LK + BL", "notes": "Ducks under high projectiles and knocks opponent down."},
        ],
        "finishers": [
            {"name": "Deep Freeze & Shatter (2-Part)", "type": "fatality", "arcade_input": "Part 1 (Sweep): F, F, D, HK  |  Part 2 (Close): F, D, F, F, HP", "distance": "Sweep then Close", "notes": "First freeze them at Sweep distance, then walk Close and uppercut-shatter!"},
            {"name": "Ice Grenade", "type": "fatality", "arcade_input": "Hold LP, B, B, D, F, release LP", "distance": "Full Screen", "notes": "Stand a full screen away and charge LP."},
            {"name": "Sub-Zero Doll", "type": "friendship", "arcade_input": "B, B, D, HK", "distance": "Anywhere", "notes": "No punch buttons (HP/LP) during the final winning round."},
            {"name": "Babality", "type": "babality", "arcade_input": "D, B, B, HK", "distance": "Anywhere", "notes": "No punch buttons (HP/LP) during the final winning round."},
            {"name": "Stage Fatality", "type": "stage", "arcade_input": "D, F, F, BL", "distance": "Close", "notes": "Works on Pit II and Kombat Tomb."},
        ],
    },
}

# Friendly aliases so players can type "subzero", "cage", "liu", "shang", etc.
FIGHTER_ALIASES: dict[str, str] = {
    "baraka": "baraka",
    "jax": "jax",
    "jackson briggs": "jax",
    "johnny": "johnny_cage",
    "cage": "johnny_cage",
    "johnny cage": "johnny_cage",
    "johnny_cage": "johnny_cage",
    "kitana": "kitana",
    "kung lao": "kung_lao",
    "kung_lao": "kung_lao",
    "kunglao": "kung_lao",
    "lao": "kung_lao",
    "liu kang": "liu_kang",
    "liu_kang": "liu_kang",
    "liukang": "liu_kang",
    "liu": "liu_kang",
    "mileena": "mileena",
    "raiden": "raiden",
    "rayden": "raiden",
    "reptile": "reptile",
    "scorpion": "scorpion",
    "shang tsung": "shang_tsung",
    "shang_tsung": "shang_tsung",
    "shangtsung": "shang_tsung",
    "shang": "shang_tsung",
    "sub-zero": "sub_zero",
    "sub zero": "sub_zero",
    "sub_zero": "sub_zero",
    "subzero": "sub_zero",
}

_TOKEN_PATTERN = re.compile(r"\b(HP|LP|HK|LK|BL|F|B|D|U)\b")


def normalize_fighter_name(raw_name: str) -> str | None:
    """Resolve user-provided fighter name or alias to canonical fighter ID."""
    cleaned = re.sub(r"[^a-z0-9\s_-]", "", raw_name.strip().lower())
    cleaned = re.sub(r"\s+", " ", cleaned)
    return FIGHTER_ALIASES.get(cleaned)


def translate_arcade_notation(arcade_notation: str, platform: str) -> str:
    """Translate canonical arcade move notation into the requested controller layout."""
    platform_key = platform.strip().lower()
    mapping = CONTROLLER_MAPS.get(platform_key)
    if mapping is None:
        raise ValueError(f"Unsupported platform '{platform}'.")
    if platform_key == "arcade":
        return arcade_notation

    def _replace(match: re.Match[str]) -> str:
        token = match.group(1)
        return mapping.get(token, token)

    return _TOKEN_PATTERN.sub(_replace, arcade_notation)
