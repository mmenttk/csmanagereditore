"""CS2 Weapon Spreadsheet CSV -> CS Manager (v1.12011) weapons.json converter & presets."""

from __future__ import annotations

import copy
import csv
import io
import math
import re
from typing import Any

# Canonical 28-weapon registry matching CS Manager IDs 1..28 and TESTER/workshop packs.
# Weapon.type enum in Assembly-CSharp.dll: 0=Pistol, 1=SMG, 2=Rifle, 3=Sniper
# Weapon.availability enum: 0=T-Only, 1=CT-Only, 2=Both
CANONICAL_WEAPONS_META: dict[int, dict[str, Any]] = {
    1:  {"customName": "Glock-18",      "csvKey": "Glock-18",               "type": 0, "availability": 0, "tier": 1, "reloadTime": 2, "weaponSoundKey": "cs2_glock_fire",         "iconName": "cs2_glock_default",         "scale": 0.40},
    2:  {"customName": "USP-S",         "csvKey": "USP-S (no silencer)",    "type": 0, "availability": 1, "tier": 1, "reloadTime": 2, "weaponSoundKey": "cs2_usp_silencer_fire",  "iconName": "cs2_usp_silencer_default",  "scale": 0.40, "variantKey": "USP-S (silencer)"},
    3:  {"customName": "P250",          "csvKey": "P250",                   "type": 0, "availability": 2, "tier": 2, "reloadTime": 2, "weaponSoundKey": "cs2_p250_fire",          "iconName": "cs2_p250_default",          "scale": 0.40},
    4:  {"customName": "Desert Eagle",  "csvKey": "Desert Eagle",           "type": 0, "availability": 2, "tier": 2, "reloadTime": 2, "weaponSoundKey": "cs2_deagle_fire",        "iconName": "cs2_deagle_default",        "scale": 0.40},
    5:  {"customName": "MAC-10",        "csvKey": "MAC-10",                 "type": 1, "availability": 0, "tier": 3, "reloadTime": 3, "weaponSoundKey": "cs2_mac10_fire",         "iconName": "cs2_mac10_default",         "scale": 0.45},
    6:  {"customName": "MP9",           "csvKey": "MP9",                    "type": 1, "availability": 1, "tier": 3, "reloadTime": 2, "weaponSoundKey": "cs2_mp9_fire",           "iconName": "cs2_mp9_default",           "scale": 0.45},
    7:  {"customName": "FAMAS",         "csvKey": "FAMAS",                  "type": 2, "availability": 1, "tier": 4, "reloadTime": 3, "weaponSoundKey": "cs2_famas_fire",         "iconName": "cs2_famas_default",         "scale": 0.60},
    8:  {"customName": "M4A1-S",        "csvKey": "M4A1-S (no silencer)",   "type": 2, "availability": 1, "tier": 5, "reloadTime": 3, "weaponSoundKey": "cs2_m4a1_silencer_fire", "iconName": "cs2_m4a1_silencer_default", "scale": 0.60, "variantKey": "M4A1-S (silencer)"},
    9:  {"customName": "Galil AR",      "csvKey": "Galil AR",               "type": 2, "availability": 0, "tier": 4, "reloadTime": 3, "weaponSoundKey": "cs2_galilar_fire",       "iconName": "cs2_galilar_default",       "scale": 0.60},
    10: {"customName": "AK-47",         "csvKey": "AK-47",                  "type": 2, "availability": 0, "tier": 5, "reloadTime": 2, "weaponSoundKey": "cs2_ak47_fire",          "iconName": "cs2_ak47_default",          "scale": 0.60},
    11: {"customName": "SSG 08",        "csvKey": "SSG 08",                 "type": 3, "availability": 2, "tier": 4, "reloadTime": 4, "weaponSoundKey": "cs2_ssg08_fire",         "iconName": "cs2_ssg08_default",         "scale": 0.70, "variantKey": "SSG 08 (scoped)"},
    12: {"customName": "AWP",           "csvKey": "AWP",                    "type": 3, "availability": 2, "tier": 6, "reloadTime": 4, "weaponSoundKey": "cs2_awp_fire",           "iconName": "cs2_awp_default",           "scale": 0.70, "variantKey": "AWP (scoped)"},
    13: {"customName": "AUG",           "csvKey": "AUG",                    "type": 2, "availability": 1, "tier": 4, "reloadTime": 4, "weaponSoundKey": "cs2_aug_fire",           "iconName": "cs2_aug_default",           "scale": 0.60, "variantKey": "AUG (scoped)"},
    14: {"customName": "CZ75-Auto",     "csvKey": "CZ75 Auto",              "type": 0, "availability": 2, "tier": 2, "reloadTime": 3, "weaponSoundKey": "cs2_cz75a_fire",         "iconName": "cs2_cz75a_default",         "scale": 0.40},
    15: {"customName": "Dual Berettas", "csvKey": "Dual Berettas",          "type": 0, "availability": 2, "tier": 2, "reloadTime": 4, "weaponSoundKey": "cs2_elite_fire",         "iconName": "cs2_elite_default",         "scale": 0.40},
    16: {"customName": "Five-SeveN",    "csvKey": "Five-SeveN",             "type": 0, "availability": 1, "tier": 2, "reloadTime": 2, "weaponSoundKey": "cs2_fiveseven_fire",     "iconName": "cs2_fiveseven_default",     "scale": 0.40},
    17: {"customName": "G3SG1",         "csvKey": "G3SG1",                  "type": 3, "availability": 0, "tier": 5, "reloadTime": 5, "weaponSoundKey": "cs2_g3sg1_fire",         "iconName": "cs2_g3sg1_default",         "scale": 0.70, "variantKey": "G3SG1 (scoped)"},
    18: {"customName": "M4A4",          "csvKey": "M4A4",                   "type": 2, "availability": 1, "tier": 5, "reloadTime": 3, "weaponSoundKey": "cs2_m4a1_fire",          "iconName": "cs2_m4a1_default",          "scale": 0.60},
    19: {"customName": "MP5-SD",        "csvKey": "MP5-SD",                 "type": 1, "availability": 2, "tier": 3, "reloadTime": 3, "weaponSoundKey": "cs2_mp5sd_fire",         "iconName": "cs2_mp5sd_default",         "scale": 0.45},
    20: {"customName": "MP7",           "csvKey": "MP7",                    "type": 1, "availability": 2, "tier": 3, "reloadTime": 3, "weaponSoundKey": "cs2_mp7_fire",           "iconName": "cs2_mp7_default",           "scale": 0.45},
    21: {"customName": "P2000",         "csvKey": "P2000",                  "type": 0, "availability": 1, "tier": 1, "reloadTime": 2, "weaponSoundKey": "cs2_hkp2000_fire",       "iconName": "cs2_hkp2000_default",       "scale": 0.40},
    22: {"customName": "P90",           "csvKey": "P90",                    "type": 1, "availability": 2, "tier": 3, "reloadTime": 3, "weaponSoundKey": "cs2_p90_fire",           "iconName": "cs2_p90_default",           "scale": 0.45},
    23: {"customName": "PP-Bizon",      "csvKey": "PP-Bizon",               "type": 1, "availability": 2, "tier": 3, "reloadTime": 2, "weaponSoundKey": "cs2_bizon_fire",         "iconName": "cs2_bizon_default",         "scale": 0.45},
    24: {"customName": "R8 Revolver",   "csvKey": "R8 Revolver",            "type": 0, "availability": 2, "tier": 2, "reloadTime": 2, "weaponSoundKey": "cs2_revolver_fire",      "iconName": "cs2_revolver_default",      "scale": 0.40},
    25: {"customName": "SCAR-20",       "csvKey": "SCAR-20",                "type": 3, "availability": 1, "tier": 5, "reloadTime": 3, "weaponSoundKey": "cs2_scar20_fire",        "iconName": "cs2_scar20_default",        "scale": 0.70, "variantKey": "SCAR-20 (scoped)"},
    26: {"customName": "SG 553",        "csvKey": "SG 553",                 "type": 2, "availability": 0, "tier": 4, "reloadTime": 3, "weaponSoundKey": "cs2_sg556_fire",         "iconName": "cs2_sg556_default",         "scale": 0.60, "variantKey": "SG 553 (scoped)"},
    27: {"customName": "Tec-9",         "csvKey": "Tec-9",                  "type": 0, "availability": 0, "tier": 2, "reloadTime": 3, "weaponSoundKey": "cs2_tec9_fire",          "iconName": "cs2_tec9_default",          "scale": 0.40},
    28: {"customName": "UMP-45",        "csvKey": "UMP-45",                 "type": 1, "availability": 2, "tier": 3, "reloadTime": 3, "weaponSoundKey": "cs2_ump45_fire",         "iconName": "cs2_ump45_default",         "scale": 0.45},
}

DEFAULT_SKIN_PREFIX: dict[int, list[str]] = {
    1:  ["cs2_glock_default_0", "cs2_glock_candy_apple_3"],
    2:  ["cs2_usp_silencer_default_0", "cs2_usp_silencer_kill_confirmed_504", "cs2_usp_silencer_printstream_1142"],
    3:  ["cs2_p250_default_0", "cs2_p250_muertos_404"],
    4:  ["cs2_deagle_default_0", "cs2_deagle_printstream_962", "cs2_deagle_blaze_37"],
    5:  ["cs2_mac10_default_0", "cs2_mac10_disco_tech_947"],
    6:  ["cs2_mp9_default_0", "cs2_mp9_food_chain_1037"],
    7:  ["cs2_famas_default_0", "cs2_famas_commemoration_919"],
    8:  ["cs2_m4a1_silencer_default_0", "cs2_m4a1_silencer_printstream_984", "cs2_m4a1_silencer_fade_1177"],
    9:  ["cs2_galilar_default_0", "cs2_galilar_eco_428", "cs2_galilar_chromatic_aberration_1038"],
    10: ["cs2_ak47_bloodsport_639", "cs2_ak47_inheritance_1171", "cs2_ak47_redline_282", "cs2_ak47_fire_serpent_180", "cs2_ak47_vulcan_302"],
    11: ["cs2_ssg08_default_0", "cs2_ssg08_dragonfire_624"],
    12: ["cs2_awp_asiimov_279", "cs2_awp_graphite_212", "cs2_awp_printstream_1206", "cs2_awp_dragon_lore_344", "cs2_awp_queen_s_gambit_1422"],
    13: ["cs2_aug_default_0", "cs2_aug_creep_1362"],
    14: ["cs2_cz75a_default_0", "cs2_cz75a_xiangliu_643"],
    15: ["cs2_elite_default_0", "cs2_elite_melondrama_1126"],
    16: ["cs2_fiveseven_default_0", "cs2_fiveseven_scrawl_1128"],
    17: ["cs2_g3sg1_default_0", "cs2_g3sg1_dream_glade_1129"],
    18: ["cs2_m4a1_default_0", "cs2_m4a1_temukau_1228"],
    19: ["cs2_mp5sd_default_0", "cs2_mp5sd_dirt_drop_753"],
    20: ["cs2_mp7_default_0", "cs2_mp7_fade_752"],
    21: ["cs2_hkp2000_default_0", "cs2_hkp2000_lifted_spirits_1138"],
    22: ["cs2_p90_default_0", "cs2_p90_neoqueen_1233"],
    23: ["cs2_bizon_default_0", "cs2_bizon_space_cat_1125"],
    24: ["cs2_revolver_default_0", "cs2_revolver_mauve_aside_1389"],
    25: ["cs2_scar20_default_0", "cs2_scar20_contractor_46"],
    26: ["cs2_sg556_default_0", "cs2_sg556_cyberforce_1234"],
    27: ["cs2_tec9_default_0", "cs2_tec9_fuel_injector_614"],
    28: ["cs2_ump45_default_0", "cs2_ump45_blaze_37"],
}

# March 18, 2026 CS2 Weapon Spreadsheet parsed baseline (embedded fallback so presets work without CSV upload)
# Tuple: (price, killReward, damage, armorPen, falloff500u, hsMult, rpm, ammo, accStand, accVariant, inaccStand, inaccRun, recTimeStand, recoilAmt, recoilAmtVar)
CS2_SPREADSHEET_MARCH_2026: dict[int, dict[str, Any]] = {
    1:  {"price": 200,  "killReward": 300, "damage": 30,  "armorPen": 0.470,  "falloff": 0.15, "hs": 4.000, "rpm": 400.00, "ammo": 20, "accStand": 20.05, "accScope": 20.05, "inaccStand": 7.60,  "inaccRun": 17.60,  "recStand": 0.200000, "recoilAmt": 18.0},
    2:  {"price": 200,  "killReward": 300, "damage": 35,  "armorPen": 0.505,  "falloff": 0.09, "hs": 4.000, "rpm": 352.94, "ammo": 12, "accStand": 20.59, "accScope": 23.81, "inaccStand": 7.40,  "inaccRun": 20.27,  "recStand": 0.349532, "recoilAmt": 23.0},
    3:  {"price": 300,  "killReward": 300, "damage": 38,  "armorPen": 0.640,  "falloff": 0.10, "hs": 4.000, "rpm": 400.00, "ammo": 13, "accStand": 13.73, "accScope": 13.73, "inaccStand": 11.10, "inaccRun": 31.10,  "recStand": 0.345388, "recoilAmt": 26.0},
    4:  {"price": 700,  "killReward": 300, "damage": 53,  "armorPen": 0.932,  "falloff": 0.15, "hs": 3.900, "rpm": 266.67, "ammo": 7,  "accStand": 24.58, "accScope": 24.58, "inaccStand": 6.20,  "inaccRun": 54.30,  "recStand": 0.811200, "recoilAmt": 48.2},
    5:  {"price": 1050, "killReward": 600, "damage": 29,  "armorPen": 0.575,  "falloff": 0.20, "hs": 4.000, "rpm": 800.00, "ammo": 30, "accStand": 10.96, "accScope": 10.96, "inaccStand": 13.90, "inaccRun": 27.89,  "recStand": 0.399729, "recoilAmt": 18.0},
    6:  {"price": 1250, "killReward": 600, "damage": 26,  "armorPen": 0.600,  "falloff": 0.13, "hs": 4.000, "rpm": 857.14, "ammo": 30, "accStand": 15.88, "accScope": 15.88, "inaccStand": 9.60,  "inaccRun": 38.64,  "recStand": 0.257890, "recoilAmt": 21.0},
    7:  {"price": 1950, "killReward": 300, "damage": 30,  "armorPen": 0.700,  "falloff": 0.04, "hs": 4.000, "rpm": 666.67, "ammo": 25, "accStand": 18.61, "accScope": 18.61, "inaccStand": 8.19,  "inaccRun": 107.53, "recStand": 0.250000, "recoilAmt": 20.0},
    8:  {"price": 2900, "killReward": 300, "damage": 38,  "armorPen": 0.700,  "falloff": 0.06, "hs": 3.475, "rpm": 600.00, "ammo": 20, "accStand": 27.71, "accScope": 28.22, "inaccStand": 5.50,  "inaccRun": 127.40, "recStand": 0.338941, "recoilAmt": 21.0},
    9:  {"price": 1800, "killReward": 300, "damage": 30,  "armorPen": 0.775,  "falloff": 0.02, "hs": 4.000, "rpm": 666.67, "ammo": 35, "accStand": 16.26, "accScope": 16.26, "inaccStand": 9.37,  "inaccRun": 132.93, "recStand": 0.300000, "recoilAmt": 21.0},
    10: {"price": 2700, "killReward": 300, "damage": 36,  "armorPen": 0.775,  "falloff": 0.02, "hs": 4.000, "rpm": 600.00, "ammo": 30, "accStand": 21.74, "accScope": 21.74, "inaccStand": 7.01,  "inaccRun": 182.07, "recStand": 0.368000, "recoilAmt": 30.0},
    11: {"price": 1700, "killReward": 300, "damage": 88,  "armorPen": 0.850,  "falloff": 0.02, "hs": 4.000, "rpm": 48.00,  "ammo": 10, "accStand": 4.77,  "accScope": 47.18, "inaccStand": 31.98, "inaccRun": 126.68, "recStand": 0.142096, "recoilAmt": 33.0},
    12: {"price": 4750, "killReward": 100, "damage": 115, "armorPen": 0.975,  "falloff": 0.01, "hs": 4.000, "rpm": 41.24,  "ammo": 5,  "accStand": 1.88,  "accScope": 69.27, "inaccStand": 81.00, "inaccRun": 178.68, "recStand": 0.345390, "recoilAmt": 78.0},
    13: {"price": 3300, "killReward": 300, "damage": 28,  "armorPen": 0.900,  "falloff": 0.02, "hs": 4.000, "rpm": 600.00, "ammo": 30, "accStand": 28.22, "accScope": 38.29, "inaccStand": 5.40,  "inaccRun": 109.43, "recStand": 0.429727, "recoilAmt": 16.0},
    14: {"price": 500,  "killReward": 300, "damage": 31,  "armorPen": 0.7765, "falloff": 0.15, "hs": 4.000, "rpm": 600.00, "ammo": 12, "accStand": 11.35, "accScope": 11.35, "inaccStand": 13.43, "inaccRun": 26.84,  "recStand": 0.242500, "recoilAmt": 31.0},
    15: {"price": 300,  "killReward": 300, "damage": 38,  "armorPen": 0.575,  "falloff": 0.21, "hs": 4.000, "rpm": 500.00, "ammo": 30, "accStand": 16.93, "accScope": 16.93, "inaccStand": 9.00,  "inaccRun": 26.85,  "recStand": 0.524989, "recoilAmt": 27.0},
    16: {"price": 500,  "killReward": 300, "damage": 32,  "armorPen": 0.9115, "falloff": 0.19, "hs": 4.000, "rpm": 400.00, "ammo": 20, "accStand": 13.73, "accScope": 13.73, "inaccStand": 11.10, "inaccRun": 51.10,  "recStand": 0.200000, "recoilAmt": 25.0},
    17: {"price": 5000, "killReward": 300, "damage": 80,  "armorPen": 0.825,  "falloff": 0.02, "hs": 4.000, "rpm": 240.00, "ammo": 20, "accStand": 5.84,  "accScope": 66.26, "inaccStand": 26.10, "inaccRun": 152.78, "recStand": 0.544331, "recoilAmt": 30.0},
    18: {"price": 2900, "killReward": 300, "damage": 33,  "armorPen": 0.700,  "falloff": 0.03, "hs": 4.000, "rpm": 666.67, "ammo": 30, "accStand": 27.71, "accScope": 27.71, "inaccStand": 5.50,  "inaccRun": 143.38, "recStand": 0.338941, "recoilAmt": 23.0},
    19: {"price": 1400, "killReward": 600, "damage": 28,  "armorPen": 0.625,  "falloff": 0.13, "hs": 4.000, "rpm": 750.00, "ammo": 30, "accStand": 14.38, "accScope": 14.38, "inaccStand": 10.60, "inaccRun": 40.60,  "recStand": 0.437491, "recoilAmt": 16.0},
    20: {"price": 1400, "killReward": 600, "damage": 30,  "armorPen": 0.625,  "falloff": 0.13, "hs": 4.000, "rpm": 750.00, "ammo": 30, "accStand": 14.38, "accScope": 14.38, "inaccStand": 10.60, "inaccRun": 30.46,  "recStand": 0.437491, "recoilAmt": 16.0},
    21: {"price": 200,  "killReward": 300, "damage": 35,  "armorPen": 0.505,  "falloff": 0.09, "hs": 4.000, "rpm": 352.94, "ammo": 13, "accStand": 22.09, "accScope": 22.09, "inaccStand": 6.90,  "inaccRun": 19.90,  "recStand": 0.349532, "recoilAmt": 26.0},
    22: {"price": 2350, "killReward": 300, "damage": 26,  "armorPen": 0.690,  "falloff": 0.14, "hs": 4.000, "rpm": 857.14, "ammo": 50, "accStand": 10.40, "accScope": 10.40, "inaccStand": 14.65, "inaccRun": 45.65,  "recStand": 0.372098, "recoilAmt": 16.0},
    23: {"price": 1300, "killReward": 600, "damage": 27,  "armorPen": 0.630,  "falloff": 0.20, "hs": 4.000, "rpm": 750.00, "ammo": 64, "accStand": 10.16, "accScope": 10.16, "inaccStand": 15.00, "inaccRun": 42.57,  "recStand": 0.331572, "recoilAmt": 18.0},
    24: {"price": 600,  "killReward": 300, "damage": 86,  "armorPen": 0.932,  "falloff": 0.06, "hs": 4.000, "rpm": 120.00, "ammo": 8,  "accStand": 30.00, "accScope": 30.00, "inaccStand": 6.20,  "inaccRun": 24.52,  "recStand": 0.900000, "recoilAmt": 20.0},
    25: {"price": 5000, "killReward": 300, "damage": 80,  "armorPen": 0.825,  "falloff": 0.02, "hs": 4.000, "rpm": 240.00, "ammo": 20, "accStand": 5.84,  "accScope": 66.26, "inaccStand": 26.10, "inaccRun": 152.78, "recStand": 0.544331, "recoilAmt": 31.0},
    26: {"price": 3000, "killReward": 300, "damage": 30,  "armorPen": 1.000,  "falloff": 0.02, "hs": 4.000, "rpm": 545.45, "ammo": 30, "accStand": 23.78, "accScope": 37.08, "inaccStand": 6.41,  "inaccRun": 140.12, "recStand": 0.452886, "recoilAmt": 19.0},
    27: {"price": 500,  "killReward": 300, "damage": 33,  "armorPen": 0.906,  "falloff": 0.21, "hs": 4.000, "rpm": 500.00, "ammo": 18, "accStand": 22.09, "accScope": 22.09, "inaccStand": 6.90,  "inaccRun": 10.71,  "recStand": 0.391000, "recoilAmt": 23.0},
    28: {"price": 1200, "killReward": 600, "damage": 35,  "armorPen": 0.650,  "falloff": 0.25, "hs": 4.000, "rpm": 666.67, "ammo": 25, "accStand": 10.56, "accScope": 10.56, "inaccStand": 14.43, "inaccRun": 43.19,  "recStand": 0.349993, "recoilAmt": 23.0},
}

# Engine-calibrated overrides for CS2 Pro Calibrated conversion.
# Fixes CS Manager v1.12011 engine traps:
# - Snipers need accuracy >= 46 so 2D AWPers hold long angles (acc/2 = 23-27u) & don't stall on Shot#2 in GetShootingScore
# - Bolt snipers need low recoilIncreasePerShot (0.14-0.18) because GetRecoilFromShooting doesn't reset until AFTER shotInterval
# - AWP shotInterval 1.18s allows up to 3 shots inside QuickSim's 3.0625s fight loop; killReward 200 helps AWP economy
# - SCAR-20/G3SG1 priced $4750 so SetPlayerPurchaseBudget threshold doesn't shift +$250 above AWP
# - movingAccuracyPenalty capped <= 0.86 so slight counter-strafe residue doesn't zero hit chance via (1 - mov * movP * 1.1)
CALIBRATED_STAT_OVERRIDES: dict[int, dict[str, Any]] = {
    1:  {"price": 0,    "accuracy": 24.5, "movP": 0.28, "recoilInc": 0.24}, # Glock-18 (starter)
    2:  {"price": 0,    "accuracy": 27.5, "movP": 0.30, "recoilInc": 0.23}, # USP-S (silenced starter)
    3:  {"price": 300,  "accuracy": 24.5, "movP": 0.32, "recoilInc": 0.26}, # P250
    4:  {"price": 700,  "accuracy": 30.5, "movP": 0.56, "recoilInc": 0.45}, # Desert Eagle
    5:  {"price": 1050, "accuracy": 16.5, "movP": 0.26, "recoilInc": 0.18}, # MAC-10
    6:  {"price": 1250, "accuracy": 19.5, "movP": 0.36, "recoilInc": 0.19}, # MP9
    7:  {"price": 1950, "accuracy": 23.5, "movP": 0.74, "recoilInc": 0.20}, # FAMAS
    8:  {"price": 2900, "accuracy": 31.0, "movP": 0.78, "recoilInc": 0.21}, # M4A1-S (silenced)
    9:  {"price": 1800, "accuracy": 22.5, "movP": 0.78, "recoilInc": 0.21}, # Galil AR
    10: {"price": 2700, "accuracy": 27.5, "movP": 0.86, "recoilInc": 0.28}, # AK-47
    11: {"price": 1700, "accuracy": 46.0, "movP": 0.62, "recoilInc": 0.14, "shotInterval": 1.05, "tier": 4}, # SSG 08 (Scout)
    12: {"price": 4750, "accuracy": 54.0, "movP": 0.82, "recoilInc": 0.18, "shotInterval": 1.18, "killReward": 200, "tier": 6}, # AWP
    13: {"price": 3300, "accuracy": 33.0, "movP": 0.82, "recoilInc": 0.22}, # AUG (scoped)
    14: {"price": 500,  "accuracy": 21.5, "movP": 0.30, "recoilInc": 0.30}, # CZ75-Auto
    15: {"price": 300,  "accuracy": 22.5, "movP": 0.40, "recoilInc": 0.25}, # Dual Berettas
    16: {"price": 500,  "accuracy": 25.0, "movP": 0.48, "recoilInc": 0.25}, # Five-SeveN
    17: {"price": 4750, "accuracy": 50.0, "movP": 0.84, "recoilInc": 0.26, "tier": 5}, # G3SG1 (scoped)
    18: {"price": 2900, "accuracy": 30.0, "movP": 0.82, "recoilInc": 0.23}, # M4A4
    19: {"price": 1400, "accuracy": 18.0, "movP": 0.34, "recoilInc": 0.16}, # MP5-SD
    20: {"price": 1400, "accuracy": 18.0, "movP": 0.28, "recoilInc": 0.16}, # MP7
    21: {"price": 0,    "accuracy": 26.5, "movP": 0.32, "recoilInc": 0.25}, # P2000 (CT starter alt)
    22: {"price": 2350, "accuracy": 16.5, "movP": 0.48, "recoilInc": 0.16}, # P90
    23: {"price": 1300, "accuracy": 15.5, "movP": 0.42, "recoilInc": 0.18, "killReward": 600, "tier": 3}, # PP-Bizon
    24: {"price": 600,  "accuracy": 30.0, "movP": 0.50, "recoilInc": 0.40, "shotInterval": 0.50}, # R8 Revolver
    25: {"price": 4750, "accuracy": 50.0, "movP": 0.84, "recoilInc": 0.26, "tier": 5}, # SCAR-20 (scoped)
    26: {"price": 3000, "accuracy": 32.0, "movP": 0.80, "recoilInc": 0.25}, # SG 553 (scoped)
    27: {"price": 500,  "accuracy": 26.5, "movP": 0.18, "recoilInc": 0.23}, # Tec-9
    28: {"price": 1200, "accuracy": 16.0, "movP": 0.45, "recoilInc": 0.23}, # UMP-45
}

# Vanilla CS Manager 1.12011 default 12 weapons (verified from officialtest.json)
VANILLA_12_WEAPONS: dict[int, dict[str, Any]] = {
    1:  {"price": 0,    "damage": 30,  "hsMultiplier": 4.0, "armorMultiplier": 0.470, "accuracy": 24.0, "movingAccuracyPenalty": 0.30, "recoilIncreasePerShot": 0.30, "recoilResetTime": 0.20, "shotInterval": 0.15, "damageDropOffPerUnitOfDistance": 0.0125, "ammo": 20, "killReward": 300, "tier": 1},
    2:  {"price": 0,    "damage": 35,  "hsMultiplier": 4.0, "armorMultiplier": 0.505, "accuracy": 26.0, "movingAccuracyPenalty": 0.38, "recoilIncreasePerShot": 0.35, "recoilResetTime": 0.34, "shotInterval": 0.17, "damageDropOffPerUnitOfDistance": 0.0091, "ammo": 12, "killReward": 300, "tier": 1},
    3:  {"price": 300,  "damage": 38,  "hsMultiplier": 4.0, "armorMultiplier": 0.640, "accuracy": 25.0, "movingAccuracyPenalty": 0.31, "recoilIncreasePerShot": 0.26, "recoilResetTime": 0.34, "shotInterval": 0.15, "damageDropOffPerUnitOfDistance": 0.0090, "ammo": 13, "killReward": 300, "tier": 2},
    4:  {"price": 700,  "damage": 53,  "hsMultiplier": 4.0, "armorMultiplier": 0.932, "accuracy": 30.0, "movingAccuracyPenalty": 0.54, "recoilIncreasePerShot": 0.48, "recoilResetTime": 0.81, "shotInterval": 0.22, "damageDropOffPerUnitOfDistance": 0.0115, "ammo": 7,  "killReward": 300, "tier": 2},
    5:  {"price": 1150, "damage": 29,  "hsMultiplier": 4.0, "armorMultiplier": 0.575, "accuracy": 16.0, "movingAccuracyPenalty": 0.27, "recoilIncreasePerShot": 0.18, "recoilResetTime": 0.40, "shotInterval": 0.075,"damageDropOffPerUnitOfDistance": 0.0200, "ammo": 30, "killReward": 600, "tier": 3},
    6:  {"price": 1250, "damage": 26,  "hsMultiplier": 4.0, "armorMultiplier": 0.600, "accuracy": 18.0, "movingAccuracyPenalty": 0.38, "recoilIncreasePerShot": 0.19, "recoilResetTime": 0.26, "shotInterval": 0.070,"damageDropOffPerUnitOfDistance": 0.0130, "ammo": 30, "killReward": 600, "tier": 3},
    7:  {"price": 2050, "damage": 30,  "hsMultiplier": 4.0, "armorMultiplier": 0.700, "accuracy": 22.0, "movingAccuracyPenalty": 0.75, "recoilIncreasePerShot": 0.20, "recoilResetTime": 0.25, "shotInterval": 0.090,"damageDropOffPerUnitOfDistance": 0.0040, "ammo": 25, "killReward": 300, "tier": 4},
    8:  {"price": 2900, "damage": 38,  "hsMultiplier": 4.0, "armorMultiplier": 0.700, "accuracy": 30.0, "movingAccuracyPenalty": 0.80, "recoilIncreasePerShot": 0.21, "recoilResetTime": 0.34, "shotInterval": 0.100,"damageDropOffPerUnitOfDistance": 0.0060, "ammo": 20, "killReward": 300, "tier": 5},
    9:  {"price": 1800, "damage": 30,  "hsMultiplier": 4.0, "armorMultiplier": 0.775, "accuracy": 20.0, "movingAccuracyPenalty": 0.90, "recoilIncreasePerShot": 0.21, "recoilResetTime": 0.30, "shotInterval": 0.090,"damageDropOffPerUnitOfDistance": 0.0020, "ammo": 35, "killReward": 300, "tier": 4},
    10: {"price": 2700, "damage": 36,  "hsMultiplier": 4.0, "armorMultiplier": 0.775, "accuracy": 26.0, "movingAccuracyPenalty": 0.95, "recoilIncreasePerShot": 0.30, "recoilResetTime": 0.37, "shotInterval": 0.100,"damageDropOffPerUnitOfDistance": 0.0020, "ammo": 30, "killReward": 300, "tier": 5},
    11: {"price": 1700, "damage": 88,  "hsMultiplier": 4.0, "armorMultiplier": 0.850, "accuracy": 35.0, "movingAccuracyPenalty": 0.99, "recoilIncreasePerShot": 0.33, "recoilResetTime": 0.14, "shotInterval": 1.250,"damageDropOffPerUnitOfDistance": 0.0020, "ammo": 10, "killReward": 300, "tier": 4},
    12: {"price": 4750, "damage": 115, "hsMultiplier": 4.0, "armorMultiplier": 0.975, "accuracy": 35.0, "movingAccuracyPenalty": 0.99, "recoilIncreasePerShot": 0.78, "recoilResetTime": 0.35, "shotInterval": 1.460,"damageDropOffPerUnitOfDistance": 0.0010, "ammo": 5,  "killReward": 150, "tier": 6},
}

WEAPON_PRESETS: list[dict[str, str]] = [
    {
        "id": "cs2_pro_calibrated",
        "label": "CS2 Pro Calibrated (Mar 2026 -> CSM)",
        "description": "Authentic March 2026 CS2 damage/armor/ROF + fixes AWP angle/recoil/interval/econ bugs, R8/PP-Bizon/AUG data, and moving penalty clipping.",
    },
    {
        "id": "cs2_raw_exact",
        "label": "CS2 Raw 1:1 (Mar 2026 CSV)",
        "description": "Direct March 2026 CS2 spreadsheet values (exact RPM, $100 AWP kill reward, $5000 autos) with silenced/scoped accuracy & valid R8/Bizon stats.",
    },
    {
        "id": "awp_star_era",
        "label": "AWP Star Era (s1mple / ZywOo)",
        "description": "Builds on CS2 Pro Calibrated and buffs AWP/Scout tempo & economy so star AWPers post realistic 1.20-1.35 HLTV ratings.",
    },
    {
        "id": "csgo_rifle_meta",
        "label": "Crisp Rifler / 1-Tap Meta",
        "description": "Higher rifle & Deagle precision, faster recoil reset, and 4.0x M4 headshot potential for skill-heavy rifling.",
    },
    {
        "id": "ct_side_meta",
        "label": "CT-Sided Tactical Meta",
        "description": "25-round M4A1-S (3.75x HS, lower dropoff), stronger M4A4 armor pen, cheaper FAMAS ($1850), and crisp MP9/USP-S holds.",
    },
    {
        "id": "force_buy_chaos",
        "label": "Eco & Force-Buy Run-n-Gun",
        "description": "Buffs pistols & SMGs (+12% armor pen, -25% move penalty, +$150 kill reward) for chaotic half-buys and eco upsets.",
    },
    {
        "id": "vanilla_csm_12",
        "label": "Vanilla CSM 1.12011 Baseline",
        "description": "Resets the core 12 CS Manager weapons back to Crumana's stock 1.12011 values.",
    },
]


def _num(val: Any) -> float | None:
    if val is None:
        return None
    s = str(val).strip()
    if not s or s in ("-", ".", "N/A", "see note", "#VALUE!"):
        return None
    is_pct = "%" in s
    s = s.replace("$", "").replace(",", "").replace("%", "").replace("x", "").replace("m", "").strip()
    try:
        v = float(s)
        return (v / 100.0) if is_pct else v
    except ValueError:
        return None


def parse_cs2_weapon_csv(csv_text: str) -> dict[int, dict[str, Any]]:
    """Parse a CS2 Weapon Spreadsheet Simple CSV into the 28 canonical CS Manager weapon slots."""
    parsed_by_name: dict[str, list[str]] = {}
    reader = csv.reader(io.StringIO(csv_text))
    section_headers = {"Pistols", "Shotguns", "SMGs", "Automatic Rifles", "LMGs", "Sniper Rifles"}
    for row in reader:
        if not row or not row[0].strip():
            continue
        name = row[0].strip()
        if name in section_headers:
            continue
        parsed_by_name[name] = row

    result: dict[int, dict[str, Any]] = copy.deepcopy(CS2_SPREADSHEET_MARCH_2026)
    for wid, meta in CANONICAL_WEAPONS_META.items():
        base_row = parsed_by_name.get(meta["csvKey"])
        if not base_row:
            continue
        var_row = parsed_by_name.get(meta.get("variantKey", "")) if meta.get("variantKey") else None
        fb = result[wid]

        def col(row: list[str] | None, idx: int) -> float | None:
            if not row or idx >= len(row):
                return None
            return _num(row[idx])

        price = col(base_row, 1)
        kw = col(base_row, 2)
        dmg = col(base_row, 3)
        pen = col(base_row, 5)
        fall = col(base_row, 6)
        hs = col(base_row, 7)
        rpm = col(base_row, 8)
        ammo = col(base_row, 10)
        acc_stand = col(base_row, 19)
        acc_var = col(var_row, 19)
        inacc_stand = col(base_row, 21)
        inacc_run = col(var_row, 23) or col(base_row, 23)
        rec_stand = col(base_row, 29)
        recoil_amt = col(var_row, 30) or col(base_row, 30)

        if price is not None:
            fb["price"] = int(round(price))
        if kw is not None:
            fb["killReward"] = int(round(kw))
        if dmg is not None:
            fb["damage"] = int(round(dmg))
        if pen is not None:
            fb["armorPen"] = round(pen / 100.0 if pen > 1.5 else pen, 4)
        if fall is not None:
            fb["falloff"] = round(fall / 100.0 if fall >= 1.0 else fall, 4)
        if hs is not None:
            fb["hs"] = round(hs, 4)
        if rpm is not None and rpm > 0:
            fb["rpm"] = round(rpm, 2)
        if ammo is not None and ammo > 0:
            fb["ammo"] = int(round(ammo))
        if acc_stand is not None:
            fb["accStand"] = round(acc_stand, 2)
            fb["accScope"] = round(acc_var, 2) if acc_var is not None else round(acc_stand, 2)
        elif acc_var is not None:
            fb["accScope"] = round(acc_var, 2)
        if inacc_stand is not None:
            fb["inaccStand"] = round(inacc_stand, 2)
        if inacc_run is not None:
            fb["inaccRun"] = round(inacc_run, 2)
        if rec_stand is not None and rec_stand > 0:
            fb["recStand"] = round(rec_stand, 6)
        if recoil_amt is not None and recoil_amt > 0:
            fb["recoilAmt"] = round(recoil_amt, 2)

    return result


def _csv_stats_to_csm_weapon(
    wid: int,
    stats: dict[str, Any],
    mode: str = "cs2_pro_calibrated",
    template: dict[str, Any] | None = None,
) -> dict[str, Any]:
    meta = CANONICAL_WEAPONS_META[wid]
    tpl = template or {}
    wtype = int(meta["type"])
    dmg = int(stats["damage"])
    hs_mult = round(float(stats["hs"]), 4)
    armor_mult = round(float(stats["armorPen"]), 4)
    dropoff = round(float(stats["falloff"]) / 10.0, 5)
    rpm = max(10.0, float(stats["rpm"]))
    shot_interval = round(60.0 / rpm, 4)
    rec_reset = round(max(0.05, float(stats["recStand"])), 4)
    ammo = int(stats["ammo"])
    price = int(stats["price"])
    kill_reward = int(stats["killReward"])
    tier = int(meta["tier"])

    if mode == "cs2_raw_exact":
        # Literal March 2026 numbers mapped to CSM range without altering CS2 economy/ROF
        acc_src = float(stats.get("accScope") or stats.get("accStand") or 25.0)
        if wtype == 3:
            accuracy = round(min(52.0, max(35.0, acc_src * 0.72)), 2)
            recoil_inc = round(min(0.45, max(0.20, float(stats["recoilAmt"]) / 100.0)), 3)
            mov_p = 0.92
        elif wtype == 2:
            accuracy = round(min(36.0, max(20.0, acc_src * 0.90 + 4.0)), 2)
            recoil_inc = round(min(0.40, max(0.16, float(stats["recoilAmt"]) / 100.0)), 3)
            mov_p = round(min(0.92, max(0.68, 0.55 + float(stats["inaccRun"]) / 500.0)), 3)
        elif wtype == 1:
            accuracy = round(min(22.0, max(15.0, acc_src + 3.5)), 2)
            recoil_inc = round(min(0.30, max(0.14, float(stats["recoilAmt"]) / 100.0)), 3)
            mov_p = round(min(0.65, max(0.22, float(stats["inaccRun"]) / 85.0)), 3)
        else:
            accuracy = round(min(32.0, max(20.0, acc_src + 6.0)), 2)
            recoil_inc = round(min(0.55, max(0.18, float(stats["recoilAmt"]) / 100.0)), 3)
            mov_p = round(min(0.62, max(0.15, float(stats["inaccRun"]) / 90.0)), 3)
        if wid in (1, 2):
            price = 0
        if wid == 24:
            accuracy = 30.0
            mov_p = 0.54
            recoil_inc = 0.40
    else:
        # cs2_pro_calibrated
        ov = CALIBRATED_STAT_OVERRIDES.get(wid, {})
        price = int(ov.get("price", price))
        kill_reward = int(ov.get("killReward", kill_reward))
        shot_interval = float(ov.get("shotInterval", shot_interval))
        tier = int(ov.get("tier", tier))
        accuracy = float(ov.get("accuracy", 25.0))
        mov_p = float(ov.get("movP", 0.50))
        recoil_inc = float(ov.get("recoilInc", round(float(stats["recoilAmt"]) / 100.0, 3)))

    scale = float(meta["scale"])
    return {
        "id": wid,
        "type": wtype,
        "damage": int(dmg),
        "hsMultiplier": round(hs_mult, 4),
        "armorMultiplier": round(armor_mult, 4),
        "price": int(price),
        "accuracy": round(accuracy, 2),
        "movingAccuracyPenalty": round(mov_p, 4),
        "recoilIncreasePerShot": round(recoil_inc, 4),
        "recoilResetTime": round(rec_reset, 4),
        "shotInterval": round(shot_interval, 4),
        "damageDropOffPerUnitOfDistance": round(dropoff, 5),
        "ammo": int(ammo),
        "killReward": int(kill_reward),
        "reloadTime": int(tpl.get("reloadTime", meta["reloadTime"])),
        "availability": int(tpl.get("availability", meta["availability"])),
        "tier": int(tier),
        "weaponSoundKey": str(tpl.get("weaponSoundKey") or meta["weaponSoundKey"]),
        "iconName": str(tpl.get("iconName") or meta["iconName"]),
        "skinNames": copy.deepcopy(tpl.get("skinNames") or DEFAULT_SKIN_PREFIX.get(wid, [f"{meta['iconName']}_0"])),
        "customName": str(tpl.get("customName") or meta["customName"]),
        "iconBackgroundSizeX": int(tpl.get("iconBackgroundSizeX", 100) or 100),
        "iconBackgroundSizeY": int(tpl.get("iconBackgroundSizeY", 400) or 400),
        "matchEngineScaleX": round(float(tpl.get("matchEngineScaleX", scale) or scale), 4),
        "matchEngineScaleY": round(float(tpl.get("matchEngineScaleY", scale) or scale), 4),
    }


def build_weapons_from_csv(
    csv_text: str | None = None,
    mode: str = "cs2_pro_calibrated",
    template_weapons: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Build a full 28-weapon list from CS2 CSV (or embedded March 2026 baseline)."""
    parsed = parse_cs2_weapon_csv(csv_text) if csv_text else copy.deepcopy(CS2_SPREADSHEET_MARCH_2026)
    tpl_by_id = {int(w.get("id", 0)): w for w in (template_weapons or []) if w.get("id") is not None}
    out: list[dict[str, Any]] = []
    for wid in sorted(CANONICAL_WEAPONS_META.keys()):
        out.append(_csv_stats_to_csm_weapon(wid, parsed[wid], mode=mode, template=tpl_by_id.get(wid)))
    return out


def apply_weapon_preset(
    weapons: list[dict[str, Any]],
    preset_id: str,
    csv_text: str | None = None,
) -> list[dict[str, Any]]:
    """Apply one of the 7 Weapons Presets onto an existing weapons list (preserving asset keys)."""
    pid = str(preset_id or "").strip()
    valid_ids = {p["id"] for p in WEAPON_PRESETS}
    if pid not in valid_ids:
        raise ValueError(f"Unknown weapon preset: {preset_id}")

    if pid in ("cs2_pro_calibrated", "cs2_raw_exact"):
        return build_weapons_from_csv(csv_text=csv_text, mode=pid, template_weapons=weapons)

    if pid == "vanilla_csm_12":
        cur = copy.deepcopy(weapons)
        for w in cur:
            wid = int(w.get("id", 0) or 0)
            if wid in VANILLA_12_WEAPONS:
                w.update(copy.deepcopy(VANILLA_12_WEAPONS[wid]))
        return cur

    # Start tactical presets from calibrated CS2 baseline so broken TESTER values (Bizon/R8/AWP) are clean
    cur = build_weapons_from_csv(csv_text=csv_text, mode="cs2_pro_calibrated", template_weapons=weapons)

    if pid == "awp_star_era":
        for w in cur:
            wid = int(w["id"])
            if wid == 12:  # AWP
                w["price"] = 4750
                w["ammo"] = 10
                w["killReward"] = 300
                w["accuracy"] = 58.0
                w["movingAccuracyPenalty"] = 0.72
                w["recoilIncreasePerShot"] = 0.12
                w["shotInterval"] = 1.05
            elif wid == 11:  # SSG 08
                w["accuracy"] = 48.0
                w["movingAccuracyPenalty"] = 0.55
                w["recoilIncreasePerShot"] = 0.10
                w["shotInterval"] = 0.95
    elif pid == "csgo_rifle_meta":
        for w in cur:
            wid = int(w["id"])
            wtype = int(w["type"])
            if wtype == 2:
                w["accuracy"] = round(min(42.0, float(w["accuracy"]) * 1.12), 2)
                w["recoilIncreasePerShot"] = round(max(0.10, float(w["recoilIncreasePerShot"]) * 0.80), 4)
                w["recoilResetTime"] = round(max(0.12, float(w["recoilResetTime"]) * 0.85), 4)
                if wid in (8, 18):  # M4A1-S, M4A4
                    w["hsMultiplier"] = 4.0
            elif wid == 4:  # Desert Eagle
                w["accuracy"] = 33.0
                w["recoilResetTime"] = 0.60
                w["hsMultiplier"] = 4.0
    elif pid == "ct_side_meta":
        for w in cur:
            wid = int(w["id"])
            if wid == 8:  # M4A1-S
                w["ammo"] = 25
                w["hsMultiplier"] = 3.75
                w["damageDropOffPerUnitOfDistance"] = 0.003
                w["accuracy"] = 32.0
            elif wid == 18:  # M4A4
                w["damage"] = 35
                w["armorMultiplier"] = 0.74
                w["accuracy"] = 31.0
            elif wid == 7:  # FAMAS
                w["price"] = 1850
                w["damage"] = 32
                w["accuracy"] = 25.0
            elif wid == 6:  # MP9
                w["accuracy"] = 21.0
                w["armorMultiplier"] = 0.63
            elif wid == 2:  # USP-S
                w["accuracy"] = 29.0
    elif pid == "force_buy_chaos":
        for w in cur:
            if int(w["type"]) in (0, 1):
                w["armorMultiplier"] = round(min(0.95, float(w["armorMultiplier"]) + 0.12), 4)
                w["movingAccuracyPenalty"] = round(max(0.10, float(w["movingAccuracyPenalty"]) * 0.75), 4)
                w["killReward"] = min(1200, int(w["killReward"]) + 150)

    return cur


def calc_weapon_engine_metrics(w: dict[str, Any], skill: float = 16.0) -> dict[str, Any]:
    """Exact v1.12011 engine combat metrics matching Assembly-CSharp.dll IL."""
    dmg = float(w.get("damage", 1.0) or 1.0)
    armor_m = float(w.get("armorMultiplier", 0.5) or 0.5)
    hs_m = float(w.get("hsMultiplier", 4.0) or 4.0)
    rof_int = max(0.02, float(w.get("shotInterval", 0.1) or 0.1))
    price = int(w.get("price", 0) or 0)
    acc = max(1.0, float(w.get("accuracy", 1.0) or 1.0))
    mov_p = float(w.get("movingAccuracyPenalty", 0.0) or 0.0)
    rec_inc = float(w.get("recoilIncreasePerShot", 0.25) or 0.25)
    rec_rst = max(0.02, float(w.get("recoilResetTime", 0.35) or 0.35))
    drop = float(w.get("damageDropOffPerUnitOfDistance", 0.002) or 0.002)
    wtype = int(w.get("type", 0) or 0)

    rpm = 60.0 / rof_int
    # Weapon::CalculateDamage in v1.12011 (dropoff floored at 0.85; body vs HS both multiply armorMultiplier)
    armored_body = int(dmg * armor_m)
    armored_hs = int(dmg * hs_m * armor_m)
    unarmored_hs = int(dmg * hs_m)
    drop_30 = max(0.85, 1.0 - drop * 30.0)
    dmg_30u_armor = int(dmg * drop_30 * armor_m)

    raw_dps = dmg / rof_int
    armored_dps = (dmg * armor_m) / rof_int
    stk_armor = max(1, math.ceil(100.0 / max(1.0, dmg * armor_m)))
    ttk_ms = round((stk_armor - 1) * rof_int * 1000.0)
    eff_per_1k = (armored_dps * (acc / 25.0)) / max(0.3, price / 1000.0)

    def hit_pct(dist: float) -> float:
        floor = acc / 400.0
        eff_dist = dist * (0.2 if wtype == 3 else 1.0)
        t = max(0.0, min(1.0, eff_dist / (acc * 2.0)))
        base = max(floor, min(0.80, 0.80 + (floor - 0.80) * t))
        dist_pen = 1.0 - eff_dist / 100.0
        skill_fac = 0.78 + (1.15 - 0.78) * (skill / 20.0)
        alert_fac = 1.20  # alertness = 1.0
        return round(max(0.0, min(100.0, base * dist_pen * skill_fac * alert_fac * 100.0)), 1)

    def shooting_score(dist: float, recoil: float) -> float:
        d = max(0.0, min(2.0, dist / acc))
        dist_part = 0.2 + 0.8 * (1.0 - d / 2.0)
        rec_part = 0.1 + 0.4 * (1.0 - min(2.0, recoil) / 2.0) + (1.0 if recoil == 0.0 else 0.0)
        return round(dist_part + rec_part, 2)

    return {
        "rpm": round(rpm, 0),
        "armoredBodyDmg": armored_body,
        "armoredHsDmg": armored_hs,
        "unarmoredHsDmg": unarmored_hs,
        "dmgAt30uArmor": dmg_30u_armor,
        "rawDps": round(raw_dps, 1),
        "armoredDps": round(armored_dps, 1),
        "stkArmor": stk_armor,
        "ttkArmorMs": ttk_ms,
        "valueIndex": round(eff_per_1k, 1),
        "idealHoldDist": round(acc / 2.0, 1),
        "hit15uPct": hit_pct(15.0),
        "hit28uPct": hit_pct(28.0),
        "scoreAfter1st28u": shooting_score(28.0, rec_inc),
        "moveHitMult": round(max(0.0, 1.0 - mov_p * 1.1), 2),
        "movingAccuracyPenalty": round(mov_p, 4),
        "recoilIncreasePerShot": round(rec_inc, 4),
        "recoilResetTime": round(rec_rst, 4),
        "damageDropOffPerUnitOfDistance": round(drop, 5),
    }
