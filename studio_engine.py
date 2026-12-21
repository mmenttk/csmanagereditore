"""Next-generation Save Studio engine extending CS Manager SaveSession."""

from __future__ import annotations

import copy
import datetime as dt
import json
import math
import zlib
from pathlib import Path
from typing import Any

EDITOR_DIR = Path(__file__).resolve().parent

import gamedata as gd
from save_engine import (
    _INT32_MAX,
    BACKUPS_DIR,
    DEFAULT_SAVES_DIR,
    SaveSession,
    _clamp,
    _player_avg_skill,
    _staff_avg_skill,
    discover_save_files,
)

STUDIO_BACKUPS_DIR = BACKUPS_DIR

_MUTABLE_KEYS = (
    "profile",
    "datetime",
    "teams",
    "players",
    "playerContracts",
    "staffers",
    "staffContracts",
    "playerRelationships",
    "transferHistories",
    "tournaments",
    "emails",
    "weapons",
    "sponsors",
    "playerCareerStats",
)

_SKILL_BY_ID = {s["id"]: s for s in gd.PLAYER_SKILLS}
_MECH_IDS = (1, 2, 3, 4, 5, 6)
_WEAP_IDS = (7, 8, 9, 10)
_MENTAL_IDS = (11, 12, 13, 14, 15, 16, 17, 18)
_PRACTICAL_IDS = (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 17)

_WEAPON_TYPES = {0: "Pistol", 1: "SMG", 2: "Rifle", 3: "Sniper"}
_AWARD_TYPES = {0: "MVP", 1: "Event Win", 2: "EVP", 3: "Top 20"}
_BID_STATUS_LABELS = {
    0: "Shortlisted / Evaluating",
    1: "Bid Made",
    2: "Bid Accepted",
    3: "Bid Sent",
    4: "Contract Offered",
    5: "Contract Accepted",
    6: "Awaiting Final Response",
    7: "Failed Bid / Player Cooldown",
    8: "Team Cooldown",
}
_URGENCY_LABELS = {0: "High", 1: "Medium", 2: "Low", 3: "Backup"}
_ROLE_INTEREST_LABELS = {0: "Any", 1: "IGL", 2: "Sniper", 3: "Rifler"}

_NATION_ISO2 = {
    1: "AF", 2: "AL", 3: "DZ", 4: "AD", 5: "AR", 6: "AM", 7: "AU", 8: "AT", 9: "AZ", 10: "BH",
    11: "BD", 12: "BY", 13: "BE", 14: "BO", 15: "BA", 16: "BR", 17: "BG", 18: "CA", 19: "CL", 20: "CN",
    21: "CO", 22: "CR", 23: "HR", 24: "CU", 25: "CY", 26: "CZ", 27: "DK", 28: "EC", 29: "EG", 30: "ER",
    31: "EE", 32: "ET", 33: "FI", 34: "FR", 35: "GE", 36: "DE", 37: "GH", 38: "GR", 39: "HN", 40: "HU",
    41: "IS", 42: "IN", 43: "ID", 44: "IR", 45: "IQ", 46: "IE", 47: "IL", 48: "IT", 49: "JP", 50: "JO",
    51: "KZ", 52: "KE", 53: "LV", 54: "LI", 55: "LT", 56: "LU", 57: "MY", 58: "MT", 59: "MX", 60: "MD",
    61: "MC", 62: "MN", 63: "ME", 64: "MA", 65: "NP", 66: "NL", 67: "NZ", 68: "NG", 69: "MK", 70: "NO",
    71: "OM", 72: "PK", 73: "PS", 74: "PA", 75: "PY", 76: "PE", 77: "PH", 78: "PL", 79: "PT", 80: "QA",
    81: "RO", 82: "RU", 83: "SA", 84: "RS", 85: "SG", 86: "SK", 87: "SI", 88: "SO", 89: "ZA", 90: "KR",
    91: "ES", 92: "LK", 93: "SE", 94: "CH", 95: "SY", 96: "TH", 97: "TN", 98: "TR", 99: "UA", 100: "AE",
    101: "GB", 102: "US", 103: "UY", 104: "UZ", 105: "VE", 106: "VN", 107: "GT", 108: "XK", 109: "LB",
}


def _player_potential_avg(player: dict[str, Any]) -> float:
    pot = player.get("potential") or {}
    vals = pot.get("m_Values") or []
    keys = pot.get("m_Keys") or []
    if not vals:
        return _player_avg_skill(player)
    paired = [float(v) for k, v in zip(keys, vals) if int(k) in _PRACTICAL_IDS]
    if paired:
        return round(sum(paired) / len(paired), 2)
    return round(sum(float(v) for v in vals) / len(vals), 2)


def _player_burnout_total(player: dict[str, Any]) -> float:
    bo = player.get("burnout") or {}
    return round(float(bo.get("burnoutFromPractice", 0.0) or 0.0) + float(bo.get("burnoutFromMatches", 0.0) or 0.0), 4)


def _player_mood_score(player: dict[str, Any]) -> float:
    m = player.get("mood") or {}
    base = (
        float(m.get("moodFromTournamentReputation", 0.0) or 0.0)
        + float(m.get("moodFromBurnout", 0.0) or 0.0)
        + float(m.get("moodFromRelationships", 0.0) or 0.0)
        + float(m.get("moodFromDialog", 0.0) or 0.0)
        + float(m.get("moodFromPersonality", 0.0) or 0.0)
        + float(m.get("moodFromPracticeDialog", 0.0) or 0.0)
    )
    match_sum = 0.0
    match_w = 0.0
    for mm in m.get("moodsFromMatches") or []:
        rel = float(mm.get("relevance", 0.0) or 0.0)
        val = (
            float(mm.get("moodFromResult", 0.0) or 0.0)
            + float(mm.get("moodFromRoles", 0.0) or 0.0)
            + float(mm.get("moodFromPositions", 0.0) or 0.0)
            + float(mm.get("moodFromMaps", 0.0) or 0.0)
        )
        match_sum += val * rel
        match_w += rel
    tourn_sum = sum(float(tm.get("moodEffect", 0.0) or 0.0) * float(tm.get("relevance", 0.0) or 0.0) for tm in (m.get("moodsFromTournaments") or []))
    return round(base + (match_sum / max(match_w, 1.0)) + tourn_sum * 0.1, 2)


class StudioSession(SaveSession):
    """SaveSession extended with Snapshots, Career HQ, Growth Lab, Sandbox, Award Patcher, Market Radar, Weapons & Save Diff."""

    def __init__(self) -> None:
        super().__init__()
        self._snapshots: list[dict[str, Any]] = []
        self._snap_seq: int = 0
        self._growth_cache: dict[str, Any] | None = None

    def rebuild_indices(self) -> None:
        super().rebuild_indices()
        self._growth_cache = None

    def summary(self) -> dict[str, Any]:
        res = super().summary()
        res["loaded"] = self.data is not None
        res["fileName"] = res.get("filename", "")
        res["snapshotCount"] = len(self._snapshots)
        return res

    def list_teams(self, q: str = "") -> list[dict[str, Any]]:
        rows = super().list_teams(q=q)
        if self.data is None:
            return rows
        starters_by_tid: dict[int, list[float]] = {}
        for c in self.data.get("playerContracts", {}).get("playerContracts", []):
            if c.get("benched"):
                continue
            tid = int(c.get("teamId", 0) or 0)
            p = self.players_by_id.get(int(c.get("playerId", 0) or 0))
            if tid and p:
                starters_by_tid.setdefault(tid, []).append(self._player_practical_avg(p))
        for r in rows:
            tid = r["id"]
            t_obj = self.teams_by_id.get(tid, {})
            rh = t_obj.get("rankingHistory") or []
            r["worldRank"] = int(rh[-1]) if rh else 0
            avgs = starters_by_tid.get(tid, [])
            r["avgSkill"] = round(sum(avgs) / len(avgs), 2) if avgs else 0.0
        rows.sort(key=lambda r: (r["worldRank"] == 0, r["worldRank"] if r["worldRank"] > 0 else 9999, -r["avgSkill"], r["name"].lower()))
        return rows

    # ------------------------------------------------------------------
    # Save Load / Undo Time Machine Snapshots
    # ------------------------------------------------------------------

    def load(self, file_path: str | Path) -> dict[str, Any]:
        super().load(file_path)
        self._reset_snapshots("Initial Load")
        return self.summary()

    def load_upload(self, filename: str, raw_text: str) -> dict[str, Any]:
        super().load_upload(filename, raw_text)
        self._reset_snapshots("Initial Upload Load")
        return self.summary()

    def _reset_snapshots(self, label: str) -> None:
        self._snapshots = []
        self._snap_seq = 0
        if self.data is not None:
            self.create_snapshot(label)

    def create_snapshot(self, label: str = "Manual Checkpoint") -> dict[str, Any]:
        if self.data is None:
            raise RuntimeError("No save file is currently loaded.")
        subset = {k: self.data[k] for k in _MUTABLE_KEYS if k in self.data}
        raw = json.dumps(subset, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        blob = zlib.compress(raw, level=1)
        self._snap_seq += 1
        meta = {
            "id": self._snap_seq,
            "label": str(label or f"Checkpoint #{self._snap_seq}").strip()[:90],
            "createdAt": dt.datetime.now().strftime("%H:%M:%S"),
            "sizeKb": round(len(blob) / 1024.0, 1),
            "dirty": bool(self.dirty),
        }
        self._snapshots.append({**meta, "blob": blob})
        if len(self._snapshots) > 15:
            self._snapshots.pop(0)
        return meta

    def list_snapshots(self) -> list[dict[str, Any]]:
        return [
            {k: v for k, v in s.items() if k != "blob"}
            for s in reversed(self._snapshots)
        ]

    def restore_snapshot(self, snap_id: int) -> dict[str, Any]:
        if self.data is None:
            raise RuntimeError("No save file is currently loaded.")
        target = next((s for s in self._snapshots if s["id"] == int(snap_id)), None)
        if not target:
            raise ValueError(f"Snapshot #{snap_id} not found.")
        restored = json.loads(zlib.decompress(target["blob"]).decode("utf-8"))
        for k, v in restored.items():
            self.data[k] = v
        self.rebuild_indices()
        self.dirty = True
        return {"restored": {k: v for k, v in target.items() if k != "blob"}, "summary": self.summary()}

    def create_disk_backup(self) -> dict[str, Any]:
        if self.data is None:
            raise RuntimeError("No save file is currently loaded.")
        STUDIO_BACKUPS_DIR.mkdir(parents=True, exist_ok=True)
        stem = self.path.stem if self.path else Path(self.virtual_name or "save").stem
        stamp = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
        bpath = STUDIO_BACKUPS_DIR / f"{stem}_{stamp}.json"
        raw = json.dumps(self.data, separators=(",", ":"), ensure_ascii=False)
        bpath.write_text(raw, encoding="utf-8")
        return {"backupPath": str(bpath), "sizeMb": round(bpath.stat().st_size / (1024 * 1024), 2)}

    # ------------------------------------------------------------------
    # God Mode: Fast Selective Dry-Run + All-Team Support + Blank Star Box
    # ------------------------------------------------------------------

    def get_god_mode_state(self) -> dict[str, Any]:
        if self.data is None:
            return {"loaded": False}
        snap = self._god_parity_snapshot()
        return {
            "loaded": True,
            "snapshot": {k: v for k, v in snap.items() if k != "teamsList"},
            "teams": [
                {
                    "teamId": r["teamId"],
                    "name": r["name"],
                    "worldRank": r["worldRank"],
                    "isUserTeam": r["isUserTeam"],
                    "avgSkill": r["avgSkill"],
                    "weakestFloor": r["weakestFloor"],
                }
                for r in snap["teamsList"]
            ],
            "defaultProtectedStar": "",
        }

    def run_god_mode(self, action: str, params: dict[str, Any], dry_run: bool = False) -> dict[str, Any]:
        if self.data is None:
            raise RuntimeError("No save file is currently loaded.")
        if dry_run:
            # Share immutable massive tables (matches, playerSkillHistories, playerCareerStats, etc.)
            # and deep-copy only mutable keys for <0.5s dry-runs even on 75MB saves.
            clone = StudioSession()
            clone_data: dict[str, Any] = {}
            mutable_set = set(_MUTABLE_KEYS)
            for k, v in self.data.items():
                clone_data[k] = copy.deepcopy(v) if k in mutable_set else v
            clone.data = clone_data
            clone.path = self.path
            clone.virtual_name = self.virtual_name
            clone.rebuild_indices()
            res = SaveSession.run_god_mode(clone, action, params, dry_run=False)
            res["dryRun"] = True
            return res

        self.create_snapshot(f"Before God Mode ({action})")
        return SaveSession.run_god_mode(self, action, params, dry_run=False)

    # ------------------------------------------------------------------
    # Global Command Palette Search
    # ------------------------------------------------------------------

    def global_search(self, q: str, limit: int = 8) -> dict[str, Any]:
        if self.data is None:
            return {"players": [], "teams": [], "staff": [], "tournaments": []}
        ql = q.strip().lower()
        lim = max(3, min(25, int(limit or 8)))

        p_hits = []
        for p in self.data["players"]["players"]:
            name = p.get("name", "")
            pid = int(p["id"])
            if not ql or ql in name.lower() or ql == str(pid):
                c = self.player_contract_by_pid.get(pid)
                tid = c["teamId"] if c else 0
                tname = self.teams_by_id.get(tid, {}).get("name", "Free Agent") if tid else "Free Agent"
                p_hits.append({
                    "id": pid,
                    "name": name,
                    "subtitle": f"{tname} · {_player_avg_skill(p):.2f} sk · {p.get('age', 0)}y",
                    "avgSkill": _player_avg_skill(p),
                })
        p_hits.sort(key=lambda r: (-r["avgSkill"], r["name"].lower()))

        t_hits = []
        for t in self.data["teams"]["teams"]:
            name = t.get("name", "")
            tid = int(t["id"])
            if not ql or ql in name.lower() or ql == str(tid):
                rh = t.get("rankingHistory") or []
                wr = int(rh[-1]) if rh else 0
                bal = int((t.get("teamFinances") or {}).get("currentBalance", 0) or 0)
                t_hits.append({
                    "id": tid,
                    "name": name,
                    "worldRank": wr,
                    "subtitle": f"{'#' + str(wr) if wr else 'Unranked'} · Rep {t.get('reputation', 1)} · ${bal:,}",
                })
        t_hits.sort(key=lambda r: (r["worldRank"] == 0, r["worldRank"] or 9999, r["name"].lower()))

        s_hits = []
        for s in self.data["staffers"]["staffers"]:
            name = s.get("name", "")
            sid = int(s["id"])
            if not ql or ql in name.lower() or ql == str(sid):
                c = self.staff_contract_by_sid.get(sid)
                tid = c["teamId"] if c else 0
                tname = self.teams_by_id.get(tid, {}).get("name", "Free Agent") if tid else "Free Agent"
                rname = gd.STAFF_ROLES.get(c.get("role", 0), "Staff") if c else "Free Agent"
                s_hits.append({
                    "id": sid,
                    "name": name,
                    "subtitle": f"{tname} · {rname} · {_staff_avg_skill(s):.2f} sk",
                    "avgSkill": _staff_avg_skill(s),
                })
        s_hits.sort(key=lambda r: (-r["avgSkill"], r["name"].lower()))

        tr_hits = []
        for t in reversed(self.data.get("tournaments", {}).get("tournaments", [])):
            name = t.get("name", "")
            tid = int(t["id"])
            if not ql or ql in name.lower() or ql == str(tid):
                pa_len = len([x for x in (t.get("playersAwarded") or []) if int(x or 0) > 0])
                tr_hits.append({
                    "id": tid,
                    "name": name,
                    "subtitle": f"Rep {t.get('reputation', 1)} · {pa_len} saved awards",
                    "rep": int(t.get("reputation", 1) or 1),
                })
        tr_hits.sort(key=lambda r: (-r["rep"], -r["id"]))

        return {
            "players": p_hits[:lim],
            "teams": t_hits[:lim],
            "staff": s_hits[:lim],
            "tournaments": tr_hits[:lim],
        }

    # ------------------------------------------------------------------
    # Career HQ & Manager Console
    # ------------------------------------------------------------------

    def get_career_hq(self) -> dict[str, Any]:
        if self.data is None:
            return {"loaded": False}
        prof = self.data.get("profile") or {}
        msid = int(prof.get("staffId", 0) or 0)
        mtid = int(prof.get("team", 0) or 0)
        mstaff = self.staff_by_id.get(msid)
        mcon = self.staff_contract_by_sid.get(msid)
        team = self.teams_by_id.get(mtid)

        team_detail = None
        if team:
            pcs = self.get_team_player_contracts(mtid)
            starters = [self.players_by_id[c["playerId"]] for c in pcs if not c.get("benched") and c["playerId"] in self.players_by_id]
            benched = [self.players_by_id[c["playerId"]] for c in pcs if c.get("benched") and c["playerId"] in self.players_by_id]
            rh = team.get("rankingHistory") or []
            cur_rank = int(rh[-1]) if rh else 0
            all_p = starters + benched
            team_detail = {
                "id": mtid,
                "name": team.get("name", ""),
                "nation": team.get("nation", 0),
                "nationName": gd.NATIONS.get(team.get("nation", 0), ""),
                "reputation": team.get("reputation", 1),
                "professionalStatus": team.get("professionalStatus", 2),
                "balance": int((team.get("teamFinances") or {}).get("currentBalance", 0) or 0),
                "worldRank": cur_rank,
                "rankingHistory": [int(x) for x in rh[-36:]],
                "avgSkill": round(sum(self._player_practical_avg(p) for p in starters) / max(len(starters), 1), 2) if starters else 0.0,
                "avgBurnout": round(sum(_player_burnout_total(p) for p in all_p) / max(len(all_p), 1), 3) if all_p else 0.0,
                "avgMood": round(sum(_player_mood_score(p) for p in all_p) / max(len(all_p), 1), 2) if all_p else 0.0,
                "starterCount": len(starters),
                "benchedCount": len(benched),
                "sponsors": copy.deepcopy(team.get("sponsors") or []),
                "jobSecurity": copy.deepcopy(team.get("jobSecurity") or {}),
                "facilities": {
                    k: int(team.get(k, 0) or 0)
                    for k in ("coffeeMachine", "cable", "ventilation", "recreation", "branding", "academy", "academyFocus")
                },
                "trophiesCount": len(team.get("trophyHistories") or []),
                "recentTrophies": list(reversed((team.get("trophyHistories") or [])[-8:])),
                "roster": [
                    {
                        "playerId": p["id"],
                        "name": p.get("name", ""),
                        "age": p.get("age", 0),
                        "avgSkill": _player_avg_skill(p),
                        "burnout": _player_burnout_total(p),
                        "mood": _player_mood_score(p),
                        "benched": bool(self.player_contract_by_pid.get(p["id"], {}).get("benched")),
                        "salaryYear": int(self.player_contract_by_pid.get(p["id"], {}).get("salaryYear", 0) or 0),
                    }
                    for p in starters + benched
                ],
            }

        all_teams = self.list_teams()
        return {
            "loaded": True,
            "datetime": copy.deepcopy(self.data.get("datetime", {})),
            "profile": {
                "staffId": msid,
                "name": prof.get("name", mstaff.get("name", "") if mstaff else ""),
                "age": int(prof.get("age", mstaff.get("age", 30) if mstaff else 30) or 30),
                "nation": int(prof.get("nation", mstaff.get("nation", 1) if mstaff else 1) or 1),
                "teamId": mtid,
            },
            "managerStaff": copy.deepcopy(mstaff) if mstaff else None,
            "managerContract": copy.deepcopy(mcon) if mcon else None,
            "team": team_detail,
            "allTeams": all_teams,
            "recentTransfers": self.list_transfers(limit=15),
        }

    def update_career_hq(self, payload: dict[str, Any]) -> dict[str, Any]:
        if self.data is None:
            raise RuntimeError("No save file is currently loaded.")
        self.create_snapshot("Before Career HQ Update")
        prof = self.data.setdefault("profile", {})
        msid = int(prof.get("staffId", 0) or 0)
        mtid = int(prof.get("team", 0) or 0)

        p_in = payload.get("profile") or {}
        if "name" in p_in and str(p_in["name"]).strip():
            prof["name"] = str(p_in["name"]).strip()
        if "age" in p_in:
            prof["age"] = int(_clamp(int(p_in["age"]), 18, 90))
        if "nation" in p_in:
            prof["nation"] = int(p_in["nation"])

        mstaff = self.staff_by_id.get(msid)
        if mstaff:
            for k in ("name", "age", "nation"):
                if k in prof:
                    mstaff[k] = prof[k]
            ms_in = payload.get("managerSkills") or {}
            if isinstance(ms_in, dict) and ms_in:
                skills_src = ms_in.get("skills") if isinstance(ms_in.get("skills"), dict) else ms_in
                mstaff.setdefault("skills", {}).update(
                    {
                        k: round(float(_clamp(float(v), 1.0, 20.0)), 2)
                        for k, v in skills_src.items()
                        if isinstance(v, (int, float, str))
                    }
                )

        mc_in = payload.get("managerContract") or {}
        mcon = self.staff_contract_by_sid.get(msid)
        if mcon and mc_in:
            if "salaryYear" in mc_in:
                mcon["salaryYear"] = max(0, int(mc_in["salaryYear"]))
            if "endDate" in mc_in and isinstance(mc_in["endDate"], dict):
                mcon["endDate"].update({k: int(v) for k, v in mc_in["endDate"].items() if k in ("year", "month", "day", "hour")})

        js_in = payload.get("jobSecurity") or {}
        team = self.teams_by_id.get(mtid)
        if team and js_in:
            js = team.setdefault("jobSecurity", {})
            for fk in (
                "securityFromLeague", "securityFromChampionship", "securityFromRanking",
                "securityFromBudget", "securityFromLongevity", "securityFromSquadComposition",
                "securityFromPreviousSeason",
            ):
                if fk in js_in:
                    js[fk] = float(_clamp(float(js_in[fk]), 0.0, 1.0))
            for ik in ("gracePeriod", "leagueGoal", "championshipGoal", "rankingGoal"):
                if ik in js_in:
                    js[ik] = int(js_in[ik])

        self.dirty = True
        return self.get_career_hq()

    def switch_managed_team(self, target_team_id: int, swap_coach: bool = False) -> dict[str, Any]:
        if self.data is None:
            raise RuntimeError("No save file is currently loaded.")
        tid = int(target_team_id)
        if tid not in self.teams_by_id:
            raise ValueError(f"Target team #{tid} not found.")
        self.create_snapshot(f"Before Switch Club -> {self.teams_by_id[tid].get('name', tid)}")

        prof = self.data.setdefault("profile", {})
        old_tid = int(prof.get("team", 0) or 0)
        msid = int(prof.get("staffId", 0) or 0)
        if old_tid == tid:
            return self.get_career_hq()

        scs = self.data["staffContracts"]["staffContracts"]
        new_scs = []
        displaced_coaches: list[dict[str, Any]] = []
        mgr_contract: dict[str, Any] | None = None

        for c in scs:
            csid = int(c.get("staffId", 0) or 0)
            ctid = int(c.get("teamId", 0) or 0)
            crole = int(c.get("role", -1))
            if csid == msid and msid > 0:
                mgr_contract = c
                continue
            if ctid == tid and crole == 0:
                displaced_coaches.append(c)
                continue
            new_scs.append(c)

        if swap_coach and old_tid > 0:
            for dc in displaced_coaches:
                dc["teamId"] = old_tid
                new_scs.append(dc)

        cur_dt = self.data.get("datetime", {"year": 2026, "month": 7, "day": 1, "hour": 0})
        if mgr_contract is None and msid > 0:
            mgr_contract = {
                "salaryYear": 500000,
                "endDate": {"hour": 0, "day": 1, "month": 1, "year": int(cur_dt.get("year", 2026)) + 3},
                "teamId": tid,
                "staffId": msid,
                "role": 0,
                "rejectAllStaffOffers": False,
            }
        if mgr_contract is not None:
            mgr_contract["teamId"] = tid
            mgr_contract["role"] = 0
            new_scs.append(mgr_contract)

        self.data["staffContracts"]["staffContracts"] = new_scs
        prof["team"] = tid
        prof["nextMatchId"] = 0
        self.rebuild_indices()
        target_team = self.teams_by_id.get(tid)
        if target_team:
            self._audit_and_fix_team_sponsors(
                target_team,
                is_user_team=True,
                t_index=self._build_tournament_sponsor_index(),
                fix=True,
            )
        self.dirty = True
        return self.get_career_hq()

    # ------------------------------------------------------------------
    # Enhanced Player Pro & Team Pro Operations
    # ------------------------------------------------------------------

    def get_player_pro(self, player_id: int) -> dict[str, Any]:
        base = self.get_player(player_id)
        p = self.players_by_id[player_id]
        tmpl_names, _, _ = self._stats_lookups()
        awards_out = []
        for idx, aw in enumerate(p.get("playerAwards") or []):
            tpl = int(aw.get("tournamentTemplate", 0) or 0)
            tid_a = int(aw.get("teamId", 0) or 0)
            atype = int(aw.get("type", 0) or 0)
            awards_out.append({
                "index": idx,
                "type": atype,
                "typeLabel": _AWARD_TYPES.get(atype, f"Type {atype}"),
                "tournamentTemplate": tpl,
                "tournamentName": tmpl_names.get(tpl, f"Template #{tpl}"),
                "year": int(aw.get("year", 0) or 0),
                "month": int(aw.get("month", 0) or 0),
                "teamId": tid_a,
                "teamName": self.teams_by_id.get(tid_a, {}).get("name", "—") if tid_a else "—",
                "top20Placement": int(aw.get("top20Placement", 0) or 0),
            })

        base["pro"] = {
            "useStartingPotential": bool(p.get("useStartingPotential", False)),
            "startingPotential": int(p.get("startingPotential", 150) or 150),
            "potentialAvg": _player_potential_avg(p),
            "practicalAvg": self._player_practical_avg(p),
            "burnout": copy.deepcopy(p.get("burnout") or {"burnoutFromPractice": 0.0, "burnoutFromMatches": 0.0}),
            "totalBurnout": _player_burnout_total(p),
            "moodScore": _player_mood_score(p),
            "mood": {
                k: round(float((p.get("mood") or {}).get(k, 0.0) or 0.0), 3)
                for k in (
                    "moodFromTournamentReputation", "moodFromBurnout", "moodFromRelationships",
                    "moodFromDialog", "moodFromPersonality", "moodFromPracticeDialog",
                )
            },
            "awards": awards_out,
            "skillHistory": self.get_player_trajectory(player_id)["series"],
            "tournamentTemplates": [{"id": k, "name": v} for k, v in sorted(tmpl_names.items(), key=lambda x: x[1].lower())],
        }
        return base

    def update_player_pro(self, player_id: int, payload: dict[str, Any]) -> dict[str, Any]:
        if self.data is None:
            raise RuntimeError("No save file is currently loaded.")
        p = self.players_by_id.get(player_id)
        if not p:
            raise ValueError(f"Player {player_id} not found.")
        self.create_snapshot(f"Before Player Edit: {p.get('name', player_id)}")
        pdata = payload.get("player") or {}
        if "useStartingPotential" in pdata:
            p["useStartingPotential"] = bool(pdata["useStartingPotential"])
        if "startingPotential" in pdata:
            p["startingPotential"] = int(_clamp(int(pdata["startingPotential"]), 50, 275))
        if "burnout" in pdata and isinstance(pdata["burnout"], dict):
            bo = p.setdefault("burnout", {"burnoutFromPractice": 0.0, "burnoutFromMatches": 0.0})
            for bk in ("burnoutFromPractice", "burnoutFromMatches"):
                if bk in pdata["burnout"]:
                    bo[bk] = float(_clamp(float(pdata["burnout"][bk]), 0.0, 1.0))
        self.update_player(player_id, payload)
        return self.get_player_pro(player_id)

    def _apply_player_wellness(self, p: dict[str, Any], reset_burnout: bool = True, max_mood: bool = True) -> None:
        if reset_burnout:
            p["burnout"] = {"burnoutFromPractice": 0.0, "burnoutFromMatches": 0.0}
            m = p.setdefault("mood", {})
            m["moodFromBurnout"] = 0.0
        if max_mood:
            m = p.setdefault("mood", {})
            m["moodFromBurnout"] = 0.0
            m["moodFromDialog"] = max(float(m.get("moodFromDialog", 0.0) or 0.0), 0.5)
            m["moodFromPracticeDialog"] = max(float(m.get("moodFromPracticeDialog", 0.0) or 0.0), 0.5)
            m["moodFromRelationships"] = max(float(m.get("moodFromRelationships", 0.0) or 0.0), 0.25)
            for mm in m.get("moodsFromMatches") or []:
                if float(mm.get("moodFromResult", 0.0) or 0.0) < 0:
                    mm["moodFromResult"] = 1.0

    def heal_player_state(self, player_id: int, reset_burnout: bool = True, max_mood: bool = True) -> dict[str, Any]:
        p = self.players_by_id.get(player_id)
        if not p:
            raise ValueError(f"Player {player_id} not found.")
        self.create_snapshot(f"Before Heal {p.get('name', player_id)}")
        self._apply_player_wellness(p, reset_burnout=reset_burnout, max_mood=max_mood)
        self.dirty = True
        return self.get_player_pro(player_id)

    def add_player_award(self, player_id: int, payload: dict[str, Any]) -> dict[str, Any]:
        p = self.players_by_id.get(player_id)
        if not p:
            raise ValueError(f"Player {player_id} not found.")
        self.create_snapshot(f"Before Add Award: {p.get('name', player_id)}")
        c = self.player_contract_by_pid.get(player_id)
        cur_dt = self.data.get("datetime", {"year": 2026, "month": 1}) if self.data else {}
        atype = int(_clamp(int(payload.get("type", 0)), 0, 3))
        p.setdefault("playerAwards", []).append({
            "type": atype,
            "tournamentTemplate": int(payload.get("tournamentTemplate", 0) or 0),
            "year": int(payload.get("year", cur_dt.get("year", 2026)) or 2026),
            "month": int(_clamp(int(payload.get("month", cur_dt.get("month", 1)) or 1), 1, 12)),
            "teamId": int(payload.get("teamId", c["teamId"] if c else 0) or 0),
            "top20Placement": int(_clamp(int(payload.get("top20Placement", 0) or 0), 0, 20)) if atype == 3 else 0,
        })
        self.dirty = True
        return self.get_player_pro(player_id)

    def delete_player_award(self, player_id: int, award_index: int) -> dict[str, Any]:
        p = self.players_by_id.get(player_id)
        if not p:
            raise ValueError(f"Player {player_id} not found.")
        aws = p.get("playerAwards") or []
        if award_index < 0 or award_index >= len(aws):
            raise ValueError(f"Award index {award_index} out of range.")
        self.create_snapshot(f"Before Delete Award: {p.get('name', player_id)}")
        aws.pop(award_index)
        self.dirty = True
        return self.get_player_pro(player_id)

    def get_team_pro(self, team_id: int) -> dict[str, Any]:
        base = self.get_team(team_id)
        t = self.teams_by_id[team_id]
        tmpl_names, tourn_by_id, _ = self._stats_lookups()
        raw_tourns = {x["id"]: x for x in self.data.get("tournaments", {}).get("tournaments", [])}

        pcs = self.get_team_player_contracts(team_id)
        all_p = [self.players_by_id[c["playerId"]] for c in pcs if c["playerId"] in self.players_by_id]
        cooldowns = sum(1 for pi in (t.get("personInterests") or []) if int(pi.get("bidStatus", 0) or 0) in (7, 8))
        active_bids = sum(1 for pi in (t.get("personInterests") or []) if 1 <= int(pi.get("bidStatus", 0) or 0) <= 6)

        trophies = []
        for th in reversed(t.get("trophyHistories") or []):
            tid_t = int(th.get("tournamentId", 0) or 0)
            tpl_t = int(th.get("tournamentTemplate", 0) or 0)
            t_name = raw_tourns.get(tid_t, {}).get("name") or tmpl_names.get(tpl_t) or f"Tournament #{tid_t}"
            trophies.append({
                "tournamentId": tid_t,
                "name": t_name,
                "year": int(th.get("year", 0) or 0),
                "spring": bool(th.get("spring", True)),
                "players": [self.players_by_id.get(pid, {}).get("name", f"#{pid}") for pid in (th.get("winningPlayerIds") or [])],
            })

        t_index = self._build_tournament_sponsor_index()
        bonus_tournaments = self._list_bonus_tournaments(t_index)

        catalog = [
            {
                "id": int(sp.get("id", 0)),
                "name": sp.get("name", ""),
                "logo": str(sp.get("logo", "") or ""),
                "reputation": int(sp.get("reputation", 1) or 1),
                "fixedMonthlyContribution": int(sp.get("fixedMonthlyContribution", 0) or 0),
                "bonusPayout": int(sp.get("bonusPayout", 0) or 0),
                "bonusPositionRequirement": int(sp.get("bonusPositionRequirement", 4) or 4),
                "potentialBonusTournamentTemplate": int(sp.get("potentialBonusTournamentTemplate", 0) or 0),
            }
            for sp in self.data.get("sponsors", {}).get("sponsors", [])
        ]
        catalog.sort(key=lambda x: (-x["reputation"], -x["fixedMonthlyContribution"], x["name"]))

        sponsors_out = copy.deepcopy(t.get("sponsors") or [])
        for sp in sponsors_out:
            btid = int(sp.get("bonusTournamentId", 0) or 0)
            pos_req = int(sp.get("bonusPositionRequirement", 1) or 1)
            t_info = t_index.get(btid)
            valid_bt = bool(
                t_info
                and t_info["stageCount"] >= 1
                and t_info["maxStageParticipants"] >= 1
                and 1 <= pos_req <= t_info["maxStageParticipants"]
            )
            sp["_bonusTournamentName"] = t_info["name"] if t_info else f"Missing / Invalid (#{btid})"
            sp["_bonusTournamentValid"] = valid_bt
            sp["_bonusTournamentMaxPos"] = int(t_info["maxStageParticipants"]) if t_info else 0
            sp["_dealLengthValid"] = self._is_valid_datetime(sp.get("dealLength"))

        base["pro"] = {
            "rankingHistory": [int(x) for x in (t.get("rankingHistory") or [])[-36:]],
            "sponsors": sponsors_out,
            "sponsorCatalog": catalog,
            "bonusTournaments": bonus_tournaments,
            "trophies": trophies,
            "squadHealth": {
                "avgBurnout": round(sum(_player_burnout_total(p) for p in all_p) / max(len(all_p), 1), 3) if all_p else 0.0,
                "avgMood": round(sum(_player_mood_score(p) for p in all_p) / max(len(all_p), 1), 2) if all_p else 0.0,
                "cooldowns": cooldowns,
                "activeBids": active_bids,
            },
        }
        return base

    def manage_team_sponsor(self, team_id: int, payload: dict[str, Any]) -> dict[str, Any]:
        t = self.teams_by_id.get(team_id)
        if not t:
            raise ValueError(f"Team {team_id} not found.")
        mode = str(payload.get("mode", "update")).lower()
        sponsors = t.setdefault("sponsors", [])
        cur_dt = self._sanitize_datetime(
            self.data.get("datetime") if self.data else None,
            {"hour": 0, "day": 15, "month": 1, "year": 2026},
        )
        t_index = self._build_tournament_sponsor_index()

        def _validate_explicit_tid(pref_tid: int) -> None:
            if pref_tid > 0:
                info = t_index.get(pref_tid)
                if not info or info["stageCount"] < 1 or info["maxStageParticipants"] < 1:
                    raise ValueError(f"Bonus tournament #{pref_tid} is invalid or has no stages.")

        if mode == "delete":
            idx = int(payload.get("index", -1))
            if idx < 0 or idx >= len(sponsors):
                raise ValueError(f"Sponsor index {idx} out of range.")
            self.create_snapshot(f"Before Sponsor {mode}: {t.get('name', team_id)}")
            sponsors.pop(idx)
        elif mode == "add":
            cat_list = self.data.get("sponsors", {}).get("sponsors", []) if self.data else []
            default_logo = next((str(s.get("logo", "")) for s in cat_list if s.get("logo")), "axe")
            cat_id = int(payload.get("sponsorId", 0) or 0)
            template_sp = next(
                (copy.deepcopy(s) for s in cat_list if int(s.get("id", 0) or 0) == cat_id),
                None,
            )
            if not template_sp:
                template_sp = {
                    "id": cat_id or 1,
                    "reputation": int(_clamp(int(payload.get("reputation", 5) or 5), 1, 10)),
                    "name": str(payload.get("name", "Custom Sponsor")).strip() or "Custom Sponsor",
                    "logo": str(payload.get("logo", "") or "").strip() or default_logo,
                    "expiry": self._add_days_to_dt(cur_dt, 14),
                    "dealLength": {"hour": 13, "day": 15, "month": 6, "year": cur_dt["year"] + 1},
                    "fixedMonthlyContribution": 50000,
                    "potentialBonusTournamentTemplate": 9,
                    "bonusTournamentId": 0,
                    "bonusPositionRequirement": 4,
                    "bonusPayout": 100000,
                    "slot": 0,
                    "accepted": True,
                }
            if not str(template_sp.get("logo", "") or "").strip():
                template_sp["logo"] = default_logo

            accepted = bool(payload.get("accepted", True))
            req_slot = int(payload.get("slot", 0) or 0)
            replace_slot = bool(payload.get("replaceSlot", False))
            pop_idx: int | None = None

            if accepted:
                used_slots = {
                    int(s.get("slot", 0) or 0): i
                    for i, s in enumerate(sponsors)
                    if s.get("accepted") and int(s.get("slot", 0) or 0) in (1, 2, 3)
                }
                if req_slot in (1, 2, 3):
                    if req_slot in used_slots:
                        if replace_slot:
                            pop_idx = used_slots[req_slot]
                        else:
                            raise ValueError(
                                f"Sponsor slot {req_slot} is already occupied. Enable replace or remove the existing sponsor first."
                            )
                    assigned_slot = req_slot
                else:
                    free_slot = next((s for s in (1, 2, 3) if s not in used_slots), None)
                    if free_slot is None:
                        raise ValueError(
                            "All 3 active sponsor slots (1-3) are occupied. Pick a slot to replace, remove an existing sponsor, or add as a Waiting Offer."
                        )
                    assigned_slot = free_slot
            else:
                waiting_cnt = sum(1 for s in sponsors if not s.get("accepted"))
                if waiting_cnt >= 3:
                    raise ValueError(
                        "Team already has 3 waiting sponsor offers (game UI limit). Accept or remove one first."
                    )
                assigned_slot = 0

            pref_tid = int(payload.get("bonusTournamentId", 0) or 0)
            _validate_explicit_tid(pref_tid)

            if "reputation" in payload and payload["reputation"] is not None:
                template_sp["reputation"] = int(_clamp(int(payload["reputation"]), 1, 10))
            else:
                template_sp["reputation"] = int(_clamp(int(template_sp.get("reputation", 5) or 5), 1, 10))
            if "fixedMonthlyContribution" in payload and payload["fixedMonthlyContribution"] is not None:
                template_sp["fixedMonthlyContribution"] = max(0, min(_INT32_MAX, int(payload["fixedMonthlyContribution"])))
            else:
                template_sp["fixedMonthlyContribution"] = max(
                    0, min(_INT32_MAX, int(template_sp.get("fixedMonthlyContribution", 50000) or 0))
                )
            if "bonusPayout" in payload and payload["bonusPayout"] is not None:
                template_sp["bonusPayout"] = max(0, min(_INT32_MAX, int(payload["bonusPayout"])))
            else:
                template_sp["bonusPayout"] = max(0, min(_INT32_MAX, int(template_sp.get("bonusPayout", 100000) or 0)))

            pos_req = max(
                1,
                int(
                    payload["bonusPositionRequirement"]
                    if ("bonusPositionRequirement" in payload and payload["bonusPositionRequirement"] is not None)
                    else (template_sp.get("bonusPositionRequirement", 4) or 4)
                ),
            )
            excl_tids = {
                int(s.get("bonusTournamentId", 0) or 0)
                for i, s in enumerate(sponsors)
                if i != pop_idx
            }
            chosen, clamped_pos, suggested_dl = self._pick_valid_bonus_tournament(
                preferred_tid=pref_tid,
                template_id=int(template_sp.get("potentialBonusTournamentTemplate", 0) or 0),
                sponsor_rep=int(template_sp["reputation"]),
                pos_req=pos_req,
                exclude_tids=excl_tids,
                t_index=t_index,
            )

            template_sp["bonusTournamentId"] = chosen["id"]
            template_sp["potentialBonusTournamentTemplate"] = chosen["template"]
            template_sp["bonusPositionRequirement"] = clamped_pos

            dl_in = copy.deepcopy(suggested_dl)
            if "endYear" in payload and payload["endYear"] is not None:
                dl_in["year"] = max(2020, min(2150, int(payload["endYear"])))
            if "endMonth" in payload and payload["endMonth"] is not None:
                dl_in["month"] = max(1, min(12, int(payload["endMonth"])))
            template_sp["dealLength"] = self._sanitize_datetime(dl_in, suggested_dl)
            template_sp["expiry"] = self._sanitize_datetime(self._add_days_to_dt(cur_dt, 14), cur_dt)
            template_sp["accepted"] = accepted
            template_sp["slot"] = assigned_slot

            self.create_snapshot(f"Before Sponsor {mode}: {t.get('name', team_id)}")
            if pop_idx is not None:
                sponsors.pop(pop_idx)
            sponsors.append(template_sp)
        elif mode == "update":
            idx = int(payload.get("index", -1))
            if idx < 0 or idx >= len(sponsors):
                raise ValueError(f"Sponsor index {idx} out of range.")
            sp = sponsors[idx]

            was_accepted = bool(sp.get("accepted", False))
            old_slot = int(sp.get("slot", 0) or 0)
            new_accepted = bool(payload["accepted"]) if "accepted" in payload else was_accepted
            req_slot = int(payload["slot"]) if ("slot" in payload and payload["slot"] is not None) else old_slot
            replace_slot = bool(payload.get("replaceSlot", False))

            cur_used = {
                int(s.get("slot", 0) or 0): i
                for i, s in enumerate(sponsors)
                if i != idx and s.get("accepted") and int(s.get("slot", 0) or 0) in (1, 2, 3)
            }
            swap_other: dict[str, Any] | None = None
            pop_other: dict[str, Any] | None = None
            if new_accepted:
                if req_slot in (1, 2, 3):
                    if req_slot in cur_used:
                        other_sp = sponsors[cur_used[req_slot]]
                        if was_accepted and old_slot in (1, 2, 3):
                            swap_other = other_sp
                            new_slot = req_slot
                        elif replace_slot:
                            pop_other = other_sp
                            new_slot = req_slot
                        else:
                            raise ValueError(f"Sponsor slot {req_slot} is already occupied.")
                    else:
                        new_slot = req_slot
                else:
                    if was_accepted and old_slot in (1, 2, 3) and old_slot not in cur_used:
                        new_slot = old_slot
                    else:
                        free_slot = next((s for s in (1, 2, 3) if s not in cur_used), None)
                        if free_slot is None:
                            raise ValueError("All 3 active sponsor slots (1-3) are occupied.")
                        new_slot = free_slot
            else:
                waiting_cnt = sum(1 for i, s in enumerate(sponsors) if i != idx and not s.get("accepted"))
                if waiting_cnt >= 3:
                    raise ValueError(
                        "Team already has 3 waiting sponsor offers (game UI limit). Accept or remove one first."
                    )
                new_slot = 0

            pref_tid_in = int(payload["bonusTournamentId"] or 0) if "bonusTournamentId" in payload else None
            if pref_tid_in is not None:
                _validate_explicit_tid(pref_tid_in)

            self.create_snapshot(f"Before Sponsor {mode}: {t.get('name', team_id)}")
            if swap_other is not None:
                swap_other["slot"] = old_slot
            if pop_other is not None:
                sponsors.remove(pop_other)

            if "fixedMonthlyContribution" in payload and payload["fixedMonthlyContribution"] is not None:
                sp["fixedMonthlyContribution"] = max(0, min(_INT32_MAX, int(payload["fixedMonthlyContribution"])))
            if "bonusPayout" in payload and payload["bonusPayout"] is not None:
                sp["bonusPayout"] = max(0, min(_INT32_MAX, int(payload["bonusPayout"])))
            if "reputation" in payload and payload["reputation"] is not None:
                sp["reputation"] = int(_clamp(int(payload["reputation"]), 1, 10))
            sp["accepted"] = new_accepted
            sp["slot"] = new_slot

            cur_btid = int(sp.get("bonusTournamentId", 0) or 0)
            req_pos = max(
                1,
                int(
                    payload["bonusPositionRequirement"]
                    if ("bonusPositionRequirement" in payload and payload["bonusPositionRequirement"] is not None)
                    else (sp.get("bonusPositionRequirement", 4) or 4)
                ),
            )
            cur_info = t_index.get(cur_btid)
            cur_btid_valid = bool(cur_info and cur_info["stageCount"] >= 1 and cur_info["maxStageParticipants"] >= 1)

            if pref_tid_in is not None or not cur_btid_valid:
                excl_tids = {int(s.get("bonusTournamentId", 0) or 0) for s in sponsors if s is not sp}
                chosen, clamped_pos, suggested_dl = self._pick_valid_bonus_tournament(
                    preferred_tid=pref_tid_in or 0,
                    template_id=int(sp.get("potentialBonusTournamentTemplate", 0) or 0),
                    sponsor_rep=int(sp.get("reputation", 5) or 5),
                    pos_req=req_pos,
                    exclude_tids=excl_tids,
                    t_index=t_index,
                )
                sp["bonusTournamentId"] = chosen["id"]
                sp["potentialBonusTournamentTemplate"] = chosen["template"]
                sp["bonusPositionRequirement"] = clamped_pos
            else:
                assert cur_info is not None
                sp["bonusPositionRequirement"] = max(1, min(req_pos, int(cur_info["maxStageParticipants"])))
                end_base = cur_info["endDatetime"] if self._is_valid_datetime(cur_info.get("endDatetime")) else cur_dt
                suggested_dl = self._add_months_to_dt(end_base, 1)
                suggested_dl["day"] = 15
                suggested_dl["hour"] = 13

            dl_in = copy.deepcopy(sp.get("dealLength")) if isinstance(sp.get("dealLength"), dict) else {}
            if "endYear" in payload and payload["endYear"] is not None:
                dl_in["year"] = max(2020, min(2150, int(payload["endYear"])))
            if "endMonth" in payload and payload["endMonth"] is not None:
                dl_in["month"] = max(1, min(12, int(payload["endMonth"])))
            sp["dealLength"] = self._sanitize_datetime(dl_in, suggested_dl)

            if not sp.get("accepted") or not self._is_valid_datetime(sp.get("expiry")):
                sp["expiry"] = self._sanitize_datetime(sp.get("expiry"), self._add_days_to_dt(cur_dt, 14))
        else:
            raise ValueError(f"Unknown sponsor mode: {mode}")

        self.dirty = True
        return self.get_team_pro(team_id)

    def heal_team_squad(
        self, team_id: int, reset_burnout: bool = True, max_mood: bool = True, clear_cooldowns: bool = False
    ) -> dict[str, Any]:
        t = self.teams_by_id.get(team_id)
        if not t:
            raise ValueError(f"Team {team_id} not found.")
        self.create_snapshot(f"Before Heal Squad: {t.get('name', team_id)}")
        healed = 0
        for c in self.get_team_player_contracts(team_id):
            p = self.players_by_id.get(c["playerId"])
            if p:
                self._apply_player_wellness(p, reset_burnout=reset_burnout, max_mood=max_mood)
                healed += 1
        cd_cleared = 0
        if clear_cooldowns and "personInterests" in t:
            before = len(t["personInterests"])
            t["personInterests"] = [pi for pi in t["personInterests"] if int(pi.get("bidStatus", 0) or 0) not in (7, 8)]
            cd_cleared = before - len(t["personInterests"])
        self.dirty = True
        return {"healedPlayers": healed, "cooldownsCleared": cd_cleared, "team": self.get_team_pro(team_id)}

    # ------------------------------------------------------------------
    # Player Growth & Trajectory Lab
    # ------------------------------------------------------------------

    def _ensure_growth_index(self) -> dict[int, list[dict[str, Any]]]:
        if self._growth_cache is not None:
            return self._growth_cache
        assert self.data is not None
        by_pid_ym: dict[int, dict[tuple[int, int], dict[int, float]]] = {}
        for row in self.data.get("playerSkillHistories", {}).get("playerSkillHistories", []) or []:
            pid = int(row.get("playerId", 0) or 0)
            sid = int(row.get("skillId", 0) or 0)
            yy = int(row.get("year", 0) or 0)
            mm = int(row.get("month", 0) or 0)
            val = float(row.get("skillLevel", 0.0) or 0.0)
            if pid and sid and yy:
                by_pid_ym.setdefault(pid, {}).setdefault((yy, mm), {})[sid] = val

        series_by_pid: dict[int, list[dict[str, Any]]] = {}
        for pid, ym_map in by_pid_ym.items():
            pts = []
            for (yy, mm), sdict in sorted(ym_map.items()):
                mech = [sdict[k] for k in _MECH_IDS if k in sdict]
                weap = [sdict[k] for k in _WEAP_IDS if k in sdict]
                ment = [sdict[k] for k in _MENTAL_IDS if k in sdict]
                prac = [sdict[k] for k in _PRACTICAL_IDS if k in sdict]
                all_v = prac or list(sdict.values())
                if not all_v:
                    continue
                pts.append({
                    "year": yy,
                    "month": mm,
                    "label": f"{yy}-{mm:02d}",
                    "overall": round(sum(all_v) / len(all_v), 2),
                    "mechanics": round(sum(mech) / len(mech), 2) if mech else 0.0,
                    "weapons": round(sum(weap) / len(weap), 2) if weap else 0.0,
                    "mental": round(sum(ment) / len(ment), 2) if ment else 0.0,
                    "skills": {str(k): round(v, 2) for k, v in sdict.items()},
                })
            if pts:
                series_by_pid[pid] = pts
        self._growth_cache = series_by_pid
        return series_by_pid

    def get_growth_lab(self, min_months: int = 2) -> dict[str, Any]:
        if self.data is None:
            return {"loaded": False}
        series_map = self._ensure_growth_index()
        min_m = max(1, int(min_months or 2))
        rows = []
        all_labels: set[str] = set()

        for pid, p in self.players_by_id.items():
            c = self.player_contract_by_pid.get(pid)
            tid = c["teamId"] if c else 0
            tname = self.teams_by_id.get(tid, {}).get("name", "Free Agent") if tid else "Free Agent"
            cur_avg = _player_avg_skill(p)
            pot_avg = _player_potential_avg(p)
            pts = series_map.get(pid, [])
            for pt in pts:
                all_labels.add(pt["label"])
            if len(pts) >= min_m:
                start_pt, end_pt = pts[0], pts[-1]
                delta = round(end_pt["overall"] - start_pt["overall"], 2)
                mech_d = round(end_pt["mechanics"] - start_pt["mechanics"], 2)
                weap_d = round(end_pt["weapons"] - start_pt["weapons"], 2)
                ment_d = round(end_pt["mental"] - start_pt["mental"], 2)
                start_ovr = start_pt["overall"]
                end_ovr = end_pt["overall"]
                span = f"{start_pt['label']} → {end_pt['label']}"
            else:
                delta = mech_d = weap_d = ment_d = 0.0
                start_ovr = end_ovr = cur_avg
                span = "-"

            rows.append({
                "playerId": pid,
                "name": p.get("name", ""),
                "age": int(p.get("age", 0) or 0),
                "nationName": gd.NATIONS.get(p.get("nation", 0), ""),
                "teamId": tid,
                "teamName": tname,
                "monthsTracked": len(pts),
                "span": span,
                "startOverall": start_ovr,
                "endOverall": end_ovr,
                "currentAvg": cur_avg,
                "potentialAvg": pot_avg,
                "ceilingGap": round(max(0.0, pot_avg - cur_avg), 2),
                "overallDelta": delta,
                "mechDelta": mech_d,
                "weapDelta": weap_d,
                "mentDelta": ment_d,
                "useStartingPotential": bool(p.get("useStartingPotential", False)),
                "startingPotential": int(p.get("startingPotential", 0) or 0),
            })

        tracked = [r for r in rows if r["monthsTracked"] >= min_m]
        risers = sorted(tracked, key=lambda r: (-r["overallDelta"], -r["endOverall"]))[:60]
        decliners = sorted(tracked, key=lambda r: (r["overallDelta"], r["endOverall"]))[:60]
        wonderkids = sorted([r for r in rows if r["age"] <= 20], key=lambda r: (-r["overallDelta"], -r["currentAvg"], -r["potentialAvg"]))[:60]
        untapped = sorted(rows, key=lambda r: (-r["ceilingGap"], -r["potentialAvg"], r["age"]))[:60]

        return {
            "loaded": True,
            "monthsSpan": sorted(all_labels),
            "trackedCount": len(tracked),
            "totalPlayers": len(rows),
            "risers": risers,
            "decliners": decliners,
            "wonderkids": wonderkids,
            "untappedCeiling": untapped,
        }

    def get_player_trajectory(self, player_id: int) -> dict[str, Any]:
        p = self.players_by_id.get(player_id)
        if not p:
            raise ValueError(f"Player {player_id} not found.")
        series_map = self._ensure_growth_index()
        pts = series_map.get(player_id, [])
        c = self.player_contract_by_pid.get(player_id)
        tid = c["teamId"] if c else 0
        return {
            "playerId": player_id,
            "name": p.get("name", ""),
            "age": int(p.get("age", 0) or 0),
            "teamName": self.teams_by_id.get(tid, {}).get("name", "Free Agent") if tid else "Free Agent",
            "currentAvg": _player_avg_skill(p),
            "potentialAvg": _player_potential_avg(p),
            "series": pts,
        }

    # ------------------------------------------------------------------
    # What-If Roster Sandbox & Matchup Simulator
    # ------------------------------------------------------------------

    def _sandbox_player_metrics(self, pids: list[int]) -> dict[str, Any]:
        players = [self.players_by_id[pid] for pid in pids if pid in self.players_by_id]
        if not players:
            return {
                "avgSkill": 0.0, "mechAvg": 0.0, "weaponAvg": 0.0, "mentalAvg": 0.0,
                "avgAge": 0.0, "totalSalary": 0, "power28": 0.0, "players": [],
            }
        prac = [self._player_practical_avg(p) for p in players]
        mechs = []
        weaps = []
        ments = []
        salaries = []
        p_rows = []
        for p in players:
            sk = p.get("skills", {})
            c = self.player_contract_by_pid.get(p["id"])
            sal = int(c.get("salaryYear", 0) or 0) if c else 0
            salaries.append(sal)
            mechs.append(sum(float(sk.get(k, 10.0) or 10.0) for k in self._MECH_KEYS) / len(self._MECH_KEYS))
            weaps.append(sum(float(sk.get(k, 10.0) or 10.0) for k in self._WEAPON_KEYS) / len(self._WEAPON_KEYS))
            ments.append(sum(float(sk.get(k, 10.0) or 10.0) for k in self._MENTAL_KEYS) / len(self._MENTAL_KEYS))
            pers = p.get("personality", {})
            langs = [
                f"{gd.LANGUAGES.get(int(lg.get('languageId', 0)), '?')} ({int(lg.get('languageSkill', 0))})"
                for lg in (p.get("languagesSpoken") or []) if int(lg.get("languageSkill", 0) or 0) >= 8
            ]
            p_rows.append({
                "playerId": p["id"],
                "name": p.get("name", ""),
                "age": int(p.get("age", 0) or 0),
                "teamName": self.teams_by_id.get(c["teamId"], {}).get("name", "Free Agent") if c and c.get("teamId") in self.teams_by_id else "Free Agent",
                "practicalAvg": round(self._player_practical_avg(p), 2),
                "avgSkill": _player_avg_skill(p),
                "salaryYear": sal,
                "desireToIgl": int(pers.get("desireToIgl", 0) or 0),
                "desireToAwp": int(pers.get("desireToAwp", 0) or 0),
                "leadership": round(float(sk.get("leadership", 10.0) or 10.0), 1),
                "snipers": round(float(sk.get("snipers", 10.0) or 10.0), 1),
                "languages": langs,
            })

        avg_s = sum(prac) / len(prac)
        return {
            "avgSkill": round(avg_s, 2),
            "mechAvg": round(sum(mechs) / len(mechs), 2),
            "weaponAvg": round(sum(weaps) / len(weaps), 2),
            "mentalAvg": round(sum(ments) / len(ments), 2),
            "avgAge": round(sum(float(p.get("age", 0) or 0) for p in players) / len(players), 1),
            "totalSalary": sum(salaries),
            "power28": round(avg_s ** 2.8, 2),
            "players": p_rows,
        }

    def simulate_roster(self, team_id: int, player_ids: list[int], vs_team_id: int = 0) -> dict[str, Any]:
        if self.data is None:
            raise RuntimeError("No save file is currently loaded.")
        team = self.teams_by_id.get(int(team_id))
        if not team:
            raise ValueError(f"Team #{team_id} not found.")
        seen: set[int] = set()
        pids: list[int] = []
        for raw_id in player_ids:
            pid = int(raw_id)
            if pid not in self.players_by_id:
                raise ValueError(f"Player #{pid} not found.")
            if pid not in seen:
                seen.add(pid)
                pids.append(pid)
        if not (1 <= len(pids) <= 5):
            raise ValueError("Sandbox requires between 1 and 5 unique players.")

        cur_pcs = self.get_team_player_contracts(int(team_id))
        cur_pids = [c["playerId"] for c in cur_pcs if not c.get("benched") and c["playerId"] in self.players_by_id][:5]
        baseline = self._sandbox_player_metrics(cur_pids)
        sim = self._sandbox_player_metrics(pids)

        # Compute Bo3 odds vs current Top-10 ranked teams (excluding this team)
        ranked_teams = []
        for t in self.data["teams"]["teams"]:
            tid_o = t["id"]
            if tid_o == int(team_id):
                continue
            pcs_o = self.get_team_player_contracts(tid_o)
            st_o = [c["playerId"] for c in pcs_o if not c.get("benched") and c["playerId"] in self.players_by_id][:5]
            if len(st_o) < 5:
                continue
            rh = t.get("rankingHistory") or []
            wr = int(rh[-1]) if rh else 0
            met = self._sandbox_player_metrics(st_o)
            ranked_teams.append((wr == 0, wr or 9999, -met["avgSkill"], tid_o, t.get("name", ""), met, st_o))
        ranked_teams.sort()
        top10 = ranked_teams[:10]

        def _series_odds(p_a: float, p_b: float) -> tuple[float, float, float]:
            tot = p_a + p_b
            bo1 = (p_a / tot) if tot > 0 else 0.5
            bo3 = (bo1 ** 2) * (3.0 - 2.0 * bo1)
            bo5 = (bo1 ** 3) * (10.0 - 15.0 * bo1 + 6.0 * (bo1 ** 2))
            return round(bo1 * 100.0, 1), round(bo3 * 100.0, 1), round(bo5 * 100.0, 1)

        base_t10_bo3 = []
        sim_t10_bo3 = []
        for _, _, _, _, _, om, _ in top10:
            if baseline["power28"] > 0:
                base_t10_bo3.append(_series_odds(baseline["power28"], om["power28"])[1])
            sim_t10_bo3.append(_series_odds(sim["power28"], om["power28"])[1])

        # Specific opponent head-to-head
        opp_entry = next((r for r in ranked_teams if r[3] == int(vs_team_id)), ranked_teams[0] if ranked_teams else None)
        vs_opp = None
        if opp_entry:
            _, wr_o, _, oid, oname, om, opids = opp_entry
            bo1, bo3, bo5 = _series_odds(sim["power28"], om["power28"])
            vs_opp = {
                "teamId": oid,
                "teamName": oname,
                "worldRank": wr_o if wr_o < 9999 else 0,
                "avgSkill": om["avgSkill"],
                "bo1Pct": bo1,
                "bo3Pct": bo3,
                "bo5Pct": bo5,
                "skillDelta": round(sim["avgSkill"] - om["avgSkill"], 2),
            }

        # Language comms check (>= 12 fluency)
        lang_counts: dict[int, int] = {}
        player_lang_sets: dict[int, set[int]] = {}
        for pid in pids:
            p = self.players_by_id[pid]
            fset = {int(lg.get("languageId", 0)) for lg in (p.get("languagesSpoken") or []) if int(lg.get("languageSkill", 0) or 0) >= 12}
            player_lang_sets[pid] = fset
            for lid in fset:
                lang_counts[lid] = lang_counts.get(lid, 0) + 1
        shared_langs = [gd.LANGUAGES.get(lid, f"#{lid}") for lid, cnt in sorted(lang_counts.items()) if cnt == len(pids)]
        best_lang_id = max(lang_counts.items(), key=lambda kv: (kv[1], 1 if kv[0] == 13 else 0))[0] if lang_counts else 0
        best_lang_name = gd.LANGUAGES.get(best_lang_id, "None") if best_lang_id else "None"
        non_fluent = [
            self.players_by_id[pid].get("name", f"#{pid}")
            for pid in pids if best_lang_id and best_lang_id not in player_lang_sets.get(pid, set())
        ]

        # Relationships inside lineup
        friends = []
        rivals = []
        for rel in self.data.get("playerRelationships", {}).get("playerRelationships", []):
            p1 = int(rel.get("player1Id", 0) or 0)
            p2 = int(rel.get("player2Id", 0) or 0)
            if p1 in seen and p2 in seen:
                rtype = int(rel.get("type", 1) or 0)
                pair_lbl = f"{self.players_by_id[p1].get('name')} ↔ {self.players_by_id[p2].get('name')}"
                if rtype == 0:
                    rivals.append(pair_lbl)
                else:
                    friends.append(f"{pair_lbl} ({gd.RELATIONSHIP_TYPES.get(rtype, 'Bond')})")

        # Roles check
        primary_igls = [r["name"] for r in sim["players"] if r["desireToIgl"] >= 15]
        primary_awps = [r["name"] for r in sim["players"] if r["desireToAwp"] >= 15]
        role_warnings = []
        if not primary_igls and not any(r["desireToIgl"] >= 10 for r in sim["players"]):
            role_warnings.append("No natural IGL (nobody has Desire to IGL >= 10)")
        if not primary_awps and not any(r["desireToAwp"] >= 10 for r in sim["players"]):
            role_warnings.append("No dedicated AWPer (nobody has Desire to AWP >= 10)")
        if len(primary_awps) > 1:
            role_warnings.append(f"AWP overlap: {', '.join(primary_awps)} all want Primary AWP")
        if rivals:
            role_warnings.append(f"{len(rivals)} Rivalry inside starting 5")

        # 7-map pool comfort + preference vs opponent
        def _map_scores(mp_pids: list[int]) -> dict[int, tuple[float, int]]:
            out = {}
            for mid_m in self.maps_by_id:
                vals = []
                likes = 0
                for pid_x in mp_pids:
                    px = self.players_by_id.get(pid_x, {})
                    atts = [float(a.get("roleComfort", 5)) for a in (px.get("mapPositionAttributes") or []) if int(a.get("mapId", 0) or 0) == mid_m]
                    if atts:
                        vals.append(max(atts))
                    for op in px.get("mapOpinions") or []:
                        if int(op.get("mapId", 0) or 0) == mid_m and op.get("like"):
                            likes += 1
                out[mid_m] = (round(sum(vals) / len(vals), 2) if vals else 5.0, likes)
            return out

        sim_maps = _map_scores(pids)
        opp_maps = _map_scores(opp_entry[6]) if opp_entry else {}
        map_pool = [
            {
                "mapId": mid_m,
                "mapName": m_obj.get("name", f"Map {mid_m}"),
                "comfort": sim_maps[mid_m][0],
                "likes": sim_maps[mid_m][1],
                "oppComfort": opp_maps.get(mid_m, (5.0, 0))[0] if opp_maps else None,
            }
            for mid_m, m_obj in self.maps_by_id.items()
        ]

        return {
            "teamId": int(team_id),
            "teamName": team.get("name", ""),
            "baseline": baseline,
            "simulated": sim,
            "skillDiff": round(sim["avgSkill"] - baseline["avgSkill"], 2),
            "salaryDiff": sim["totalSalary"] - baseline["totalSalary"],
            "baseTop10Bo3Pct": round(sum(base_t10_bo3) / len(base_t10_bo3), 1) if base_t10_bo3 else 0.0,
            "simTop10Bo3Pct": round(sum(sim_t10_bo3) / len(sim_t10_bo3), 1) if sim_t10_bo3 else 0.0,
            "vsOpponent": vs_opp,
            "comms": {
                "sharedLanguages": shared_langs,
                "bestLanguage": best_lang_name,
                "bestLanguageCoverage": lang_counts.get(best_lang_id, 0) if best_lang_id else 0,
                "missingFluency": non_fluent,
            },
            "chemistry": {"friends": friends, "rivals": rivals},
            "roles": {
                "primaryIgls": primary_igls,
                "primaryAwps": primary_awps,
                "warnings": role_warnings,
            },
            "mapPool": map_pool,
        }

    def commit_roster_sandbox(self, team_id: int, player_ids: list[int]) -> dict[str, Any]:
        if self.data is None:
            raise RuntimeError("No save file is currently loaded.")
        tid = int(team_id)
        if tid not in self.teams_by_id:
            raise ValueError(f"Team #{tid} not found.")
        seen: set[int] = set()
        pids: list[int] = []
        for raw_id in player_ids:
            pid = int(raw_id)
            if pid not in self.players_by_id:
                raise ValueError(f"Player #{pid} not found.")
            if pid not in seen:
                seen.add(pid)
                pids.append(pid)
        if not (1 <= len(pids) <= 5):
            raise ValueError("Commit requires 1 to 5 unique players.")

        self.create_snapshot(f"Before Roster Sandbox Commit -> {self.teams_by_id[tid].get('name', tid)}")
        team = self.teams_by_id[tid]

        # Bench existing starters of target team not in desired 5
        for c in self.get_team_player_contracts(tid):
            if not c.get("benched") and c["playerId"] not in seen:
                c["benched"] = True
                self.remove_player_from_tactics(team, c["playerId"])

        # Sign / unbench the desired starters
        for pid in pids:
            existing = self.player_contract_by_pid.get(pid)
            if existing and int(existing.get("teamId", 0)) == tid:
                existing["benched"] = False
            else:
                self.transfer_player({"playerId": pid, "targetTeamId": tid, "joinBenched": False})

        self.rebuild_indices()
        tactics_res = self.recalculate_ai_tactics(tid)
        self.dirty = True
        return {
            "committed": True,
            "tactics": tactics_res,
            "simulation": self.simulate_roster(tid, pids),
        }

    # ------------------------------------------------------------------
    # Tournament Hub & Fair-Award Retroactive Patcher
    # ------------------------------------------------------------------

    def list_tournaments_hub(self) -> dict[str, Any]:
        if self.data is None:
            return {"loaded": False}
        base_ev = self.get_event_stats()
        ev_map = {e["id"]: e for e in base_ev.get("events", [])}
        tournaments = self.data.get("tournaments", {}).get("tournaments", [])

        rows = []
        mismatches = 0
        # Evaluate MVP mismatches on awarded MVP events (reputation >= 13)
        for ev in base_ev.get("events", []):
            t_raw = next((x for x in tournaments if int(x.get("id", 0)) == ev["id"]), {})
            rec_mvp = ""
            fair_mvp = ""
            mismatch = False
            if ev["hasRecordedAwards"] and ev["reputation"] >= 13:
                det = self.get_event_stats(ev["id"])
                rm = (det.get("event") or {}).get("recordedMvp")
                fm = (det.get("event") or {}).get("fairMvp")
                rec_mvp = rm["playerName"] if rm else ""
                fair_mvp = fm["playerName"] if fm else ""
                if rm and fm and rm["playerId"] != fm["playerId"]:
                    mismatch = True
                    mismatches += 1
            rows.append({
                **ev,
                "awardSlots": self._awards_for_reputation(ev["reputation"]),
                "bestOfFiveGrandFinals": bool(t_raw.get("bestOfFiveGrandFinals", False)),
                "stickerMoneyLow": int(t_raw.get("stickerMoneyLow", 0) or 0),
                "stickerMoneyHigh": int(t_raw.get("stickerMoneyHigh", 0) or 0),
                "stickerMoneyGranted": int(t_raw.get("stickerMoneyGranted", 0) or 0),
                "recordedMvpName": rec_mvp,
                "fairMvpName": fair_mvp,
                "mvpMismatch": mismatch,
            })

        # Also include unplayed/upcoming tournaments at end
        for t in tournaments:
            tid = int(t.get("id", 0) or 0)
            if tid in ev_map:
                continue
            rep = int(t.get("reputation", 1) or 1)
            slots = self._awards_for_reputation(rep)
            rows.append({
                "id": tid,
                "name": t.get("name") or f"Tournament #{tid}",
                "template": int(t.get("template", 0) or 0),
                "reputation": rep,
                "tierLabel": slots["tierLabel"],
                "awardSlots": slots,
                "year": 0,
                "month": 0,
                "date": "Upcoming",
                "matchCount": 0,
                "championTeamId": 0,
                "championName": "—",
                "awardsCount": 0,
                "hasRecordedAwards": False,
                "bestOfFiveGrandFinals": bool(t.get("bestOfFiveGrandFinals", False)),
                "stickerMoneyLow": int(t.get("stickerMoneyLow", 0) or 0),
                "stickerMoneyHigh": int(t.get("stickerMoneyHigh", 0) or 0),
                "stickerMoneyGranted": int(t.get("stickerMoneyGranted", 0) or 0),
                "recordedMvpName": "",
                "fairMvpName": "",
                "mvpMismatch": False,
            })

        years_found = {
            int(a.get("year", 0) or 0)
            for p in self.data.get("players", {}).get("players", [])
            for a in (p.get("playerAwards") or [])
            if int(a.get("type", -1)) in (0, 2, 3) and int(a.get("year", 0) or 0) >= 2000
        }
        years_found.update(
            int(cs.get("year", 0) or 0)
            for cs in self.data.get("playerCareerStats", {}).get("playerCareerStats", [])
            if int(cs.get("year", 0) or 0) >= 2000
        )
        cur_yr = int((self.data.get("datetime") or {}).get("year", 2026) or 2026)
        if not years_found:
            years_found.add(cur_yr)

        return {
            "loaded": True,
            "total": len(rows),
            "playedCount": len(ev_map),
            "mvpMismatchCount": mismatches,
            "awardYears": sorted(years_found, reverse=True),
            "tournaments": rows,
        }

    def get_tournament_hub_detail(self, tournament_id: int) -> dict[str, Any]:
        if self.data is None:
            raise RuntimeError("No save file is currently loaded.")
        t_raw = next((t for t in self.data.get("tournaments", {}).get("tournaments", []) if int(t.get("id", 0)) == int(tournament_id)), None)
        if not t_raw:
            raise ValueError(f"Tournament #{tournament_id} not found.")

        ev_stats = self.get_event_stats(int(tournament_id))
        if (ev_stats.get("event") or {}).get("id") != int(tournament_id):
            rep = int(t_raw.get("reputation", 1) or 1)
            slots = self._awards_for_reputation(rep)
            ev_stats = {
                "loaded": True,
                "events": ev_stats.get("events", []),
                "event": {
                    "id": int(t_raw["id"]),
                    "name": t_raw.get("name", f"Tournament #{tournament_id}"),
                    "template": int(t_raw.get("template", 0) or 0),
                    "reputation": rep,
                    "tierLabel": slots["tierLabel"],
                    "year": 0,
                    "month": 0,
                    "date": "Upcoming",
                    "matchCount": 0,
                    "championTeamId": 0,
                    "championName": "—",
                    "runnerUpName": "—",
                    "awardsCount": 0,
                    "hasRecordedAwards": False,
                    "awardSlots": slots,
                    "playerCount": 0,
                    "recordedMvp": None,
                    "gameMvp": None,
                    "fairMvp": None,
                },
                "players": [],
            }
        stages_raw = [s for s in self.data.get("tournamentStages", {}).get("tournamentStages", []) if int(s.get("parentId", 0) or 0) == int(tournament_id)]
        stages_raw.sort(key=lambda s: int(s.get("stage", 0) or 0))
        stage_ids = {int(s["id"]) for s in stages_raw if s.get("id") is not None}

        ms_by_stage: dict[int, list[dict[str, Any]]] = {}
        for m in self.data.get("matches", {}).get("matches", []):
            sid = int(m.get("tournamentId", 0) or 0)
            if sid in stage_ids:
                ms_by_stage.setdefault(sid, []).append(m)

        stages_out = []
        for s in stages_raw:
            sid = int(s["id"])
            raw_s = s.get("name", "")
            lbl = raw_s.split("__", 1)[0].replace("_", " ").strip().title() if raw_s else f"Stage {s.get('stage', 1)}"
            sdt = s.get("startDatetime") or {}
            edt = s.get("endDatetime") or {}
            stages_out.append({
                "id": sid,
                "stage": int(s.get("stage", 0) or 0),
                "name": lbl,
                "participants": int(s.get("numberOfParticipants", 0) or 0),
                "matchCount": len(ms_by_stage.get(sid, [])),
                "startDate": f"{sdt.get('year', 0)}-{int(sdt.get('month', 0)):02d}-{int(sdt.get('day', 0)):02d}" if sdt.get("year") else "-",
                "endDate": f"{edt.get('year', 0)}-{int(edt.get('month', 0)):02d}-{int(edt.get('day', 0)):02d}" if edt.get("year") else "-",
            })

        return {
            **ev_stats,
            "meta": {
                "id": int(t_raw["id"]),
                "name": t_raw.get("name", ""),
                "template": int(t_raw.get("template", 0) or 0),
                "reputation": int(t_raw.get("reputation", 1) or 1),
                "bestOfFiveGrandFinals": bool(t_raw.get("bestOfFiveGrandFinals", False)),
                "stickerMoneyLow": int(t_raw.get("stickerMoneyLow", 0) or 0),
                "stickerMoneyHigh": int(t_raw.get("stickerMoneyHigh", 0) or 0),
                "stickerMoneyGranted": int(t_raw.get("stickerMoneyGranted", 0) or 0),
                "playersAwarded": [int(x or 0) for x in (t_raw.get("playersAwarded") or []) if int(x or 0) > 0],
                "mvpId": int(t_raw.get("mvpId", 0) or 0),
                "evpIds": [int(x or 0) for x in (t_raw.get("evpIds") or []) if int(x or 0) > 0],
            },
            "stages": stages_out,
        }

    def update_tournament_meta(self, tournament_id: int, payload: dict[str, Any]) -> dict[str, Any]:
        if self.data is None:
            raise RuntimeError("No save file is currently loaded.")
        t_raw = next((t for t in self.data.get("tournaments", {}).get("tournaments", []) if int(t.get("id", 0)) == int(tournament_id)), None)
        if not t_raw:
            raise ValueError(f"Tournament #{tournament_id} not found.")
        self.create_snapshot(f"Before Tournament Edit: {t_raw.get('name', tournament_id)}")
        if "reputation" in payload:
            t_raw["reputation"] = int(_clamp(int(payload["reputation"]), 1, 20))
        if "bestOfFiveGrandFinals" in payload:
            t_raw["bestOfFiveGrandFinals"] = bool(payload["bestOfFiveGrandFinals"])
        if "stickerMoneyLow" in payload:
            t_raw["stickerMoneyLow"] = max(0, int(payload["stickerMoneyLow"]))
        if "stickerMoneyHigh" in payload:
            t_raw["stickerMoneyHigh"] = max(0, int(payload["stickerMoneyHigh"]))
        self.dirty = True
        return self.get_tournament_hub_detail(tournament_id)

    def _compute_award_patch(self, tournament_id: int, mode: str, custom_ids: list[int] | None) -> dict[str, Any]:
        t_raw = next((t for t in self.data.get("tournaments", {}).get("tournaments", []) if int(t.get("id", 0)) == int(tournament_id)), None)
        if not t_raw:
            raise ValueError(f"Tournament #{tournament_id} not found.")
        ev_stats = self.get_event_stats(int(tournament_id))
        ev = ev_stats.get("event") or {}
        if ev.get("id") != int(tournament_id):
            raise ValueError(f"Tournament #{tournament_id} has no played match stats yet.")
        players = ev_stats.get("players") or []
        slots = self._awards_for_reputation(int(t_raw.get("reputation", 1) or 1))
        total_slots = slots["total"]

        old_ids = [int(x or 0) for x in (t_raw.get("playersAwarded") or []) if int(x or 0) > 0]
        if mode == "fair":
            ordered: list[int] = []
            for role in ("MVP", "EVP", "HM"):
                for row in players:
                    if row.get("fairProjectedAward") == role and row["playerId"] not in ordered:
                        ordered.append(int(row["playerId"]))
            new_ids = ordered[:total_slots]
        elif mode == "custom":
            seen: set[int] = set()
            new_ids = []
            for raw_id in (custom_ids or []):
                pid = int(raw_id)
                if pid in self.players_by_id and pid not in seen:
                    seen.add(pid)
                    new_ids.append(pid)
            new_ids = new_ids[:total_slots]
        else:
            raise ValueError(f"Unknown award patch mode: {mode}")

        ev_team_by_pid = {int(r["playerId"]): int(r["teamId"] or 0) for r in players}
        return {
            "tournament": t_raw,
            "event": ev,
            "slots": slots,
            "oldIds": old_ids,
            "newIds": new_ids,
            "evTeamByPid": ev_team_by_pid,
            "changed": old_ids != new_ids,
        }

    def patch_tournament_awards(
        self,
        tournament_id: int,
        mode: str = "fair",
        custom_player_ids: list[int] | None = None,
        dry_run: bool = False,
        _skip_snapshot: bool = False,
    ) -> dict[str, Any]:
        if self.data is None:
            raise RuntimeError("No save file is currently loaded.")
        plan = self._compute_award_patch(tournament_id, mode, custom_player_ids)
        t_raw = plan["tournament"]
        ev = plan["event"]
        slots = plan["slots"]
        old_ids = plan["oldIds"]
        new_ids = plan["newIds"]

        def _fmt_list(pids: list[int]) -> list[dict[str, Any]]:
            out = []
            for idx, pid in enumerate(pids):
                role = "MVP" if idx < slots["mvp"] else ("EVP" if idx < slots["mvp"] + slots["evp"] else "HM")
                out.append({"playerId": pid, "playerName": self.players_by_id.get(pid, {}).get("name", f"#{pid}"), "role": role})
            return out

        tpl = int(t_raw.get("template", 0) or 0)
        end_y, end_m = self._tournament_end_ym(int(tournament_id))
        ev_year = end_y if end_y >= 2000 else int(ev.get("year", 0) or 0)
        ev_month = end_m if end_m > 0 else int(ev.get("month", 0) or 0)
        if not ev_year:
            cur_dt = self.data.get("datetime", {})
            ev_year = int(cur_dt.get("year", 2026) or 2026)
            ev_month = int(cur_dt.get("month", 1) or 1)

        # Only adopt an adjacent existing PlayerAward month (+/-1) if no other tournament of this template ends in that month
        other_tpl_months = {
            self._tournament_end_ym(int(t["id"]))
            for t in self.data.get("tournaments", {}).get("tournaments", [])
            if int(t.get("id", 0)) != int(tournament_id) and int(t.get("template", 0) or 0) == tpl
        }
        if old_ids and ev_month > 0:
            for pid_o in old_ids:
                po = self.players_by_id.get(pid_o)
                if not po:
                    continue
                hit = next(
                    (
                        a for a in po.get("playerAwards", [])
                        if int(a.get("tournamentTemplate", -1)) == tpl
                        and int(a.get("year", 0)) == ev_year
                        and int(a.get("type", -1)) in (0, 2)
                        and abs(int(a.get("month", 0) or 0) - ev_month) <= 1
                        and (ev_year, int(a.get("month", 0) or 0)) not in other_tpl_months
                    ),
                    None,
                )
                if hit:
                    ev_month = int(hit.get("month", ev_month) or ev_month)
                    break

        if not dry_run:
            if not _skip_snapshot:
                self.create_snapshot(f"Before Fair Award Patch: {t_raw.get('name', tournament_id)}")
            t_raw["playersAwarded"] = list(new_ids)
            t_raw["mvpId"] = int(new_ids[0]) if (slots["mvp"] > 0 and new_ids) else 0
            t_raw["evpIds"] = [int(x) for x in new_ids[slots["mvp"] : slots["mvp"] + slots["evp"]]]

            # Remove ONLY MVP (type 0) & EVP (type 2) matching this exact event; preserve Event Win (1) & Top 20 (3)
            for p_obj in self.players_by_id.values():
                aws = p_obj.get("playerAwards")
                if not aws:
                    continue
                p_obj["playerAwards"] = [
                    a for a in aws
                    if not (
                        int(a.get("type", -1)) in (0, 2)
                        and int(a.get("tournamentTemplate", -1)) == tpl
                        and int(a.get("year", 0)) == ev_year
                        and (ev_month == 0 or int(a.get("month", 0)) == ev_month)
                    )
                ]

            give_count = slots["mvp"] + slots["evp"]
            for idx, pid_n in enumerate(new_ids[:give_count]):
                po = self.players_by_id.get(pid_n)
                if not po:
                    continue
                atype = 0 if idx < slots["mvp"] else 2
                c_n = self.player_contract_by_pid.get(pid_n)
                tid_a = plan["evTeamByPid"].get(pid_n) or (c_n["teamId"] if c_n else 0)
                po.setdefault("playerAwards", []).append({
                    "type": atype,
                    "tournamentTemplate": tpl,
                    "year": ev_year,
                    "month": ev_month or 1,
                    "teamId": int(tid_a),
                    "top20Placement": 0,
                })
            self.dirty = True

        return {
            "dryRun": dry_run,
            "tournamentId": int(tournament_id),
            "tournamentName": t_raw.get("name", ""),
            "year": ev_year,
            "month": ev_month,
            "changed": plan["changed"],
            "oldAwards": _fmt_list(old_ids),
            "newAwards": _fmt_list(new_ids),
        }

    def batch_patch_fair_awards(self, min_reputation: int = 13, dry_run: bool = True) -> dict[str, Any]:
        if self.data is None:
            raise RuntimeError("No save file is currently loaded.")
        min_rep = max(1, min(20, int(min_reputation or 13)))
        targets = [
            t for t in self.data.get("tournaments", {}).get("tournaments", [])
            if int(t.get("reputation", 0) or 0) >= min_rep and (
                any(int(x or 0) > 0 for x in (t.get("playersAwarded") or []))
                or int(t.get("mvpId", 0) or 0) > 0
                or any(int(x or 0) > 0 for x in (t.get("evpIds") or []))
            )
        ]
        if not dry_run and targets:
            self.create_snapshot(f"Before Batch Fair Award Patch (Rep >= {min_rep})")

        diffs = []
        changed_events = 0
        mvp_changes = 0
        for t in targets:
            res = self.patch_tournament_awards(int(t["id"]), mode="fair", dry_run=dry_run, _skip_snapshot=True)
            if res["changed"]:
                changed_events += 1
                old_m = res["oldAwards"][0]["playerName"] if res["oldAwards"] else "—"
                new_m = res["newAwards"][0]["playerName"] if res["newAwards"] else "—"
                if old_m != new_m:
                    mvp_changes += 1
                diffs.append({
                    "tournamentId": res["tournamentId"],
                    "name": res["tournamentName"],
                    "date": f"{res['year']}-{res['month']:02d}",
                    "oldMvp": old_m,
                    "newMvp": new_m,
                    "mvpChanged": old_m != new_m,
                    "oldList": ", ".join(f"{x['playerName']} ({x['role']})" for x in res["oldAwards"]),
                    "newList": ", ".join(f"{x['playerName']} ({x['role']})" for x in res["newAwards"]),
                })
        return {
            "dryRun": dry_run,
            "minReputation": min_rep,
            "scannedEvents": len(targets),
            "changedEvents": changed_events,
            "mvpChanges": mvp_changes,
            "diffs": diffs,
        }

    def _tournament_end_ym(self, tournament_id: int) -> tuple[int, int]:
        if self.data is None:
            return (0, 0)
        best = (0, 0, 0)
        for s in self.data.get("tournamentStages", {}).get("tournamentStages", []):
            if int(s.get("parentId", 0) or 0) != int(tournament_id):
                continue
            for key in ("endDatetime", "startDatetime"):
                dt_s = s.get(key) or {}
                y = int(dt_s.get("year", 0) or 0)
                m = int(dt_s.get("month", 0) or 0)
                d = int(dt_s.get("day", 0) or 0)
                if y >= 2000 and m > 0:
                    cand = (y, m, d)
                    if cand > best:
                        best = cand
                    break
        return (best[0], best[1])

    def sync_player_awards_from_tournaments(self, dry_run: bool = False) -> dict[str, Any]:
        """Rebuild all MVP/EVP career playerAwards strictly from played Tier-1+ tournaments' saved winners and true end months."""
        if self.data is None:
            raise RuntimeError("No save file is currently loaded.")

        stage_to_tid: dict[int, int] = {}
        for s in self.data.get("tournamentStages", {}).get("tournamentStages", []):
            sid_s = int(s.get("id", 0) or 0)
            ptid_s = int(s.get("parentId", 0) or 0)
            if sid_s > 0 and ptid_s > 0:
                stage_to_tid[sid_s] = ptid_s

        pcs_team: dict[tuple[int, int, int, int], int] = {}
        pcs_team_by_tid: dict[tuple[int, int], int] = {}
        for row in self.data.get("playerCareerStats", {}).get("playerCareerStats", []):
            pid = int(row.get("playerId", 0) or 0)
            tpl = int(row.get("tournamentTemplate", 0) or 0)
            yr = int(row.get("year", 0) or 0)
            mo = int(row.get("month", 0) or 0)
            tid = int(row.get("teamId", 0) or 0)
            rsid = int(row.get("tournamentStageId", 0) or 0)
            rt_parent = stage_to_tid.get(rsid, 0) if rsid > 0 else 0
            if pid and rt_parent and tid:
                pcs_team_by_tid[(pid, rt_parent)] = tid
            if pid and tpl and yr >= 2000 and mo > 0 and tid:
                pcs_team[(pid, tpl, yr, mo)] = tid

        expected_by_event: list[dict[str, Any]] = []
        covered_tpl_years: set[tuple[int, int]] = set()
        expected_sigs: set[tuple[int, int, int, int, int]] = set()
        tournaments_to_backfill: list[tuple[dict[str, Any], int, list[int]]] = []
        for t in self.data.get("tournaments", {}).get("tournaments", []):
            pa = [int(x or 0) for x in (t.get("playersAwarded") or []) if int(x or 0) > 0]
            if not pa:
                continue
            rep = int(t.get("reputation", 1) or 1)
            slots = self._awards_for_reputation(rep)
            exp_mvp = int(pa[0]) if (slots["mvp"] > 0 and pa) else 0
            exp_evps = [int(x) for x in pa[slots["mvp"] : slots["mvp"] + slots["evp"]]]
            cur_mvp = int(t.get("mvpId", 0) or 0)
            cur_evps = [int(x or 0) for x in (t.get("evpIds") or []) if int(x or 0) > 0]
            if cur_mvp != exp_mvp or cur_evps != exp_evps or "mvpId" not in t or "evpIds" not in t:
                tournaments_to_backfill.append((t, exp_mvp, exp_evps))

            if slots["mvp"] <= 0:
                continue
            end_y, end_m = self._tournament_end_ym(int(t["id"]))
            if end_y < 2000 or end_m <= 0:
                continue
            tpl = int(t.get("template", 0) or 0)
            covered_tpl_years.add((tpl, end_y))
            give_count = slots["mvp"] + slots["evp"]
            entries = []
            for idx, pid_n in enumerate(pa[:give_count]):
                if pid_n not in self.players_by_id:
                    continue
                atype = 0 if idx < slots["mvp"] else 2
                c_n = self.player_contract_by_pid.get(pid_n)
                tid_a = (
                    pcs_team_by_tid.get((pid_n, int(t["id"])))
                    or pcs_team.get((pid_n, tpl, end_y, end_m))
                    or pcs_team.get((pid_n, tpl, end_y, end_m - 1))
                    or (c_n["teamId"] if c_n else 0)
                )
                expected_sigs.add((pid_n, atype, tpl, end_y, end_m))
                entries.append({
                    "playerId": pid_n,
                    "type": atype,
                    "tournamentTemplate": tpl,
                    "year": end_y,
                    "month": end_m,
                    "teamId": int(tid_a or 0),
                })
            expected_by_event.append({
                "tournamentId": int(t["id"]),
                "name": t.get("name", ""),
                "tpl": tpl,
                "year": end_y,
                "month": end_m,
                "entries": entries,
            })

        existing_sigs: set[tuple[int, int, int, int, int]] = set()
        existing_in_scope = 0
        for pid, p_obj in self.players_by_id.items():
            for a in (p_obj.get("playerAwards") or []):
                at = int(a.get("type", -1))
                tpl_a = int(a.get("tournamentTemplate", -1))
                yr_a = int(a.get("year", 0) or 0)
                mo_a = int(a.get("month", 0) or 0)
                if at in (0, 2) and (tpl_a, yr_a) in covered_tpl_years:
                    existing_in_scope += 1
                    existing_sigs.add((pid, at, tpl_a, yr_a, mo_a))

        mismatched_events = 0
        for ev_e in expected_by_event:
            ev_sigs = {(e["playerId"], e["type"], e["tournamentTemplate"], e["year"], e["month"]) for e in ev_e["entries"]}
            cur_ev_sigs = {s for s in existing_sigs if s[2] == ev_e["tpl"] and s[3] == ev_e["year"] and s[4] == ev_e["month"]}
            if ev_sigs != cur_ev_sigs:
                mismatched_events += 1

        if not dry_run and (expected_by_event or tournaments_to_backfill):
            self.create_snapshot("Before Repair/Sync Player Awards from Tournaments")
            for t_obj, exp_mvp, exp_evps in tournaments_to_backfill:
                t_obj["mvpId"] = exp_mvp
                t_obj["evpIds"] = list(exp_evps)
            for p_obj in self.players_by_id.values():
                aws = p_obj.get("playerAwards")
                if not aws:
                    continue
                p_obj["playerAwards"] = [
                    a for a in aws
                    if not (
                        int(a.get("type", -1)) in (0, 2)
                        and (int(a.get("tournamentTemplate", -1)), int(a.get("year", 0) or 0)) in covered_tpl_years
                    )
                ]
            for ev_e in expected_by_event:
                for e in ev_e["entries"]:
                    po = self.players_by_id.get(e["playerId"])
                    if po is not None:
                        po.setdefault("playerAwards", []).append({
                            "type": e["type"],
                            "tournamentTemplate": e["tournamentTemplate"],
                            "year": e["year"],
                            "month": e["month"],
                            "teamId": e["teamId"],
                            "top20Placement": 0,
                        })
            self.dirty = True

        return {
            "dryRun": dry_run,
            "eventsSynced": len(expected_by_event),
            "mismatchedEventsBefore": mismatched_events,
            "removedCount": len(existing_sigs - expected_sigs) + max(0, existing_in_scope - len(existing_sigs)),
            "addedCount": len(expected_sigs - existing_sigs),
            "totalExpectedAwards": len(expected_sigs),
            "tournamentsMvpEvpSynced": len(tournaments_to_backfill),
        }

    def reset_or_recalc_top20(
        self,
        year: int,
        mode: str = "recalculate",
        vote_player_id: int = 0,
        dry_run: bool = False,
    ) -> dict[str, Any]:
        if self.data is None:
            raise RuntimeError("No save file is currently loaded.")
        yr = int(year)
        if yr < 2000 or yr > 2200:
            raise ValueError(f"Invalid Top 20 year: {yr}")
        mode_n = str(mode or "recalculate").strip().lower()
        if mode_n not in ("recalculate", "clear"):
            raise ValueError(f"Unknown Top 20 mode: {mode_n}")

        old_top20: list[dict[str, Any]] = []
        old_rank_by_pid: dict[int, int] = {}
        for p in self.data.get("players", {}).get("players", []):
            pid = int(p.get("id", 0) or 0)
            for aw in (p.get("playerAwards") or []):
                if int(aw.get("type", -1)) == 3 and int(aw.get("year", 0) or 0) == yr:
                    pl = int(aw.get("top20Placement", 0) or 0)
                    if pl > 0:
                        old_top20.append({"playerId": pid, "name": p.get("name", f"#{pid}"), "rank": pl})
                        old_rank_by_pid[pid] = pl
        old_top20.sort(key=lambda r: (r["rank"], r["playerId"]))

        pred = self._compute_top20_prediction(yr)
        vpid = int(vote_player_id or 0)
        new_top20: list[dict[str, Any]] = []

        if mode_n == "recalculate":
            ranked = []
            for c in pred.get("candidates", []):
                sc = float(c["votedScore"] if (vpid and int(c["playerId"]) == vpid) else c["baseScore"])
                ranked.append((sc, float(c["t10Rating"]), -int(c["playerId"]), c))
            ranked.sort(key=lambda x: (-x[0], -x[1], x[2]))
            for idx, (sc, _, _, c) in enumerate(ranked[:20], start=1):
                pid_c = int(c["playerId"])
                new_top20.append({
                    "rank": idx,
                    "playerId": pid_c,
                    "name": c.get("name", f"#{pid_c}"),
                    "teamId": int(c.get("teamId", 0) or 0),
                    "teamName": c.get("teamName", "Free Agent"),
                    "score": round(sc, 4),
                    "mvps": int(c.get("mvps", 0) or 0),
                    "evps": int(c.get("evps", 0) or 0),
                    "oldRank": old_rank_by_pid.get(pid_c, 0),
                })

        emails_updated = 0
        emails_removed = 0
        cur_dt = self.data.get("datetime") or {}
        cur_save_year = int(cur_dt.get("year", 0) or 0)

        if not dry_run:
            snap_lbl = f"Before {'Recalculate' if mode_n == 'recalculate' else 'Clear'} {yr} Top 20"
            self.create_snapshot(snap_lbl)

            for p in self.data.get("players", {}).get("players", []):
                aws = p.get("playerAwards")
                if aws:
                    p["playerAwards"] = [
                        a for a in aws
                        if not (int(a.get("type", -1)) == 3 and int(a.get("year", 0) or 0) == yr)
                    ]

            if mode_n == "recalculate":
                for row in new_top20:
                    po = self.players_by_id.get(row["playerId"])
                    if po is not None:
                        po.setdefault("playerAwards", []).append({
                            "type": 3,
                            "tournamentTemplate": 0,
                            "year": yr,
                            "month": 0,
                            "teamId": int(row["teamId"]),
                            "top20Placement": int(row["rank"]),
                        })
                new_ids = [r["playerId"] for r in new_top20]
                for em in self.data.get("emails", {}).get("emails", []):
                    em_yr = int((em.get("datetime") or {}).get("year", 0) or 0)
                    if em.get("topicKey") == "PLAYER_OF_THE_YEAR_RESULT_TOPIC" and em_yr == yr:
                        em["top20PlayerIds"] = list(new_ids)
                        if not em.get("senderAddress"):
                            em["senderAddress"] = "CSTV"
                        if "senderDomainNumber" not in em:
                            em["senderDomainNumber"] = 0
                        if not em.get("senderLogoType"):
                            em["senderLogoType"] = 3
                        emails_updated += 1
            else:
                emails_root = self.data.get("emails") or {}
                emails_list = emails_root.get("emails")
                if isinstance(emails_list, list):
                    kept_emails = []
                    for em in emails_list:
                        em_yr = int((em.get("datetime") or {}).get("year", 0) or 0)
                        if em.get("topicKey") == "PLAYER_OF_THE_YEAR_RESULT_TOPIC" and em_yr == yr:
                            emails_removed += 1
                        else:
                            kept_emails.append(em)
                    emails_root["emails"] = kept_emails

            if yr == cur_save_year:
                self.data.setdefault("profile", {})["playerOfTheYearScores"] = []

            self.dirty = True

        return {
            "dryRun": dry_run,
            "mode": mode_n,
            "year": yr,
            "votePlayerId": vpid,
            "oldCount": len(old_top20),
            "newCount": len(new_top20),
            "oldTop20": old_top20,
            "newTop20": new_top20,
            "changed": [x["playerId"] for x in old_top20] != [x["playerId"] for x in new_top20] or (mode_n == "clear" and len(old_top20) > 0),
            "emailsUpdated": emails_updated,
            "emailsRemoved": emails_removed,
        }

    def convert_ratings_to_r2(
        self,
        mode: str = "cs2",
        year: int | None = None,
        dry_run: bool = False,
    ) -> dict[str, Any]:
        """Convert playerCareerStats.accumulativeRating to HLTV Rating 2.0 (Dave's formula)."""
        if self.data is None:
            raise RuntimeError("No save file is currently loaded.")
        mode_n = str(mode or "cs2").strip().lower()
        if mode_n not in ("cs2", "csgo"):
            raise ValueError(f"Invalid Rating 2.0 mode: {mode_n} (expected 'cs2' or 'csgo')")

        yr_filter: int | None = None
        if year is not None and int(year) > 0:
            yr_filter = int(year)

        pcs_rows = self.data.get("playerCareerStats", {}).get("playerCareerStats", [])
        rows_scanned = 0
        updates: list[tuple[dict[str, Any], float]] = []
        agg_by_pid: dict[int, dict[str, Any]] = {}

        total_matches = 0
        total_old_acc = 0.0
        total_new_acc = 0.0

        for row in pcs_rows:
            rows_scanned += 1
            ryear = int(row.get("year", 0) or 0)
            if yr_filter is not None and ryear != yr_filter:
                continue
            mw = int(row.get("matchesWon", 0) or 0)
            ml = int(row.get("matchesLost", 0) or 0)
            matches = mw + ml
            rounds = int(row.get("roundsPlayed", 0) or 0)
            if matches <= 0 or rounds <= 0:
                continue

            kills = int(row.get("accumulatedKills", 0) or 0)
            assists = int(row.get("accumulatedAssists", 0) or 0)
            deaths = int(row.get("accumulateDeaths", 0) or 0)
            damage = int(row.get("accumulatedDamage", 0) or 0)

            r2 = self._compute_dave_rating2(kills, assists, deaths, damage, rounds)
            new_per_match = r2["r2Cs2"] if mode_n == "cs2" else r2["r2Csgo"]
            new_acc = round(new_per_match * matches, 4)
            old_acc = float(row.get("accumulativeRating", 0.0) or 0.0)

            updates.append((row, new_acc))
            total_matches += matches
            total_old_acc += old_acc
            total_new_acc += new_acc

            pid = int(row.get("playerId", 0) or 0)
            if pid > 0:
                cur = agg_by_pid.setdefault(
                    pid,
                    {
                        "oldAcc": 0.0,
                        "newAcc": 0.0,
                        "matches": 0,
                        "rounds": 0,
                        "kills": 0,
                        "assists": 0,
                        "deaths": 0,
                        "damage": 0,
                    },
                )
                cur["oldAcc"] += old_acc
                cur["newAcc"] += new_acc
                cur["matches"] += matches
                cur["rounds"] += rounds
                cur["kills"] += kills
                cur["assists"] += assists
                cur["deaths"] += deaths
                cur["damage"] += damage

        rows_converted = len(updates)
        if not dry_run and rows_converted > 0:
            lbl_mode = "CS2 -0.06" if mode_n == "cs2" else "CS:GO"
            lbl_yr = str(yr_filter) if yr_filter is not None else "All Years"
            self.create_snapshot(f"Before Convert Ratings to Rating 2.0 ({lbl_mode}, {lbl_yr})")
            for row, new_acc in updates:
                row["accumulativeRating"] = new_acc
            self.dirty = True

        # Active team lookup for display
        team_by_pid: dict[int, int] = {}
        for c in self.data.get("playerContracts", {}).get("playerContracts", []):
            pid_c = int(c.get("playerId", 0) or 0)
            if pid_c and int(c.get("teamId", 0) or 0) > 0:
                team_by_pid[pid_c] = int(c["teamId"])

        player_summaries: list[dict[str, Any]] = []
        for pid, st in agg_by_pid.items():
            m = st["matches"]
            if m <= 0:
                continue
            p_obj = self.players_by_id.get(pid, {})
            tid = team_by_pid.get(pid, 0)
            tname = self.teams_by_id[tid]["name"] if tid in self.teams_by_id else "Free Agent"
            old_r = st["oldAcc"] / m
            new_r = st["newAcc"] / m
            tot_r2 = self._compute_dave_rating2(
                st["kills"], st["assists"], st["deaths"], st["damage"], st["rounds"]
            )
            player_summaries.append({
                "playerId": pid,
                "name": p_obj.get("name", f"#{pid}"),
                "teamName": tname,
                "matches": m,
                "rounds": st["rounds"],
                "oldRating": round(old_r, 3),
                "newRating": round(new_r, 3),
                "delta": round(new_r - old_r, 3),
                "kastEst": tot_r2["kast"],
                "impact": round(tot_r2["impact"], 2),
            })

        top_pool = [x for x in player_summaries if x["matches"] >= 5] or player_summaries
        top_pool_sorted = sorted(top_pool, key=lambda x: (-x["newRating"], -x["matches"], x["playerId"]))[:10]

        swing_pool = [x for x in player_summaries if x["matches"] >= 10] or player_summaries
        biggest_gainers = sorted(swing_pool, key=lambda x: (-x["delta"], -x["matches"], x["playerId"]))[:5]
        biggest_fallers = sorted(swing_pool, key=lambda x: (x["delta"], -x["matches"], x["playerId"]))[:5]

        avg_old = round(total_old_acc / total_matches, 3) if total_matches > 0 else 0.0
        avg_new = round(total_new_acc / total_matches, 3) if total_matches > 0 else 0.0
        formula_str = (
            "0.0073*KAST + 0.3591*KPR - 0.5329*DPR + 0.2372*(2.13*KPR + 0.42*APR - 0.41) + 0.0032*ADR + 0.1587"
            + (" - 0.06" if mode_n == "cs2" else "")
        )

        return {
            "dryRun": dry_run,
            "mode": mode_n,
            "year": yr_filter,
            "rowsScanned": rows_scanned,
            "rowsConverted": rows_converted,
            "playersAffected": len(player_summaries),
            "totalMatches": total_matches,
            "avgOldRating": avg_old,
            "avgNewRating": avg_new,
            "avgDelta": round(avg_new - avg_old, 3),
            "top10New": top_pool_sorted,
            "biggestGainers": biggest_gainers,
            "biggestFallers": biggest_fallers,
            "formula": formula_str,
        }

    # ------------------------------------------------------------------
    # Live Vulture & Transfer Market Radar
    # ------------------------------------------------------------------

    def _market_nation_lang_rules(self) -> tuple[dict[int, set[int]], Any]:
        nat_counts: dict[int, dict[int, int]] = {}
        for p in self.players_by_id.values():
            pn = int(p.get("nation", 0) or 0)
            if not pn:
                continue
            for lg in p.get("languagesSpoken") or []:
                if int(lg.get("languageSkill", 0) or 0) >= 15:
                    lid = int(lg.get("languageId", 0) or 0)
                    if lid:
                        b = nat_counts.setdefault(pn, {})
                        b[lid] = b.get(lid, 0) + 1
        req_langs: dict[int, set[int]] = {}
        for pn, cnts in nat_counts.items():
            ranked = sorted(cnts.items(), key=lambda x: -x[1])
            allowed = {ranked[0][0]}
            if len(ranked) > 1 and ranked[1][1] >= ranked[0][1] * 0.40:
                allowed.add(ranked[1][0])
            req_langs[pn] = allowed

        def _violates(t_obj: dict[str, Any], p_obj: dict[str, Any]) -> tuple[bool, str]:
            hb = int((t_obj.get("owner") or {}).get("hiringBias", 2))
            tn = int(t_obj.get("nation", 0) or 0)
            pn = int(p_obj.get("nation", 0) or 0)
            if hb == 0 and tn and pn and tn != pn:
                return True, f"Only National ({gd.NATIONS.get(tn, f'#{tn}')})"
            if hb == 1 and tn:
                req = req_langs.get(tn, set())
                p_l = {int(lg.get("languageId", 0)) for lg in (p_obj.get("languagesSpoken") or []) if int(lg.get("languageSkill", 0) or 0) >= 10}
                if req and not (p_l & req):
                    return True, f"Only {gd.NATIONS.get(tn, '')} Language"
            return False, ""

        return req_langs, _violates

    def get_market_radar(self) -> dict[str, Any]:
        if self.data is None:
            return {"loaded": False}
        _, _violates = self._market_nation_lang_rules()

        swarms_by_pid: dict[int, dict[int, dict[str, Any]]] = {}
        active_bids: list[dict[str, Any]] = []
        club_rows: list[dict[str, Any]] = []

        total_rows = 0
        total_active = 0
        total_cd = 0
        total_policy_bad = 0

        for t in self.data["teams"]["teams"]:
            tid = int(t["id"])
            tname = t.get("name", f"Team #{tid}")
            pis = t.get("personInterests") or []
            c_tot = 0
            c_act = 0
            c_cd = 0
            c_viol = 0
            for pi in pis:
                pid = int(pi.get("playerId", 0) or 0)
                if pid <= 0 or pid not in self.players_by_id:
                    continue
                p_obj = self.players_by_id[pid]
                total_rows += 1
                c_tot += 1
                bs = int(pi.get("bidStatus", 0) or 0)
                sc = float(pi.get("score", 0.0) or 0.0)
                cd = int(pi.get("cooldown", 0) or 0)
                urg = int(pi.get("urgency", 3) or 0)
                role = int(pi.get("roleInterest", 0) or 0)
                viol, vreason = _violates(t, p_obj)
                if 1 <= bs <= 6:
                    total_active += 1
                    c_act += 1
                    co = pi.get("playerContractOffer") or {}
                    c_cur = self.player_contract_by_pid.get(pid)
                    active_bids.append({
                        "playerId": pid,
                        "playerName": p_obj.get("name", f"#{pid}"),
                        "playerSkill": _player_avg_skill(p_obj),
                        "fromTeamName": self.teams_by_id.get(c_cur["teamId"], {}).get("name", "Free Agent") if c_cur and c_cur.get("teamId") in self.teams_by_id else "Free Agent",
                        "bidderId": tid,
                        "bidderName": tname,
                        "status": bs,
                        "statusLabel": _BID_STATUS_LABELS.get(bs, f"Status {bs}"),
                        "role": _ROLE_INTEREST_LABELS.get(role, "Any"),
                        "urgency": _URGENCY_LABELS.get(urg, "Med"),
                        "score": round(sc, 2),
                        "salaryYear": int(co.get("salaryYear", 0) or 0),
                        "buyoutPrice": int(pi.get("buyoutPrice", 0) or 0),
                        "violatesPolicy": viol,
                        "violationReason": vreason,
                    })
                elif bs in (7, 8):
                    total_cd += 1
                    c_cd += 1
                if viol:
                    total_policy_bad += 1
                    c_viol += 1

                tb = swarms_by_pid.setdefault(pid, {}).get(tid)
                if tb is None:
                    tb = {
                        "teamId": tid,
                        "teamName": tname,
                        "bestStatus": bs,
                        "bestStatusLabel": _BID_STATUS_LABELS.get(bs, f"#{bs}"),
                        "isActive": 1 <= bs <= 6,
                        "isCooldown": bs in (7, 8),
                        "peakScore": round(sc, 2),
                        "maxCooldown": cd,
                        "entries": 0,
                        "violatesPolicy": viol,
                        "violationReason": vreason,
                    }
                    swarms_by_pid[pid][tid] = tb
                tb["entries"] += 1
                if sc > tb["peakScore"]:
                    tb["peakScore"] = round(sc, 2)
                tb["maxCooldown"] = max(tb["maxCooldown"], cd)
                if (1 <= bs <= 6) and not tb["isActive"]:
                    tb["bestStatus"] = bs
                    tb["bestStatusLabel"] = _BID_STATUS_LABELS.get(bs, f"#{bs}")
                    tb["isActive"] = True

            if c_tot > 0:
                rh = t.get("rankingHistory") or []
                club_rows.append({
                    "teamId": tid,
                    "teamName": tname,
                    "worldRank": int(rh[-1]) if rh else 0,
                    "totalInterests": c_tot,
                    "activeBids": c_act,
                    "cooldowns": c_cd,
                    "policyViolations": c_viol,
                })

        vulture_swarms = []
        for pid, tmap in swarms_by_pid.items():
            p_obj = self.players_by_id[pid]
            c_cur = self.player_contract_by_pid.get(pid)
            cur_tid = c_cur["teamId"] if c_cur else 0
            clubs = sorted(tmap.values(), key=lambda x: (-int(x["isActive"]), -int(x["isCooldown"]), -x["peakScore"]))
            vulture_swarms.append({
                "playerId": pid,
                "playerName": p_obj.get("name", f"#{pid}"),
                "age": int(p_obj.get("age", 0) or 0),
                "avgSkill": _player_avg_skill(p_obj),
                "teamName": self.teams_by_id.get(cur_tid, {}).get("name", "Free Agent") if cur_tid else "Free Agent",
                "benched": bool(c_cur.get("benched")) if c_cur else False,
                "distinctClubs": len(clubs),
                "totalRows": sum(c["entries"] for c in clubs),
                "activeBids": sum(1 for c in clubs if c["isActive"]),
                "cooldowns": sum(1 for c in clubs if c["isCooldown"]),
                "policyMismatches": sum(1 for c in clubs if c["violatesPolicy"]),
                "peakScore": max(c["peakScore"] for c in clubs),
                "clubs": clubs,
            })

        vulture_swarms.sort(key=lambda r: (-r["distinctClubs"], -r["activeBids"], -r["avgSkill"]))
        active_bids.sort(key=lambda r: (-r["score"], -r["playerSkill"]))
        club_rows.sort(key=lambda r: (-r["totalInterests"], -r["activeBids"]))

        return {
            "loaded": True,
            "summary": {
                "totalInterestRows": total_rows,
                "huntedPlayers": len(swarms_by_pid),
                "activeBids": total_active,
                "cooldownRows": total_cd,
                "policyViolations": total_policy_bad,
            },
            "vultureSwarms": vulture_swarms[:80],
            "activeBids": active_bids[:120],
            "clubActivity": club_rows[:60],
        }

    def clear_market_bids(self, mode: str, player_id: int = 0, team_id: int = 0) -> dict[str, Any]:
        if self.data is None:
            raise RuntimeError("No save file is currently loaded.")
        _, _violates = self._market_nation_lang_rules()
        self.create_snapshot(f"Before Market Cleanup ({mode})")
        removed = 0

        for t in self.data["teams"]["teams"]:
            tid = int(t["id"])
            if mode == "clear_team_cooldowns" and tid != int(team_id):
                continue
            if mode == "cancel_bid" and tid != int(team_id):
                continue
            pis = t.get("personInterests") or []
            if not pis:
                continue
            kept = []
            for pi in pis:
                pid = int(pi.get("playerId", 0) or 0)
                bs = int(pi.get("bidStatus", 0) or 0)
                drop = False
                if mode == "purge_policy_violations" and pid in self.players_by_id:
                    drop = _violates(t, self.players_by_id[pid])[0]
                elif mode == "clear_player_cooldowns" and pid == int(player_id) and bs in (7, 8):
                    drop = True
                elif mode == "clear_team_cooldowns" and tid == int(team_id) and bs in (7, 8):
                    drop = True
                elif mode == "cancel_bid" and tid == int(team_id) and pid == int(player_id):
                    drop = True
                if drop:
                    removed += 1
                else:
                    kept.append(pi)
            t["personInterests"] = kept

        if removed > 0:
            self.dirty = True
        return {"removedCount": removed, "radar": self.get_market_radar()}

    # ------------------------------------------------------------------
    # Live Weapon Meta Lab
    # ------------------------------------------------------------------

    def _enrich_weapon(self, w: dict[str, Any]) -> dict[str, Any]:
        dmg = float(w.get("damage", 0) or 0)
        armor_m = float(w.get("armorMultiplier", 1.0) or 1.0)
        hs_m = float(w.get("hsMultiplier", 1.0) or 1.0)
        si = float(w.get("shotInterval", 0.1) or 0.1)
        arm_body = round(dmg * armor_m, 1)
        arm_hs = round(dmg * hs_m * armor_m, 1)
        rpm = round(60.0 / max(si, 0.02))
        stk = math.ceil(100.0 / max(arm_body, 1.0))
        return {
            "id": int(w.get("id", 0)),
            "name": w.get("customName") or w.get("iconName") or f"Weapon #{w.get('id')}",
            "type": int(w.get("type", 0) or 0),
            "typeLabel": _WEAPON_TYPES.get(int(w.get("type", 0) or 0), "Other"),
            "price": int(w.get("price", 0) or 0),
            "damage": int(w.get("damage", 0) or 0),
            "hsMultiplier": round(hs_m, 3),
            "armorMultiplier": round(armor_m, 3),
            "accuracy": round(float(w.get("accuracy", 0) or 0), 2),
            "movingAccuracyPenalty": round(float(w.get("movingAccuracyPenalty", 0) or 0), 3),
            "recoilIncreasePerShot": round(float(w.get("recoilIncreasePerShot", 0) or 0), 3),
            "recoilResetTime": round(float(w.get("recoilResetTime", 0) or 0), 3),
            "shotInterval": round(si, 3),
            "damageDropOffPerUnitOfDistance": round(float(w.get("damageDropOffPerUnitOfDistance", 0) or 0), 4),
            "ammo": int(w.get("ammo", 0) or 0),
            "killReward": int(w.get("killReward", 0) or 0),
            "reloadTime": int(w.get("reloadTime", 0) or 0),
            "tier": int(w.get("tier", 1) or 1),
            "armoredBodyDmg": arm_body,
            "armoredHsDmg": arm_hs,
            "rpm": rpm,
            "shotsToKillBody": stk,
        }

    def get_weapons_meta(self) -> dict[str, Any]:
        if self.data is None:
            return {"loaded": False}
        raw = self.data.get("weapons", {}).get("weapons", [])
        items = [self._enrich_weapon(w) for w in raw]
        items.sort(key=lambda w: (w["type"], -w["price"], w["name"]))
        return {"loaded": True, "count": len(items), "weapons": items}

    def update_weapon(self, weapon_id: int, payload: dict[str, Any]) -> dict[str, Any]:
        if self.data is None:
            raise RuntimeError("No save file is currently loaded.")
        raw = self.data.get("weapons", {}).get("weapons", [])
        w = next((x for x in raw if int(x.get("id", 0)) == int(weapon_id)), None)
        if not w:
            raise ValueError(f"Weapon #{weapon_id} not found.")
        self.create_snapshot(f"Before Weapon Edit: {w.get('customName', weapon_id)}")

        int_bounds = {
            "price": (0, 16000), "damage": (1, 500), "ammo": (1, 200),
            "killReward": (0, 2500), "reloadTime": (1, 12), "tier": (1, 10),
        }
        flt_bounds = {
            "hsMultiplier": (1.0, 10.0), "armorMultiplier": (0.1, 2.0), "accuracy": (1.0, 100.0),
            "movingAccuracyPenalty": (0.0, 2.0), "recoilIncreasePerShot": (0.0, 3.0),
            "recoilResetTime": (0.01, 2.0), "shotInterval": (0.02, 5.0),
            "damageDropOffPerUnitOfDistance": (0.0, 0.2),
        }
        for k, (lo, hi) in int_bounds.items():
            if k in payload:
                w[k] = int(_clamp(int(payload[k]), lo, hi))
        for k, (lo, hi) in flt_bounds.items():
            if k in payload:
                w[k] = float(_clamp(float(payload[k]), lo, hi))
        self.dirty = True
        return {"weapon": self._enrich_weapon(w), "weapons": self.get_weapons_meta()["weapons"]}

    def apply_weapon_preset(self, preset_name: str) -> dict[str, Any]:
        if self.data is None:
            raise RuntimeError("No save file is currently loaded.")
        raw = self.data.get("weapons", {}).get("weapons", [])
        self.create_snapshot(f"Before Weapon Preset: {preset_name}")
        updated = 0
        for w in raw:
            nm = str(w.get("customName") or "").upper()
            wtype = int(w.get("type", 0) or 0)
            if preset_name == "awp_era":
                if "AWP" in nm:
                    w["price"] = 4500
                    w["ammo"] = 10
                    w["killReward"] = 300
                    w["shotInterval"] = 1.25
                    updated += 1
            elif preset_name == "rifle_laser":
                if wtype == 2:
                    w["accuracy"] = min(98.0, float(w.get("accuracy", 25.0) or 25.0) * 1.15)
                    w["recoilIncreasePerShot"] = max(0.05, float(w.get("recoilIncreasePerShot", 0.5) or 0.5) * 0.8)
                    updated += 1
            elif preset_name == "eco_chaos":
                if wtype in (0, 1):
                    w["armorMultiplier"] = min(1.0, float(w.get("armorMultiplier", 0.6) or 0.6) + 0.12)
                    w["killReward"] = min(1200, int(w.get("killReward", 300) or 300) + 150)
                    updated += 1
            elif preset_name == "cs2_balanced":
                if "AWP" in nm:
                    w["price"] = 4750
                    w["ammo"] = 5
                    w["killReward"] = 100
                    w["shotInterval"] = 1.455
                    updated += 1
                elif "M4A1" in nm or "M4A4" in nm:
                    w["price"] = 2900
                    updated += 1
            else:
                raise ValueError(f"Unknown weapon preset: {preset_name}")
        self.dirty = True
        return {"preset": preset_name, "updatedCount": updated, "weapons": self.get_weapons_meta()["weapons"]}

    # ------------------------------------------------------------------
    # Save Diff & Time Machine
    # ------------------------------------------------------------------

    def list_comparable_saves(self) -> list[dict[str, Any]]:
        results = list(discover_save_files())
        seen = {r["path"] for r in results}
        cur_res = str(self.path.resolve()) if self.path else ""
        for folder, src in ((BACKUPS_DIR, "Save Editor Backups"), (EDITOR_DIR / "csm" / "savestudio" / "backups", "Save Studio Backups")):
            if not folder.exists():
                continue
            for p in sorted(folder.glob("*.json"), key=lambda x: x.stat().st_mtime, reverse=True)[:25]:
                rp = str(p.resolve())
                if rp in seen:
                    continue
                seen.add(rp)
                st = p.stat()
                results.append({
                    "name": p.name,
                    "source": src,
                    "path": rp,
                    "size_mb": round(st.st_size / (1024 * 1024), 2),
                    "modified": dt.datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M"),
                })
        for r in results:
            r["isCurrent"] = bool(cur_res and r["path"] == cur_res)
        return results

    def compare_saves(self, baseline_path: str) -> dict[str, Any]:
        if self.data is None:
            raise RuntimeError("No save file is currently loaded.")
        bp = Path(baseline_path).resolve()
        if not bp.exists():
            raise FileNotFoundError(f"Baseline save not found: {bp}")
        with bp.open("r", encoding="utf-8") as f:
            base = self._validate_loaded_root(json.load(f))

        b_dt = base.get("datetime") or {}
        c_dt = self.data.get("datetime") or {}
        fmt_dt = lambda d: f"{d.get('year', 0)}-{int(d.get('month', 0)):02d}-{int(d.get('day', 0)):02d}" if d.get("year") else "-"

        b_players = {p["id"]: p for p in base.get("players", {}).get("players", [])}
        skill_diffs = []
        for pid, cp in self.players_by_id.items():
            bp_obj = b_players.get(pid)
            if not bp_obj:
                continue
            c_avg = round(self._player_practical_avg(cp), 2)
            b_avg = round(self._player_practical_avg(bp_obj), 2)
            diff = round(c_avg - b_avg, 2)
            if abs(diff) >= 0.05:
                con = self.player_contract_by_pid.get(pid)
                tid = con["teamId"] if con else 0
                skill_diffs.append({
                    "playerId": pid,
                    "name": cp.get("name", f"#{pid}"),
                    "age": int(cp.get("age", 0) or 0),
                    "teamName": self.teams_by_id.get(tid, {}).get("name", "Free Agent") if tid else "Free Agent",
                    "beforeAvg": b_avg,
                    "afterAvg": c_avg,
                    "delta": diff,
                })
        skill_risers = sorted([x for x in skill_diffs if x["delta"] > 0], key=lambda x: (-x["delta"], -x["afterAvg"]))[:30]
        skill_fallers = sorted([x for x in skill_diffs if x["delta"] < 0], key=lambda x: (x["delta"], x["afterAvg"]))[:30]

        b_teams = {t["id"]: t for t in base.get("teams", {}).get("teams", [])}
        rank_diffs = []
        bal_swings = []
        for tid, ct in self.teams_by_id.items():
            bt = b_teams.get(tid)
            if not bt:
                continue
            c_rh = ct.get("rankingHistory") or []
            b_rh = bt.get("rankingHistory") or []
            c_r = int(c_rh[-1]) if c_rh else 0
            b_r = int(b_rh[-1]) if b_rh else 0
            if c_r > 0 and b_r > 0 and c_r != b_r:
                # Positive climb means moved UP (lower rank number)
                rank_diffs.append({
                    "teamId": tid,
                    "name": ct.get("name", ""),
                    "beforeRank": b_r,
                    "afterRank": c_r,
                    "climb": b_r - c_r,
                })
            c_bal = int((ct.get("teamFinances") or {}).get("currentBalance", 0) or 0)
            b_bal = int((bt.get("teamFinances") or {}).get("currentBalance", 0) or 0)
            if c_bal != b_bal:
                bal_swings.append({
                    "teamId": tid,
                    "name": ct.get("name", ""),
                    "beforeBalance": b_bal,
                    "afterBalance": c_bal,
                    "delta": c_bal - b_bal,
                })
        rank_climbers = sorted([x for x in rank_diffs if x["climb"] > 0], key=lambda x: (-x["climb"], x["afterRank"]))[:30]
        rank_fallers = sorted([x for x in rank_diffs if x["climb"] < 0], key=lambda x: (x["climb"], -x["afterRank"]))[:30]
        bal_swings.sort(key=lambda x: -abs(x["delta"]))

        def _tx_sig(th: dict[str, Any]) -> tuple[int, int, int, int, int, int]:
            d = th.get("datetime") or {}
            return (
                int(th.get("personType", 0)),
                int(th.get("personId", 0)),
                int(th.get("fromTeamId", 0)),
                int(th.get("otherTeamId", 0)),
                int(d.get("year", 0)),
                int(d.get("month", 0)) * 100 + int(d.get("day", 0)),
            )

        base_tx_sigs = {_tx_sig(th) for th in (base.get("transferHistories", {}).get("transferHistories", []) or [])}
        new_transfers = []
        for th in reversed(self.data.get("transferHistories", {}).get("transferHistories", []) or []):
            if _tx_sig(th) not in base_tx_sigs:
                ptype = int(th.get("personType", 0) or 0)
                pid = int(th.get("personId", 0) or 0)
                pname = self.players_by_id.get(pid, {}).get("name") if ptype == 0 else self.staff_by_id.get(pid, {}).get("name")
                fid = int(th.get("fromTeamId", 0) or 0)
                tid_n = int(th.get("otherTeamId", 0) or 0)
                d = th.get("datetime") or {}
                new_transfers.append({
                    "personType": "Player" if ptype == 0 else "Staff",
                    "personId": pid,
                    "personName": pname or f"#{pid}",
                    "fromTeamName": self.teams_by_id.get(fid, {}).get("name", "Free Agent") if fid else "Free Agent",
                    "toTeamName": self.teams_by_id.get(tid_n, {}).get("name", "Free Agent") if tid_n else "Free Agent",
                    "purchasePrice": int(th.get("purchasePrice", 0) or 0),
                    "date": fmt_dt(d),
                })

        tmpl_names, _, _ = self._stats_lookups()
        raw_tourns = {x["id"]: x for x in self.data.get("tournaments", {}).get("tournaments", [])}
        base_trophies = {
            (tid_b, int(th.get("tournamentId", 0)), int(th.get("year", 0)))
            for tid_b, bt in b_teams.items()
            for th in (bt.get("trophyHistories") or [])
        }
        new_trophies = []
        for tid, ct in self.teams_by_id.items():
            for th in (ct.get("trophyHistories") or []):
                sig = (tid, int(th.get("tournamentId", 0)), int(th.get("year", 0)))
                if sig not in base_trophies:
                    new_trophies.append({
                        "teamId": tid,
                        "teamName": ct.get("name", f"#{tid}"),
                        "tournamentName": raw_tourns.get(sig[1], {}).get("name") or tmpl_names.get(int(th.get("tournamentTemplate", 0) or 0)) or f"Event #{sig[1]}",
                        "year": sig[2],
                    })

        base_awards = {
            (pid_b, int(aw.get("type", 0)), int(aw.get("tournamentTemplate", 0)), int(aw.get("year", 0)), int(aw.get("month", 0)))
            for pid_b, bp_obj in b_players.items()
            for aw in (bp_obj.get("playerAwards") or [])
        }
        new_awards = []
        for pid, cp in self.players_by_id.items():
            for aw in (cp.get("playerAwards") or []):
                sig = (pid, int(aw.get("type", 0)), int(aw.get("tournamentTemplate", 0)), int(aw.get("year", 0)), int(aw.get("month", 0)))
                if sig not in base_awards and sig[1] in (0, 2, 3):
                    new_awards.append({
                        "playerId": pid,
                        "playerName": cp.get("name", f"#{pid}"),
                        "typeLabel": _AWARD_TYPES.get(sig[1], f"Type {sig[1]}"),
                        "tournamentName": tmpl_names.get(sig[2], f"Template #{sig[2]}"),
                        "date": f"{sig[3]}-{sig[4]:02d}",
                        "top20Placement": int(aw.get("top20Placement", 0) or 0),
                    })

        return {
            "baselineMeta": {
                "name": bp.name,
                "path": str(bp),
                "date": fmt_dt(b_dt),
                "players": len(b_players),
                "teams": len(b_teams),
                "matches": len([m for m in base.get("matches", {}).get("matches", []) if m.get("processingCompleted")]),
            },
            "currentMeta": {
                "name": self.path.name if self.path else (self.virtual_name or "Current Save"),
                "date": fmt_dt(c_dt),
                "players": len(self.players_by_id),
                "teams": len(self.teams_by_id),
                "matches": len([m for m in self.data.get("matches", {}).get("matches", []) if m.get("processingCompleted")]),
            },
            "skillRisers": skill_risers,
            "skillFallers": skill_fallers,
            "rankClimbers": rank_climbers,
            "rankFallers": rank_fallers,
            "balanceSwings": bal_swings[:25],
            "newTransfers": new_transfers[:100],
            "newTrophies": new_trophies[:60],
            "newAwards": new_awards[:60],
        }

    # =========================================================================
    # TOP 20 POSTER STUDIO (2022-2025 HLTV-STYLE DATA & RANKINGS)
    # =========================================================================

    def get_top20_poster_data(self, year: int | None = None, player_id: int | None = None) -> dict[str, Any]:
        """Compute Top 20 list, league averages, placings, awards, and ranked notable stats for a year."""
        if self.data is None:
            return {"loaded": False}

        cur_year = int((self.data.get("datetime") or {}).get("year", 2026) or 2026)
        years_set: set[int] = set()
        for row in self.data.get("playerCareerStats", {}).get("playerCareerStats", []):
            y = int(row.get("year", 0) or 0)
            if y >= 2000 and (int(row.get("matchesWon", 0) or 0) + int(row.get("matchesLost", 0) or 0)) > 0:
                years_set.add(y)
        for p in self.data.get("players", {}).get("players", []):
            for a in (p.get("playerAwards") or []):
                y = int(a.get("year", 0) or 0)
                if y >= 2000 and int(a.get("type", -1)) in (0, 2, 3):
                    years_set.add(y)
        if not years_set:
            years_set.add(cur_year)
        years = sorted(years_set, reverse=True)
        sel_year = int(year) if (year and int(year) in years_set) else (cur_year if cur_year in years_set else years[0])

        pred = self._compute_top20_prediction(sel_year)
        raw_cands = list(pred.get("candidates") or [])
        if pred.get("finalized"):
            top20_raw = sorted(
                [c for c in raw_cands if int(c.get("actualTop20", 0) or 0) > 0],
                key=lambda r: int(r.get("actualTop20", 99)),
            )[:20]
            if len(top20_raw) < 20:
                seen_ids = {int(c["playerId"]) for c in top20_raw}
                for c in raw_cands:
                    if int(c["playerId"]) not in seen_ids:
                        top20_raw.append(c)
                    if len(top20_raw) >= 20:
                        break
        else:
            top20_raw = raw_cands[:20]

        rank_by_pid: dict[int, int] = {}
        for idx, c in enumerate(top20_raw, start=1):
            rnum = int(c.get("actualTop20", 0) or 0) if pred.get("finalized") else 0
            rank_by_pid[int(c["playerId"])] = rnum if rnum > 0 else idx

        # Tournament, stage, champion & placing lookups for sel_year
        tmpl_names, _, map_names = self._stats_lookups()
        tournaments = self.data.get("tournaments", {}).get("tournaments", [])
        stages = self.data.get("tournamentStages", {}).get("tournamentStages", [])
        matches = self.data.get("matches", {}).get("matches", [])

        champions_by_tid: dict[int, int] = {}
        for tid_k, t_obj in self.teams_by_id.items():
            for th in (t_obj.get("trophyHistories") or []):
                ch_tid = int(th.get("tournamentId", 0) or 0)
                if ch_tid:
                    champions_by_tid[ch_tid] = int(tid_k)

        stage_by_id: dict[int, dict[str, Any]] = {}
        stages_by_tid: dict[int, list[dict[str, Any]]] = {}
        for s in stages:
            sid = int(s.get("id", 0) or 0)
            ptid = int(s.get("parentId", 0) or 0)
            stage_by_id[sid] = s
            stages_by_tid.setdefault(ptid, []).append(s)

        matches_by_stage: dict[int, list[dict[str, Any]]] = {}
        year_matches: list[dict[str, Any]] = []
        tids_in_year: set[int] = set()
        t_last_ym: dict[int, tuple[int, int]] = {}
        for m in matches:
            if not m.get("processingCompleted") and not m.get("matchMaps"):
                continue
            sid = int(m.get("tournamentId", 0) or 0)
            matches_by_stage.setdefault(sid, []).append(m)
            dt_m = m.get("datetime") or {}
            my = int(dt_m.get("year", 0) or 0)
            if my == sel_year:
                year_matches.append(m)
                st = stage_by_id.get(sid)
                if st:
                    tid = int(st.get("parentId", 0) or 0)
                    if tid:
                        tids_in_year.add(tid)
                        ym = (my, int(dt_m.get("month", 0) or 0))
                        if tid not in t_last_ym or ym > t_last_ym[tid]:
                            t_last_ym[tid] = ym

        tourn_by_id = {int(t.get("id", 0) or 0): t for t in tournaments}
        # Disambiguate repeated event names within the same year (Spring vs Fall / Month)
        raw_ev_names: dict[int, str] = {}
        name_counts: dict[str, list[tuple[int, int, int]]] = {}
        for tid in tids_in_year:
            t = tourn_by_id.get(tid, {})
            nm = (t.get("name") or tmpl_names.get(int(t.get("template", 0) or 0)) or f"Event #{tid}").strip()
            raw_ev_names[tid] = nm
            ym = t_last_ym.get(tid, (sel_year, 0))
            name_counts.setdefault(nm, []).append((ym[0], ym[1], tid))

        ev_display_name: dict[int, str] = {}
        for nm, items in name_counts.items():
            if len(items) == 1:
                ev_display_name[items[0][2]] = nm
            elif len(items) == 2:
                items_s = sorted(items)
                ev_display_name[items_s[0][2]] = f"{nm} (Spring)"
                ev_display_name[items_s[1][2]] = f"{nm} (Fall)"
            else:
                for _, mo, tid in sorted(items):
                    ev_display_name[tid] = f"{nm} ({mo:02d}/{sel_year})"

        ev_placements_cache: dict[int, dict[str, Any]] = {}
        for tid in tids_in_year:
            ev_placements_cache[tid] = self._compute_event_placements(tid, champions_by_tid, stages_by_tid, matches_by_stage)

        # Single-pass micro-stat aggregation across all matches in sel_year
        p_stats: dict[int, dict[str, Any]] = {}

        def _ensure_ps(pid_k: int) -> dict[str, Any]:
            st = p_stats.get(pid_k)
            if st is None:
                st = {
                    "matches": 0, "maps": 0, "rounds": 0,
                    "kills": 0, "assists": 0, "deaths": 0, "damage": 0,
                    "hsKills": 0, "k1": 0, "k2": 0, "k3": 0, "k4": 0, "k5": 0,
                    "openingKills": 0, "openingDeaths": 0,
                    "sniperKills": 0, "clutchKills": 0,
                    "maps085": 0, "maps115": 0, "maps130": 0,
                    "sumGameR": 0.0,
                    "bigEv_r": 0, "bigEv_k": 0, "bigEv_a": 0, "bigEv_d": 0, "bigEv_dmg": 0,
                    "eliteEv_r": 0, "eliteEv_k": 0, "eliteEv_a": 0, "eliteEv_d": 0, "eliteEv_dmg": 0,
                    "bigMatch_r": 0, "bigMatch_k": 0, "bigMatch_a": 0, "bigMatch_d": 0, "bigMatch_dmg": 0,
                    "t10_r": 0, "t10_k": 0, "t10_a": 0, "t10_d": 0, "t10_dmg": 0,
                    "t20_r": 0, "t20_k": 0, "t20_a": 0, "t20_d": 0, "t20_dmg": 0,
                    "t30_r": 0, "t30_k": 0, "t30_a": 0, "t30_d": 0, "t30_dmg": 0,
                    "byMap": {},
                    "teams": [],  # (ym, team_id)
                    "tids": set(),
                }
                p_stats[pid_k] = st
            return st

        for m in year_matches:
            sid = int(m.get("tournamentId", 0) or 0)
            st_obj = stage_by_id.get(sid) or {}
            tid = int(st_obj.get("parentId", 0) or 0)
            t_raw = tourn_by_id.get(tid, {})
            rep = int(t_raw.get("reputation", 0) or 0)
            pl_c = ev_placements_cache.get(tid) or {}
            is_big_ev = rep >= 17
            is_elite_ev = rep >= 19
            is_big_match = rep >= 17 and sid == int(pl_c.get("finalStageId", -1))

            dt_m = m.get("datetime") or {}
            ym_key = int(dt_m.get("month", 0) or 0) * 100 + int(dt_m.get("day", 0) or 0)

            t1 = int(m.get("team1Id", 0) or 0)
            t2 = int(m.get("team2Id", 0) or 0)
            r1 = int(m.get("team1RankBefore", 0) or 0) or 999
            r2 = int(m.get("team2RankBefore", 0) or 0) or 999
            t1_pids = {int(x or 0) for x in (m.get("team1PlayerIds") or []) if int(x or 0) > 0}
            t2_pids = {int(x or 0) for x in (m.get("team2PlayerIds") or []) if int(x or 0) > 0}

            for pid_k in (t1_pids | t2_pids):
                ps = _ensure_ps(pid_k)
                ps["matches"] += 1
                ps["teams"].append((ym_key, t1 if pid_k in t1_pids else t2))
                if tid:
                    ps["tids"].add(tid)

            for mm in (m.get("matchMaps") or []):
                rounds = mm.get("baseMatchRounds") or []
                rc = len(rounds)
                if rc <= 0:
                    continue
                mid = int(mm.get("mapId", 0) or 0)
                for ps_raw in (mm.get("playerStats") or []):
                    row = self._parse_map_player_stat(ps_raw)
                    pid_k = row["playerId"]
                    if not pid_k:
                        continue
                    ps = _ensure_ps(pid_k)
                    is_t1 = pid_k in t1_pids
                    opp_rank = r2 if is_t1 else r1
                    ps["maps"] += 1
                    ps["rounds"] += rc
                    k_cnt = row["kills"]
                    a_cnt = row["assists"]
                    d_cnt = row["deaths"]
                    dmg = row["damage"]
                    ps["kills"] += k_cnt
                    ps["assists"] += a_cnt
                    ps["deaths"] += d_cnt
                    ps["damage"] += dmg
                    ps["hsKills"] += row["hsKills"]
                    ps["k2"] += row["k2"]
                    ps["k3"] += row["k3"]
                    ps["k4"] += row["k4"]
                    ps["k5"] += row["k5"]
                    rem_k = max(0, k_cnt - (2 * row["k2"] + 3 * row["k3"] + 4 * row["k4"] + 5 * row["k5"]))
                    ps["k1"] += rem_k
                    ps["openingKills"] += row["openingKills"]
                    ps["openingDeaths"] += row["openingDeaths"]
                    ps["sniperKills"] += row["sniperKills"]
                    ps["clutchKills"] += row["clutchKills"]

                    # Per-map HLTV 1.0 & Dave R2 CS2
                    rmk_v = (rem_k + 4 * row["k2"] + 9 * row["k3"] + 16 * row["k4"] + 25 * row["k5"]) / rc
                    g_map_r = ((k_cnt / rc) / 0.679 + 0.7 * max(0.0, 1.0 - d_cnt / rc) / 0.317 + rmk_v / 1.277) / 2.7
                    ps["sumGameR"] += g_map_r
                    r2_map = self._compute_dave_rating2(k_cnt, a_cnt, d_cnt, dmg, rc)["r2Cs2"]
                    if r2_map >= 0.85:
                        ps["maps085"] += 1
                    if r2_map >= 1.15:
                        ps["maps115"] += 1
                    if r2_map >= 1.30:
                        ps["maps130"] += 1

                    if is_big_ev:
                        ps["bigEv_r"] += rc; ps["bigEv_k"] += k_cnt; ps["bigEv_a"] += a_cnt; ps["bigEv_d"] += d_cnt; ps["bigEv_dmg"] += dmg
                    if is_elite_ev:
                        ps["eliteEv_r"] += rc; ps["eliteEv_k"] += k_cnt; ps["eliteEv_a"] += a_cnt; ps["eliteEv_d"] += d_cnt; ps["eliteEv_dmg"] += dmg
                    if is_big_match:
                        ps["bigMatch_r"] += rc; ps["bigMatch_k"] += k_cnt; ps["bigMatch_a"] += a_cnt; ps["bigMatch_d"] += d_cnt; ps["bigMatch_dmg"] += dmg
                    if opp_rank <= 10:
                        ps["t10_r"] += rc; ps["t10_k"] += k_cnt; ps["t10_a"] += a_cnt; ps["t10_d"] += d_cnt; ps["t10_dmg"] += dmg
                    if opp_rank <= 20:
                        ps["t20_r"] += rc; ps["t20_k"] += k_cnt; ps["t20_a"] += a_cnt; ps["t20_d"] += d_cnt; ps["t20_dmg"] += dmg
                    if opp_rank <= 30:
                        ps["t30_r"] += rc; ps["t30_k"] += k_cnt; ps["t30_a"] += a_cnt; ps["t30_d"] += d_cnt; ps["t30_dmg"] += dmg

                    bm = ps["byMap"].setdefault(mid, {"maps": 0, "r": 0, "k": 0, "a": 0, "d": 0, "dmg": 0})
                    bm["maps"] += 1
                    bm["r"] += rc; bm["k"] += k_cnt; bm["a"] += a_cnt; bm["d"] += d_cnt; bm["dmg"] += dmg

        # Incorporate playerCareerStats for fallback metrics & overall official match ratings
        pcs_by_pid: dict[int, dict[str, Any]] = {}
        for row in self.data.get("playerCareerStats", {}).get("playerCareerStats", []):
            if int(row.get("year", 0) or 0) != sel_year:
                continue
            pid_k = int(row.get("playerId", 0) or 0)
            mw = int(row.get("matchesWon", 0) or 0)
            ml = int(row.get("matchesLost", 0) or 0)
            rp = int(row.get("roundsPlayed", 0) or 0)
            if not pid_k or (mw + ml <= 0 and rp <= 0):
                continue
            agg = pcs_by_pid.setdefault(pid_k, {"matches": 0, "accR": 0.0, "rounds": 0, "k": 0, "a": 0, "d": 0, "dmg": 0, "ok": 0, "od": 0, "teams": []})
            agg["matches"] += (mw + ml)
            agg["accR"] += float(row.get("accumulativeRating", 0.0) or 0.0)
            agg["rounds"] += rp
            agg["k"] += int(row.get("accumulatedKills", 0) or 0)
            agg["a"] += int(row.get("accumulatedAssists", 0) or 0)
            agg["d"] += int(row.get("accumulateDeaths", 0) or 0)
            agg["dmg"] += int(row.get("accumulatedDamage", 0) or 0)
            agg["ok"] += int(row.get("accumulatedOpeningKills", 0) or 0)
            agg["od"] += int(row.get("accumulatedOpeningDeaths", 0) or 0)
            tid_r = int(row.get("teamId", 0) or 0)
            if tid_r:
                agg["teams"].append((int(row.get("month", 0) or 0) * 100, tid_r))

        # Compute summary metrics for every player who played in sel_year
        metrics_by_pid: dict[int, dict[str, Any]] = {}
        for pid_k in (set(p_stats.keys()) | set(pcs_by_pid.keys())):
            ps = p_stats.get(pid_k)
            pcs = pcs_by_pid.get(pid_k)
            maps_cnt = ps["maps"] if ps else 0
            r_cnt = ps["rounds"] if (ps and ps["rounds"] > 0) else (pcs["rounds"] if pcs else 0)
            if r_cnt <= 0:
                continue
            k_cnt = ps["kills"] if (ps and ps["rounds"] > 0) else (pcs["k"] if pcs else 0)
            a_cnt = ps["assists"] if (ps and ps["rounds"] > 0) else (pcs["a"] if pcs else 0)
            d_cnt = ps["deaths"] if (ps and ps["rounds"] > 0) else (pcs["d"] if pcs else 0)
            dmg_cnt = ps["damage"] if (ps and ps["rounds"] > 0) else (pcs["dmg"] if pcs else 0)
            ok_cnt = ps["openingKills"] if (ps and ps["rounds"] > 0) else (pcs["ok"] if pcs else 0)
            od_cnt = ps["openingDeaths"] if (ps and ps["rounds"] > 0) else (pcs["od"] if pcs else 0)

            d2 = self._compute_dave_rating2(k_cnt, a_cnt, d_cnt, dmg_cnt, r_cnt)
            game_r = (pcs["accR"] / pcs["matches"]) if (pcs and pcs["matches"] > 0) else ((ps["sumGameR"] / maps_cnt) if (ps and maps_cnt > 0) else d2["r2Cs2"])
            surviving = max(0.0, min(100.0, (1.0 - d2["dpr"]) * 100.0))
            multi_k_cnt = (ps["k2"] + ps["k3"] + ps["k4"] + ps["k5"]) if ps else 0
            multi_k_pct = (multi_k_cnt / r_cnt) * 100.0 if (ps and ps["rounds"] > 0) else 0.0
            op_att = ok_cnt + od_cnt
            op_succ = (ok_cnt / op_att) * 100.0 if op_att > 0 else 0.0
            r_swing = (d2["r2Cs2"] - 1.0) * 8.0 + ((ok_cnt - od_cnt) / r_cnt) * 15.0

            def _sub_r(prefix: str, min_rounds: int = 30) -> float | None:
                if not ps or ps[f"{prefix}_r"] < min_rounds:
                    return None
                return self._compute_dave_rating2(ps[f"{prefix}_k"], ps[f"{prefix}_a"], ps[f"{prefix}_d"], ps[f"{prefix}_dmg"], ps[f"{prefix}_r"])["r2Cs2"]

            map_splits = []
            if ps:
                for mid_k, bm in ps["byMap"].items():
                    if bm["maps"] >= 5 and bm["r"] >= 60:
                        mr2 = self._compute_dave_rating2(bm["k"], bm["a"], bm["d"], bm["dmg"], bm["r"])["r2Cs2"]
                        map_splits.append({"mapId": mid_k, "mapName": map_names.get(mid_k, f"Map {mid_k}"), "rating": mr2, "maps": bm["maps"]})

            metrics_by_pid[pid_k] = {
                "playerId": pid_k,
                "maps": maps_cnt,
                "matches": (ps["matches"] if ps else 0) or (pcs["matches"] if pcs else 0),
                "rounds": r_cnt,
                "kpr": round(d2["kpr"], 2),
                "dpr": round(d2["dpr"], 2),
                "surviving": round(surviving, 1),
                "adr": round(d2["adr"], 1),
                "impact": round(d2["impact"], 2),
                "kast": round(d2["kast"], 1),
                "multiKillPct": round(multi_k_pct, 1),
                "roundSwing": round(r_swing, 2),
                "rating": round(game_r, 2),
                "rating2Cs2": round(d2["r2Cs2"], 2),
                "rating2Csgo": round(d2["r2Csgo"], 2),
                "kdDiff": k_cnt - d_cnt,
                "hsPerRound": round((ps["hsKills"] / r_cnt) if ps else 0.0, 2),
                "sniperKpr": round((ps["sniperKills"] / r_cnt) if ps else 0.0, 2),
                "clutches": ps["clutchKills"] if ps else 0,
                "openingSuccess": round(op_succ, 1) if op_att >= 15 else None,
                "maps085Pct": round((ps["maps085"] / maps_cnt) * 100.0, 1) if maps_cnt >= 10 else None,
                "maps115Pct": round((ps["maps115"] / maps_cnt) * 100.0, 1) if maps_cnt >= 10 else None,
                "maps130Pct": round((ps["maps130"] / maps_cnt) * 100.0, 1) if maps_cnt >= 10 else None,
                "bigEventRating": _sub_r("bigEv"),
                "eliteEventRating": _sub_r("eliteEv"),
                "bigMatchRating": _sub_r("bigMatch"),
                "vsTop10Rating": _sub_r("t10"),
                "vsTop20Rating": _sub_r("t20"),
                "vsTop30Rating": _sub_r("t30"),
                "mapSplits": map_splits,
            }

        # Eligible pool for averages & notable-stat rankings
        pool = [m for m in metrics_by_pid.values() if m["maps"] >= 15 or m["matches"] >= 8]
        if len(pool) < 10:
            pool = [m for m in metrics_by_pid.values() if m["rounds"] >= 60]
        if not pool:
            pool = list(metrics_by_pid.values())

        def _avg(key: str, digits: int = 2) -> float:
            vals = [float(x[key]) for x in pool if x.get(key) is not None]
            return round(sum(vals) / len(vals), digits) if vals else 0.0

        averages = {
            "kpr": _avg("kpr", 2),
            "surviving": _avg("surviving", 1),
            "adr": _avg("adr", 1),
            "impact": _avg("impact", 2),
            "kast": _avg("kast", 1),
            "multiKillPct": _avg("multiKillPct", 1),
            "roundSwing": _avg("roundSwing", 2),
            "rating": _avg("rating", 2),
            "rating2Cs2": _avg("rating2Cs2", 2),
            "rating2Csgo": _avg("rating2Csgo", 2),
        }

        # Top 20 list + full player picker list
        top20_out: list[dict[str, Any]] = []
        for idx, c in enumerate(top20_raw, start=1):
            pid_k = int(c["playerId"])
            m_info = metrics_by_pid.get(pid_k) or {}
            top20_out.append({
                "playerId": pid_k,
                "rank": rank_by_pid.get(pid_k, idx),
                "name": c.get("name", ""),
                "teamName": c.get("teamName", "Free Agent"),
                "rating": m_info.get("rating2Cs2", c.get("t10Rating", c.get("overallRating", 0.0))),
                "mvps": int(c.get("mvps", 0) or 0),
                "evps": int(c.get("evps", 0) or 0),
            })

        all_players_out: list[dict[str, Any]] = []
        for pid_k, m_info in metrics_by_pid.items():
            p_obj = self.players_by_id.get(pid_k)
            if not p_obj:
                continue
            con = self.player_contract_by_pid.get(pid_k)
            tid_c = con["teamId"] if con else 0
            all_players_out.append({
                "playerId": pid_k,
                "name": p_obj.get("name", ""),
                "teamName": self.teams_by_id.get(tid_c, {}).get("name", "Free Agent") if tid_c else "Free Agent",
                "rating": m_info["rating2Cs2"],
                "rank": rank_by_pid.get(pid_k),
            })
        all_players_out.sort(key=lambda r: (r["rank"] if r["rank"] is not None else 9999, -r["rating"], r["playerId"]))

        # Select target player
        sel_pid = int(player_id) if (player_id and int(player_id) in self.players_by_id) else 0
        if not sel_pid:
            if top20_out:
                sel_pid = top20_out[0]["playerId"]
            elif all_players_out:
                sel_pid = all_players_out[0]["playerId"]
            elif self.data["players"]["players"]:
                sel_pid = int(self.data["players"]["players"][0]["id"])

        poster = self._build_single_poster_payload(
            sel_pid, sel_year, rank_by_pid.get(sel_pid),
            tmpl_names, tourn_by_id, ev_display_name, ev_placements_cache,
            p_stats, pcs_by_pid, metrics_by_pid, pool,
        )

        return {
            "loaded": True,
            "year": sel_year,
            "years": years,
            "finalized": bool(pred.get("finalized")),
            "averages": averages,
            "top20": top20_out,
            "allPlayers": all_players_out[:250],
            "poster": poster,
        }

    def _build_single_poster_payload(
        self,
        pid: int,
        year: int,
        rank: int | None,
        tmpl_names: dict[int, str],
        tourn_by_id: dict[int, dict[str, Any]],
        ev_display_name: dict[int, str],
        ev_placements_cache: dict[int, dict[str, Any]],
        p_stats: dict[int, dict[str, Any]],
        pcs_by_pid: dict[int, dict[str, Any]],
        metrics_by_pid: dict[int, dict[str, Any]],
        pool: list[dict[str, Any]],
    ) -> dict[str, Any]:
        p = self.players_by_id.get(pid) or {}
        con = self.player_contract_by_pid.get(pid)
        cur_tid = con["teamId"] if con else 0
        ps = p_stats.get(pid)
        pcs = pcs_by_pid.get(pid)
        m_info = metrics_by_pid.get(pid) or {
            "maps": 0, "matches": 0, "rounds": 0, "kpr": 0.0, "dpr": 0.0,
            "surviving": 0.0, "adr": 0.0, "impact": 0.0, "kast": 0.0,
            "multiKillPct": 0.0, "roundSwing": 0.0, "rating": 0.0,
            "rating2Cs2": 0.0, "rating2Csgo": 0.0, "kdDiff": 0,
            "hsPerRound": 0.0, "sniperKpr": 0.0, "clutches": 0,
            "openingSuccess": None, "maps085Pct": None, "maps115Pct": None,
            "maps130Pct": None, "bigEventRating": None, "eliteEventRating": None,
            "bigMatchRating": None, "vsTop10Rating": None, "vsTop20Rating": None,
            "vsTop30Rating": None, "mapSplits": [],
        }

        # Chronological teams played for in `year` (most recent first)
        team_hist: list[tuple[int, int]] = []
        if ps and ps["teams"]:
            team_hist.extend(ps["teams"])
        elif pcs and pcs["teams"]:
            team_hist.extend(pcs["teams"])
        seen_tids: list[int] = []
        if cur_tid:
            seen_tids.append(cur_tid)
        for _, tid_h in sorted(team_hist, key=lambda x: x[0], reverse=True):
            if tid_h and tid_h not in seen_tids:
                seen_tids.append(tid_h)
        team_names = [self.teams_by_id[t]["name"] for t in seen_tids if t in self.teams_by_id]

        # MVPs, EVPs, and Event Placings (1st, 2nd, 3rd) for `year`
        mvps: list[str] = []
        evps: list[str] = []
        matched_mvp_tmpls: set[int] = set()
        matched_evp_tmpls: set[int] = set()
        firsts: list[tuple[int, int, str]] = []
        seconds: list[tuple[int, int, str]] = []
        thirds: list[tuple[int, int, str]] = []

        played_tids = sorted(ps["tids"]) if ps else []
        for tid_e in played_tids:
            t_raw = tourn_by_id.get(tid_e, {})
            rep = int(t_raw.get("reputation", 0) or 0)
            tpl = int(t_raw.get("template", 0) or 0)
            ename = ev_display_name.get(tid_e) or t_raw.get("name") or tmpl_names.get(tpl, f"Event #{tid_e}")
            if int(t_raw.get("mvpId", 0) or 0) == pid and ename not in mvps:
                mvps.append(ename)
                matched_mvp_tmpls.add(tpl)
            if pid in {int(x or 0) for x in (t_raw.get("evpIds") or [])} and ename not in evps:
                evps.append(ename)
                matched_evp_tmpls.add(tpl)

            pl_c = ev_placements_cache.get(tid_e) or {}
            pl_map = pl_c.get("placements") or {}
            player_tids_in_ev = {
                int(t_m)
                for tid_k in seen_tids
                for t_m in [tid_k]
                if t_m in pl_map
            }
            # Fallback: inspect which team in this event holds this player's contract or match roster
            if not player_tids_in_ev and ps:
                for _, t_m in ps["teams"]:
                    if t_m in pl_map:
                        player_tids_in_ev.add(t_m)
            for t_m in player_tids_in_ev:
                lbl = pl_map.get(t_m)
                item = (-rep, tid_e, ename)
                if lbl == "1st":
                    firsts.append(item)
                elif lbl == "2nd":
                    seconds.append(item)
                elif lbl == "3rd-4th":
                    thirds.append(item)

        # Backfill any playerAwards for `year` not matched directly via tournament mvpId/evpIds
        for a in (p.get("playerAwards") or []):
            if int(a.get("year", 0) or 0) != year:
                continue
            atype = int(a.get("type", -1))
            tpl = int(a.get("tournamentTemplate", 0) or 0)
            ename = tmpl_names.get(tpl, f"Event #{tpl}")
            if atype == 0 and tpl not in matched_mvp_tmpls and ename not in mvps:
                mvps.append(ename)
                matched_mvp_tmpls.add(tpl)
            elif atype == 2 and tpl not in matched_evp_tmpls and ename not in evps:
                evps.append(ename)
                matched_evp_tmpls.add(tpl)

        def _dedup_placings(items: list[tuple[int, int, str]]) -> list[str]:
            # Prefer notable events (rep >= 13), fallback all
            notable = [x for x in items if -x[0] >= 13] or items
            out: list[str] = []
            seen: set[str] = set()
            for _, _, nm in sorted(notable):
                if nm not in seen:
                    seen.add(nm)
                    out.append(nm)
            return out[:12]

        # Build Notable Stats ranked against league pool
        def _rank_of(key: str, asc: bool = False) -> tuple[int, int]:
            val = m_info.get(key)
            if val is None:
                return (999, 0)
            vals = sorted({float(x[key]) for x in pool if x.get(key) is not None}, reverse=not asc)
            # Standard competition rank over pool rows
            pool_vals = [float(x[key]) for x in pool if x.get(key) is not None]
            if not pool_vals:
                return (999, 0)
            better = sum(1 for v in pool_vals if (v < float(val) if asc else v > float(val)))
            return (better + 1, len(pool_vals))

        cand_bullets: list[tuple[int, str]] = []
        metric_specs = [
            ("rating2Cs2", False, lambda v, rk: f"{v:.2f} rating 2.0 (#{rk})"),
            ("bigMatchRating", False, lambda v, rk: f"{v:.2f} rating in Big matches (#{rk})"),
            ("bigEventRating", False, lambda v, rk: f"{v:.2f} rating at Big Events (#{rk})"),
            ("eliteEventRating", False, lambda v, rk: f"{v:.2f} rating at Elite Events (#{rk})"),
            ("vsTop10Rating", False, lambda v, rk: f"{v:.2f} rating vs top 10 teams (#{rk})"),
            ("vsTop20Rating", False, lambda v, rk: f"{v:.2f} rating vs top 20 teams (#{rk})"),
            ("vsTop30Rating", False, lambda v, rk: f"{v:.2f} rating vs top 30 teams (#{rk})"),
            ("kpr", False, lambda v, rk: f"{v:.2f} kills per round (#{rk})"),
            ("dpr", True, lambda v, rk: f"{v:.2f} deaths per round (#{rk})"),
            ("surviving", False, lambda v, rk: f"{v:.1f}% survival rate (#{rk})"),
            ("adr", False, lambda v, rk: f"{v:.1f} damage per round (#{rk})"),
            ("kast", False, lambda v, rk: f"{v:.1f}% KAST (#{rk})"),
            ("impact", False, lambda v, rk: f"{v:.2f} Impact rating (#{rk})"),
            ("kdDiff", False, lambda v, rk: f"{'+' if v > 0 else ''}{int(v)} K-D difference (#{rk})"),
            ("multiKillPct", False, lambda v, rk: f"{v:.1f}% rounds with 2+ kills (#{rk})"),
            ("openingSuccess", False, lambda v, rk: f"{v:.1f}% opening kill success (#{rk})"),
            ("maps085Pct", False, lambda v, rk: f"{v:.1f}% maps rated 0.85+ (#{rk})"),
            ("maps115Pct", False, lambda v, rk: f"{v:.1f}% maps rated 1.15+ (#{rk})"),
            ("maps130Pct", False, lambda v, rk: f"{v:.1f}% maps rated 1.30+ (#{rk})"),
            ("hsPerRound", False, lambda v, rk: f"{v:.2f} headshots per round (#{rk})"),
            ("sniperKpr", False, lambda v, rk: f"{v:.2f} AWP kills per round (#{rk})"),
            ("clutches", False, lambda v, rk: f"{int(v)} clutch kills (#{rk})"),
        ]
        for key, asc, fmt in metric_specs:
            val = m_info.get(key)
            if val is None:
                continue
            if key == "sniperKpr" and float(val) < 0.08:
                continue
            if key == "clutches" and int(val) <= 0:
                continue
            if key == "kdDiff" and int(val) <= 0:
                continue
            rk, tot_n = _rank_of(key, asc=asc)
            if tot_n > 0 and rk <= 30:
                cand_bullets.append((rk, fmt(float(val), rk)))

        # Individual best maps
        for ms in sorted(m_info.get("mapSplits") or [], key=lambda x: -x["rating"])[:2]:
            mid_k = ms["mapId"]
            pool_map_vals = [
                sp["rating"]
                for pm in pool
                for sp in (pm.get("mapSplits") or [])
                if sp["mapId"] == mid_k
            ]
            if pool_map_vals:
                better = sum(1 for v in pool_map_vals if v > ms["rating"])
                rk = better + 1
                if rk <= 20:
                    cand_bullets.append((rk, f"{ms['rating']:.2f} rating on {ms['mapName']} (#{rk})"))

        cand_bullets.sort(key=lambda x: x[0])
        notable = [txt for _, txt in cand_bullets[:14]]
        if not notable:
            notable = [
                f"{m_info['rating2Cs2']:.2f} rating 2.0",
                f"{m_info['kpr']:.2f} kills per round",
                f"{m_info['adr']:.1f} damage per round",
                f"{m_info['kast']:.1f}% KAST",
            ]

        nid = int(p.get("nation", 0) or 0)
        return {
            "playerId": pid,
            "rank": rank if rank is not None else 1,
            "year": year,
            "nickname": p.get("name", f"Player #{pid}"),
            "realName": "",
            "age": int(p.get("age", 20) or 20),
            "nationId": nid,
            "nationName": gd.NATIONS.get(nid, ""),
            "nationIso2": _NATION_ISO2.get(nid, ""),
            "teams": " \u2022 ".join(team_names) if team_names else "Free Agent",
            "mvps": mvps[:12],
            "evps": evps[:12],
            "placings": {
                "first": _dedup_placings(firsts),
                "second": _dedup_placings(seconds),
                "third": _dedup_placings(thirds),
            },
            "stats": {
                "kpr": m_info["kpr"],
                "surviving": m_info["surviving"],
                "adr": m_info["adr"],
                "impact": m_info["impact"],
                "kast": m_info["kast"],
                "multiKillPct": m_info["multiKillPct"],
                "roundSwing": m_info["roundSwing"],
                "rating": m_info["rating2Cs2"],
                "rating2Cs2": m_info["rating2Cs2"],
                "rating2Csgo": m_info["rating2Csgo"],
                "ratingGame": m_info["rating"],
                "maps": m_info["maps"],
                "rounds": m_info["rounds"],
            },
            "notableStats": notable,
        }

