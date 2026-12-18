from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Intent:
    name: str
    slots: dict[str, str]
    needs_follow_up: bool = False
    follow_up_question: str = ""


FACILITY_INTENTS = {"facility_details", "capacity", "availability", "facility_list", "suitability", "fits"}

FOLLOW_UP_FACILITY = (
    "Which facility or category do you mean? For example: Classroom-01, "
    "Seminar Hall-01, Computer Laboratory, or Conference Room."
)
FOLLOW_UP_PEOPLE = "How many people should the facility hold?"
FOLLOW_UP_PURPOSE = (
    "What should the facility be used for (seminar, lab session, "
    "classroom teaching, or meeting)?"
)

CATEGORY_PATTERNS = (
    ("seminar_hall", r"\bseminar\s+halls?\b"),
    ("conference_room", r"\bconference\s+rooms?\b"),
    ("classroom", r"\bclass\s*rooms?\b"),
    ("laboratory", r"\blabs?\b|\blaborator(?:y|ies)\b"),
    ("auditorium", r"\bauditoriums?\b"),
)

EQUIPMENT_SYNONYMS = (
    (r"\bprojectors?\b", "projector"),
    (r"\baudio(?:\s+system)?\b|\bsound\s+system\b", "audio_system"),
    (r"\bcomputers?\b", "computers"),
    (r"\bdisplays?\b|\bscreens?\b", "display"),
    (r"\bair\s*condition(?:er|ed|ing)?\b|\bac\b", "ac"),
    (r"\bwhite\s*boards?\b", "white_board"),
    (r"\bbenches?\b", "benches"),
)

# Words that should not be mistaken for the name of a laboratory in
# phrases such as "free labs" or "which laboratories".
LAB_PREFIX_STOPWORDS = {
    "a", "all", "an", "any", "are", "available", "campus", "display", "do", "does",
    "facility", "facilities", "for", "free", "from", "have", "has", "in", "is", "it",
    "lab", "laboratories", "laboratory", "labs", "list", "many", "my", "of", "open",
    "our", "room", "rooms", "show", "tell", "the", "this", "that", "to", "vacant",
    "what", "which", "with", "your",
}


def _strip_leading_zeros(number: str) -> str:
    value = int(number)
    return f"{value:02d}" if value < 10 else str(value)


def extract_category(text: str) -> str | None:
    for category, pattern in CATEGORY_PATTERNS:
        if re.search(pattern, text, re.I):
            return category
    return None


def extract_status(text: str) -> str | None:
    low = text.lower()
    if re.search(r"\b(available|free|vacant|open)\b", low):
        return "available"
    if re.search(r"\b(under\s+maintenance|maintenance|repair)\b", low):
        return "maintenance"
    if re.search(r"\boccupied\b", low):
        return "occupied"
    return None


def extract_facility_ref(text: str) -> str | None:
    match = re.search(r"\bseminar\s*hall\s*[-#]?\s*(\d+)\b", text, re.I)
    if match:
        return f"Seminar Hall-{_strip_leading_zeros(match.group(1))}"
    match = re.search(r"\bclass\s*room\s*[-#]?\s*(\d+)\b", text, re.I)
    if match:
        return f"Classroom-{_strip_leading_zeros(match.group(1))}"
    if re.search(r"\bcomputer\s+lab(?:oratory)?\b", text, re.I):
        return "Computer Laboratory"
    if re.search(r"\bconference\s+room\b(?!s)", text, re.I):
        return "Conference Room"
    match = re.search(r"\bauditorium\s*[-#]?\s*(\d+)\b", text, re.I)
    if match:
        return f"Auditorium-{_strip_leading_zeros(match.group(1))}"
    match = re.search(r"\b([a-z][a-z&._-]*)\s+labs?\b", text, re.I)
    if match and match.group(1).lower() not in LAB_PREFIX_STOPWORDS:
        return f"{match.group(1).capitalize()} Lab"
    match = re.search(r"\b([a-z][a-z&._-]*)\s+laborator(?:y|ies)\b", text, re.I)
    if match and match.group(1).lower() not in LAB_PREFIX_STOPWORDS:
        return f"{match.group(1).capitalize()} Laboratory"
    match = re.search(r"\b(?:lab|laboratory)\s*[-#]?\s*([a-z]*\d+[a-z0-9-]*)\b", text, re.I)
    if match:
        return match.group(0).upper()
    match = re.search(r"\broom\s+([a-z]{1,3}\s*[-#]?\s*\d{2,4})\b", text, re.I)
    if match:
        return re.sub(r"[\s#-]+", "", match.group(1)).upper()
    match = re.search(r"\b([a-z]{1,3}-?\d{2,4})\b", text, re.I)
    if match:
        return match.group(1).upper()
    return None


def extract_requested_equipment(text: str) -> str | None:
    low = text.lower()
    # Remove facility names first so "Computer Laboratory" is not read as
    # asking whether the room has computers.
    low = re.sub(
        r"\b(?:computer|physics|chemistry|dsa|dvl|python|java|electronics|mechanical|civil)\s+lab(?:oratory)?\b",
        " ",
        low,
    )
    low = re.sub(
        r"\b(?:seminar\s+hall|class\s*room|conference\s+room|auditorium)[\s#-]*\d*\b",
        " ",
        low,
    )
    for pattern, equipment in EQUIPMENT_SYNONYMS:
        if re.search(pattern, low):
            return equipment
    return None


def extract_purpose(text: str) -> str | None:
    low = text.lower()
    # Remove facility names so "Seminar Hall-01" is not mistaken for the
    # purpose word "seminar".
    low = re.sub(
        r"\b(?:seminar\s+hall|class\s*room|conference\s+room|auditorium)[\s#-]*\d*\b",
        " ",
        low,
    )
    low = re.sub(
        r"\b(?:computer|physics|chemistry|dsa|dvl|python|java|electronics|mechanical|civil)\s+lab(?:oratory)?\b",
        " ",
        low,
    )
    if re.search(r"\bseminar\b|\bpresentation\b|\bworkshop\b|\bconference session\b", low):
        return "seminar"
    if re.search(r"\blab(?:oratory)?\s+session\b|\bpractical\b|\bexperiment", low):
        return "lab_session"
    if re.search(r"\bteaching\b|\blecture\b|\bclass\s+session\b|\bclasses\b", low):
        return "classroom"
    if re.search(r"\bmeeting\b|\bdiscussion\b", low):
        return "meeting"
    return None


def extract_people(text: str) -> int | None:
    match = re.search(
        r"\b(\d+)\s*(?:people|persons?|students?|seats?|attendees?|participants?)\b",
        text,
        re.I,
    )
    if match:
        return int(match.group(1))
    match = re.search(r"\b(?:hold|fit|accommodate|seat|take)\s+(\d+)\b", text, re.I)
    if match:
        return int(match.group(1))
    return None


def extract_slots(text: str) -> dict[str, str]:
    slots: dict[str, str] = {}
    category = extract_category(text)
    if category:
        slots["category"] = category
    facility = extract_facility_ref(text)
    if facility:
        slots["facility_id"] = facility
    status = extract_status(text)
    if status:
        slots["status"] = status
    return slots


def _is_bare_slot_answer(text: str) -> bool:
    low = text.lower()
    question_or_intent_words = (
        r"\b(what|where|when|why|who|how|which|is|are|was|were|does|do|did|can|could|"
        r"would|should|tell|show|list|explain|define|describe|booking|book|reserve|"
        r"capacity|seats?|equipment|available|free|vacant|open|suitable|ready|fit|"
        r"hold|accommodate|location|located|building|details?|about|information|"
        r"confirm|pending|approved|rejected|maintenance|occupied)\b"
    )
    return not re.search(question_or_intent_words, low)


def recognize_intent(message: str, previous_intent: str | None = None) -> Intent:
    text = " ".join(message.strip().split())
    if not text:
        return Intent("empty", {}, True, "What would you like to know about campus facilities or bookings?")
    low = text.lower()
    slots = extract_slots(text)

    # 1. Explanation request
    if re.search(
        r"\bwhy\b|\bhow did you (?:decide|know|get that|prove)\b|\bshow (?:me )?(?:the )?(?:proof|rules?|reason)\b|\bexplain (?:that|your answer)\b",
        low,
    ):
        return Intent("why", {"previous_intent": previous_intent or ""})

    # 2. Greeting
    if re.search(r"^(hi|hello|hey|good morning|good afternoon|good evening)[!. ]*$", low):
        return Intent("greeting", {})

    # 3. Booking status question (before booking procedure)
    if re.search(
        r"\bbooking\s+status\b|\b(my|our)\b.*\b(booking|reservation|request)\b|"
        r"\b(pending|approved|rejected|cancelled|canceled)\b.*\b(booking|reservation)\b|"
        r"\bconfirm\b.*\bbooking\b",
        low,
    ):
        return Intent("booking_status", slots)

    # 4. Booking procedure question
    if (
        re.search(r"\b(how|steps?|process|procedure|way)\b.*\b(book|booking|reserve|reservation|request)\b", low)
        or re.search(
            r"\b(book|reserve|request)\b.*\b(room|hall|lab|laboratory|facility|facilities|classroom|auditorium|conference)\b",
            low,
        )
        or re.search(r"\bbooking\s+(?:steps?|process|procedure|rules?)\b", low)
    ):
        return Intent("booking_procedure", slots)

    # 5. A short answer to the previous follow-up question, e.g. "Classroom-01"
    if previous_intent == "fits" and extract_people(text) is not None:
        slots["people"] = str(extract_people(text))
        return Intent("fits", slots)
    if previous_intent == "suitability" and not slots.get("purpose"):
        purpose = extract_purpose(text)
        if purpose:
            slots["purpose"] = purpose
            return Intent("suitability", slots)
    if (
        previous_intent in FACILITY_INTENTS
        and (slots.get("facility_id") or slots.get("category"))
        and _is_bare_slot_answer(text)
    ):
        return Intent(previous_intent, slots)

    # 6. Capacity-fit question: "Can Classroom-01 hold 100 students?"
    if re.search(r"\b(hold|fit|accommodate|seat|take)\b", low) and re.search(r"\b\d+\b", low) and re.search(
        r"\b(can|does|could|will|would|people|persons?|students?|seats?|attendees?|participants?)\b",
        low,
    ):
        people = extract_people(text)
        if people is not None:
            slots["people"] = str(people)
        if not slots.get("facility_id") and not slots.get("category"):
            return Intent("fits", slots, True, FOLLOW_UP_FACILITY)
        if people is None:
            return Intent("fits", slots, True, FOLLOW_UP_PEOPLE)
        return Intent("fits", slots)

    # 7. Suitability question: "Is Seminar Hall-01 suitable for a seminar?"
    if re.search(r"\b(suitable|good for|ready for|can be used for|usable for|meant for)\b", low):
        purpose = extract_purpose(text)
        if purpose:
            slots["purpose"] = purpose
        if not slots.get("facility_id") and not slots.get("category"):
            return Intent("suitability", slots, True, FOLLOW_UP_FACILITY)
        if purpose is None:
            return Intent("suitability", slots, True, FOLLOW_UP_PURPOSE)
        return Intent("suitability", slots)

    # 8. Location question
    if re.search(r"\b(where|location|located|building|which room|room number|room code)\b", low):
        slots["topic"] = "location"
        if not slots.get("facility_id") and not slots.get("category"):
            return Intent("facility_details", slots, True, FOLLOW_UP_FACILITY)
        return Intent("facility_details", slots)

    # 9. Capacity question
    if re.search(r"\b(capacity|seats?|how many (?:people|persons|students|seats)|accommodate how many)\b", low):
        if not slots.get("facility_id") and not slots.get("category"):
            return Intent("capacity", slots, True, FOLLOW_UP_FACILITY)
        return Intent("capacity", slots)

    # 10. Equipment / feature question
    requested_equipment = extract_requested_equipment(text)
    has_feature_verb = re.search(
        r"\b(have|has|contain|contains|include|includes|does|do|is|are|with)\b", low
    )
    if re.search(
        r"\b(equipment|equipped|amenities|facilities? (?:in|at)|what(?:'s| is) in|what does .* have|features?)\b",
        low,
    ) or (requested_equipment and has_feature_verb):
        slots["topic"] = "equipment"
        if requested_equipment:
            slots["requested_equipment"] = requested_equipment
        if not slots.get("facility_id") and not slots.get("category"):
            return Intent("facility_details", slots, True, FOLLOW_UP_FACILITY)
        return Intent("facility_details", slots)

    # 11. General details request
    if re.search(r"\b(details?|about|information (?:on|about)|info (?:on|about)|describe)\b", low):
        slots["topic"] = "general"
        if not slots.get("facility_id") and not slots.get("category"):
            return Intent("facility_details", slots, True, FOLLOW_UP_FACILITY)
        return Intent("facility_details", slots)

    # 12. Availability
    if slots.get("status") is not None or re.search(r"\b(available|free|vacant|open|maintenance|occupied)\b", low):
        if slots.get("facility_id") and not re.search(r"\b(which|list|show|all|what|are there|any)\b", low):
            return Intent("availability", slots)
        if slots.get("facility_id") and re.search(r"\b(is|are)\b", low) and not re.search(
            r"\b(which|list|show|all|what)\b", low
        ):
            return Intent("availability", slots)
        if slots.get("category") or re.search(
            r"\b(facilit(?:y|ies)|rooms?|labs?|laborator(?:y|ies)|halls?|classrooms?|auditoriums?)\b",
            low,
        ):
            return Intent("facility_list", slots)
        return Intent("facility_list", slots)

    # 13. Facility list request
    if re.search(r"\b(list|show|which|what|display|name|tell me)\b", low) and re.search(
        r"\b(facilit(?:y|ies)|rooms?|labs?|laborator(?:y|ies)|halls?|classrooms?|auditoriums?|conference rooms?)\b",
        low,
    ):
        if slots.get("facility_id") and re.search(r"\b(show|display|tell me)\b", low) and not re.search(
            r"\b(which|list|all|available|free)\b", low
        ):
            slots["topic"] = "general"
            return Intent("facility_details", slots)
        return Intent("facility_list", slots)

    # 14. Bare facility/category mention
    if slots.get("facility_id"):
        slots.setdefault("topic", "general")
        return Intent("facility_details", slots)
    if slots.get("category"):
        return Intent("facility_list", slots)

    return Intent("out_of_scope", {})
