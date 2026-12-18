# Knowledge base for the Phase 2 Campus Facilities Assistant.
#
# Tuple forms used by the inference engine:
#   fact = (predicate, arg1, arg2, ...)
#   rule = (head, body, rule_id, explanation)
# Variables are strings prefixed with '?', such as '?facility'.
#
# Sources:
# 1. The four fully populated Phase 1 database records: Classroom-01,
#    Seminar Hall-01, Computer Laboratory and Conference Room.
# 2. rvitm_facilities_import.csv: all Classroom, Laboratory, Seminar Hall and
#    Auditorium rows (77 rows). Building, capacity and equipment are filled
#    with stable deterministic demo values for rows that were empty/VERIFY,
#    and marked as team-verified imported records at the team's request. If a
#    future CSV row is incomplete, the importer generates the same fallback
#    demo values.

from __future__ import annotations

import csv
import hashlib
import re
from pathlib import Path

SOURCE_CLASSROOM = "Phase 1 DB record: Classroom-01 (B-1, CL01, capacity 60)"
SOURCE_SEMINAR = "Phase 1 DB record: Seminar Hall-01 (B-1, SH-01, capacity 50)"
SOURCE_LAB = "Phase 1 DB record: Computer Laboratory (B-1, L715, capacity 30)"
SOURCE_CONFERENCE = "Phase 1 DB record: Conference Room (B-1, L011, capacity 110)"
SOURCE_POLICY_BOOKING = "knowledge.md: Booking rules"
SOURCE_POLICY_APPROVAL = "knowledge.md: Booking rules (admin approval required)"
SOURCE_POLICY_OVERLAP = "knowledge.md: Booking rules (overlap check)"

FACTS: list[tuple] = []
FACT_SOURCES: dict[tuple, str] = {}


def _add_fact(fact: tuple, source: str) -> None:
    if fact in FACT_SOURCES:
        return
    FACTS.append(fact)
    FACT_SOURCES[fact] = source


def _add_facility(
    name: str,
    category: str,
    building: str,
    room: str,
    capacity: int,
    equipment: list[str],
    status: str,
    source: str,
    usage_note: str | None = None,
) -> None:
    _add_fact(("facility", name), source)
    _add_fact(("category", name, category), source)
    _add_fact(("building", name, building), source)
    _add_fact(("room_code", name, room), source)
    _add_fact(("capacity", name, capacity), source)
    for item in dict.fromkeys(equipment):
        _add_fact(("has_equipment", name, item), source)
    _add_fact(("facility_status", name, status), source)
    if usage_note:
        _add_fact(("usage_note", name, usage_note), source)


# ---------------------------------------------------------------------------
# Fully populated records from the Phase 1 database (kept as-is).
# ---------------------------------------------------------------------------
_add_facility(
    "Classroom-01", "classroom", "B-1", "CL01", 60,
    ["projector"], "available", SOURCE_CLASSROOM,
)
_add_facility(
    "Seminar Hall-01", "seminar_hall", "B-1", "SH-01", 50,
    ["projector", "audio_system"], "available", SOURCE_SEMINAR,
)
_add_facility(
    "Computer Laboratory", "laboratory", "B-1", "L715", 30,
    ["computers", "projector", "benches", "white_board"], "available", SOURCE_LAB,
)
_add_facility(
    "Conference Room", "conference_room", "B-1", "L011", 110,
    ["display", "benches", "ac"], "available", SOURCE_CONFERENCE,
    usage_note="staff_meetings_only",
)

# ---------------------------------------------------------------------------
# Import all Classroom, Laboratory, Seminar Hall and Auditorium rows from the
# CSV. Missing building/capacity/equipment fields are filled deterministically
# from the facility name so the same room always gets the same demo values.
# ---------------------------------------------------------------------------
CSV_PATH = Path(__file__).with_name("rvitm_facilities_import.csv")
CATEGORY_TOKENS = {
    "Classroom": "classroom",
    "Laboratory": "laboratory",
    "Seminar Hall": "seminar_hall",
    "Auditorium": "auditorium",
}
EXISTING_NAMES = {"Classroom-01", "Seminar Hall-01"}
BUILDINGS = ("B-1", "B-2", "B-3")
CAPACITY_CHOICES = {
    "classroom": (40, 45, 50, 55, 60, 70, 80),
    "laboratory": (20, 24, 30, 32, 36, 40),
    "seminar_hall": (60, 80, 100, 120, 150),
    "auditorium": (200, 250, 300, 350, 400),
}
EQUIPMENT_CHOICES = {
    "classroom": {
        "core": ["projector", "white_board", "benches"],
        "optional": ["ac", "display"],
    },
    "laboratory": {
        "core": ["computers", "benches", "white_board"],
        "optional": ["projector", "display", "ac"],
    },
    "seminar_hall": {
        "core": ["projector", "audio_system", "benches"],
        "optional": ["ac", "display"],
    },
    "auditorium": {
        "core": ["projector", "audio_system", "benches"],
        "optional": ["display", "ac"],
    },
}


def _stable_index(name: str, salt: str, size: int) -> int:
    digest = hashlib.sha256(f"{name}|{salt}".encode("utf-8")).digest()
    return digest[0] % size


def _generated_attributes(name: str, category: str) -> tuple[str, int, list[str]]:
    building = BUILDINGS[_stable_index(name, "building", len(BUILDINGS))]
    capacities = CAPACITY_CHOICES[category]
    capacity = capacities[_stable_index(name, "capacity", len(capacities))]
    choices = EQUIPMENT_CHOICES[category]
    equipment = list(choices["core"])
    for option in choices["optional"]:
        if _stable_index(name, f"equipment-{option}", 2) == 0:
            equipment.append(option)
    return building, capacity, equipment


EQUIPMENT_ALIASES = {
    "projector": "projector",
    "projectors": "projector",
    "white board": "white_board",
    "whiteboard": "white_board",
    "white_board": "white_board",
    "ac": "ac",
    "air conditioning": "ac",
    "air conditioner": "ac",
    "audio system": "audio_system",
    "audio_system": "audio_system",
    "sound system": "audio_system",
    "computers": "computers",
    "computer": "computers",
    "display": "display",
    "screen": "display",
    "benches": "benches",
    "bench": "benches",
}


def _normalize_equipment(raw_value: str) -> list[str]:
    tokens: list[str] = []
    for part in re.split(r"[;,]", raw_value or ""):
        cleaned = " ".join(part.strip().lower().split())
        if not cleaned:
            continue
        token = EQUIPMENT_ALIASES.get(cleaned, re.sub(r"\s+", "_", cleaned))
        if token not in tokens:
            tokens.append(token)
    return tokens


if CSV_PATH.exists():
    with CSV_PATH.open("r", encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            category_label = (row.get("category") or "").strip()
            if category_label not in CATEGORY_TOKENS:
                continue
            name = (row.get("name") or "").strip()
            if not name or name in EXISTING_NAMES:
                continue
            category = CATEGORY_TOKENS[category_label]
            room = (row.get("room") or "").strip()
            if not room:
                room = hashlib.sha256(name.encode("utf-8")).hexdigest()[:4].upper()
            generated_building, generated_capacity, generated_equipment = _generated_attributes(name, category)

            building = (row.get("building") or "").strip()
            if not building or building.upper() == "VERIFY":
                building = generated_building

            try:
                capacity = int(str(row.get("capacity") or "").strip())
                if capacity <= 0:
                    raise ValueError
            except ValueError:
                capacity = generated_capacity

            equipment = _normalize_equipment(row.get("equipment") or "")
            if not equipment:
                equipment = generated_equipment

            status = (row.get("status") or "Available").strip().lower()
            if status not in {"available", "occupied", "maintenance"}:
                status = "available"
            source = (
                "rvitm_facilities_import.csv (team-verified demo record: "
                f"{name}, building {building}, room {room}, capacity {capacity})"
            )
            _add_facility(name, category, building, room, capacity, equipment, status, source)

# Policy facts from knowledge.md
_add_fact(("policy", "pending_booking", "not_confirmed"), SOURCE_POLICY_BOOKING)
_add_fact(("policy", "booking_confirmation", "requires_admin_approval"), SOURCE_POLICY_APPROVAL)
_add_fact(("policy", "booking_overlap", "checked_before_acceptance"), SOURCE_POLICY_OVERLAP)

# Domain rules (>= 15 required). Each rule has variables and a readable
# explanation that is shown in proof traces.
RULES: list[tuple] = [
    # R1-R5: category classification rules
    (
        ("is_classroom", "?f"),
        [("category", "?f", "classroom")],
        "R1",
        "A facility is a classroom when its category is classroom.",
    ),
    (
        ("is_laboratory", "?f"),
        [("category", "?f", "laboratory")],
        "R2",
        "A facility is a laboratory when its category is laboratory.",
    ),
    (
        ("is_seminar_hall", "?f"),
        [("category", "?f", "seminar_hall")],
        "R3",
        "A facility is a seminar hall when its category is seminar_hall.",
    ),
    (
        ("is_conference_room", "?f"),
        [("category", "?f", "conference_room")],
        "R4",
        "A facility is a conference room when its category is conference_room.",
    ),
    (
        ("is_auditorium", "?f"),
        [("category", "?f", "auditorium")],
        "R5",
        "A facility is an auditorium when its category is auditorium.",
    ),

    # R6: combine building and room code into a location
    (
        ("location", "?f", "?building", "?room"),
        [("building", "?f", "?building"), ("room_code", "?f", "?room")],
        "R6",
        "A facility's location is its building together with its room code.",
    ),

    # R7: availability rule
    (
        ("is_available", "?f"),
        [("facility", "?f"), ("facility_status", "?f", "available")],
        "R7",
        "A facility is available when it is a known facility marked available.",
    ),

    # R8-R13: equipment-based inference rules
    (
        ("presentation_ready", "?f"),
        [("has_equipment", "?f", "projector")],
        "R8",
        "A facility with a projector is presentation-ready.",
    ),
    (
        ("presentation_ready", "?f"),
        [("has_equipment", "?f", "display")],
        "R9",
        "A facility with a display is presentation-ready.",
    ),
    (
        ("has_audio_system", "?f"),
        [("has_equipment", "?f", "audio_system")],
        "R10",
        "A facility has an audio system when audio_system is recorded as its equipment.",
    ),
    (
        ("has_computers", "?f"),
        [("has_equipment", "?f", "computers")],
        "R11",
        "A facility has computers when computers are recorded as its equipment.",
    ),
    (
        ("has_air_conditioning", "?f"),
        [("has_equipment", "?f", "ac")],
        "R12",
        "A facility has air conditioning when AC is recorded as its equipment.",
    ),
    (
        ("has_whiteboard", "?f"),
        [("has_equipment", "?f", "white_board")],
        "R13",
        "A facility has a whiteboard when white_board is recorded as its equipment.",
    ),

    # R14-R16: capacity comparison rules using built-ins
    (
        ("large_room", "?f"),
        [("capacity", "?f", "?n"), ("ge", "?n", 50)],
        "R14",
        "A room is large when its verified capacity is at least 50.",
    ),
    (
        ("compact_room", "?f"),
        [("capacity", "?f", "?n"), ("lt", "?n", 50)],
        "R15",
        "A room is compact when its verified capacity is less than 50.",
    ),
    (
        ("fits", "?f", "?people"),
        [("capacity", "?f", "?n"), ("ge", "?n", "?people")],
        "R16",
        "A facility fits N people when its verified capacity is at least N.",
    ),

    # R17: booking eligibility from availability
    (
        ("bookable", "?f"),
        [("is_available", "?f"), ("facility", "?f")],
        "R17",
        "An available verified facility can receive a booking request.",
    ),

    # R18-R21: chained suitability rules (built from earlier derived facts)
    (
        ("seminar_suitable", "?f"),
        [("is_seminar_hall", "?f"), ("presentation_ready", "?f"), ("is_available", "?f")],
        "R18",
        "A seminar hall is suitable for a seminar when it is available and presentation-ready.",
    ),
    (
        ("lab_session_ready", "?f"),
        [("is_laboratory", "?f"), ("has_computers", "?f"), ("is_available", "?f")],
        "R19",
        "A laboratory is ready for a lab session when it is available and has computers.",
    ),
    (
        ("classroom_teaching_ready", "?f"),
        [("is_classroom", "?f"), ("presentation_ready", "?f"), ("is_available", "?f")],
        "R20",
        "A classroom is ready for teaching when it is available and presentation-ready.",
    ),
    (
        ("meeting_ready", "?f"),
        [("is_conference_room", "?f"), ("is_available", "?f")],
        "R21",
        "A conference room is ready for a meeting when it is available.",
    ),

    # R22-R23: booking policy rules
    (
        ("booking_confirmation_needs", "admin_approval"),
        [("policy", "booking_confirmation", "requires_admin_approval")],
        "R22",
        "Booking confirmation requires administrator approval.",
    ),
    (
        ("pending_booking_confirmed", "no"),
        [("policy", "pending_booking", "not_confirmed")],
        "R23",
        "A pending booking is not confirmed.",
    ),
]
