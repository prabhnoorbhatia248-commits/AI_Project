from __future__ import annotations

import re
from typing import Any

from inference_engine import (
    apply_substitution,
    backward_chain,
    format_substitution,
    format_term,
    forward_chain,
    resolution_refute,
    unify,
)
from intents import Intent, recognize_intent
from knowledge_base import FACTS, FACT_SOURCES, RULES

HELP = "I can help with campus facility listings, availability, details, capacity, suitability, and booking steps."
BOOKING_STEPS = (
    "To request a booking: sign in, open the booking page, choose a facility, date, start/end time, and purpose, then submit the request. "
    "It remains pending until an administrator approves it. Check the booking page for its status."
)

FACILITY_NAMES = [fact[1] for fact in FACTS if fact[0] == "facility"]
FACTS_SET = set(FACTS)

CATEGORY_LABELS = {
    "classroom": "classroom",
    "laboratory": "laboratory",
    "seminar_hall": "seminar hall",
    "conference_room": "conference room",
    "auditorium": "auditorium",
}
PLURAL_LABELS = {
    "classroom": "classrooms",
    "laboratory": "laboratories",
    "seminar_hall": "seminar halls",
    "conference_room": "conference rooms",
    "auditorium": "auditoriums",
}
CATEGORY_PREDICATES = {
    "classroom": "is_classroom",
    "laboratory": "is_laboratory",
    "seminar_hall": "is_seminar_hall",
    "conference_room": "is_conference_room",
    "auditorium": "is_auditorium",
}
CATEGORY_RULES = {
    "classroom": "R1",
    "laboratory": "R2",
    "seminar_hall": "R3",
    "conference_room": "R4",
    "auditorium": "R5",
}
EQUIPMENT_LABELS = {
    "audio_system": "audio system",
    "white_board": "white board",
    "ac": "AC",
    "computers": "computers",
    "projector": "projector",
    "display": "display",
    "benches": "benches",
}
PURPOSE_PREDICATES = {
    "seminar": "seminar_suitable",
    "lab_session": "lab_session_ready",
    "classroom": "classroom_teaching_ready",
    "meeting": "meeting_ready",
}
PURPOSE_RULES = {
    "seminar": "R18",
    "lab_session": "R19",
    "classroom": "R20",
    "meeting": "R21",
}
PURPOSE_PHRASES = {
    "seminar": "suitable for a seminar",
    "lab_session": "ready for a lab session",
    "classroom": "ready for classroom teaching",
    "meeting": "ready for a meeting",
}


def _facility_key(value: str) -> str:
    text = value.lower().strip()
    text = re.sub(r"\bclass\s*room\b", "classroom", text)
    text = re.sub(r"\bcomputer\s+lab\b", "computer laboratory", text)
    text = re.sub(r"\blabs?\b", "laboratory", text)
    text = re.sub(r"\blaboratories\b", "laboratory", text)
    text = re.sub(r"\d+", lambda match: str(int(match.group(0))), text)
    text = re.sub(r"[^a-z0-9]+", "", text)
    return text


def _resolve_facility(reference: str | None) -> str | None:
    if not reference:
        return None
    key = _facility_key(reference)
    for name in FACILITY_NAMES:
        if _facility_key(name) == key:
            return name
    for fact in FACTS:
        if fact[0] == "room_code" and _facility_key(str(fact[2])) == key:
            return fact[1]
    return None


def _facts_matching(predicate: str, *args: Any) -> list[tuple]:
    matches = []
    for fact in FACTS:
        if fact[0] != predicate:
            continue
        if all(fact[index + 1] == value for index, value in enumerate(args)):
            matches.append(fact)
    return matches


def _fact_value(predicate: str, facility: str) -> Any:
    matches = _facts_matching(predicate, facility)
    return matches[0][2] if matches else None


def _equipment_label(token: str) -> str:
    return EQUIPMENT_LABELS.get(token, str(token).replace("_", " "))


def _explanation_from_proof(node: dict[str, Any] | None) -> list[str]:
    if not node:
        return []
    lines: list[str] = []

    def walk(current: dict[str, Any]) -> None:
        kind = current.get("type")
        if kind == "fact":
            fact = current.get("fact")
            source = FACT_SOURCES.get(fact, "knowledge base")
            substitution = current.get("substitution") or {}
            suffix = ""
            if substitution:
                suffix = f" with substitution {format_substitution(substitution)}"
            lines.append(f"Fact {format_term(fact)}{suffix} (source: {source}).")
        elif kind == "builtin":
            verdict = "true" if current.get("passed") else "false"
            lines.append(f"Comparison {format_term(current.get('goal'))} is {verdict}.")
        elif kind == "rule":
            substitution = current.get("substitution") or {}
            lines.append(
                f"Rule {current.get('rule')} ({current.get('explanation', '')}) "
                f"proves {format_term(current.get('goal'))} using {format_substitution(substitution)}."
            )
            for child in current.get("children", []):
                walk(child)

    walk(node)
    return list(dict.fromkeys(lines))


def _explanation_from_result(result: dict[str, Any], limit: int | None = None) -> list[str]:
    lines: list[str] = []
    for solution in result.get("solutions", []):
        lines.extend(_explanation_from_proof(solution.get("proof")))
        if limit is not None and len(lines) >= limit:
            break
    if not lines and result.get("proved"):
        lines.append(f"Proved query {format_term(result.get('query'))}.")
    return list(dict.fromkeys(lines))


def _failed_proof_explanation(query: tuple) -> list[str]:
    lines = [f"No fact or chain of rules could prove {format_term(query)}."]
    for head, body, rule_id, explanation in RULES:
        if not head or not query or head[0] != query[0]:
            continue
        substitution = unify(head, query, {})
        if substitution is None:
            continue
        requirements = ", ".join(
            format_term(apply_substitution(goal, substitution)) for goal in body
        )
        lines.append(f"Rule {rule_id} would require: {requirements} ({explanation})")
    return lines


def _coverage_summary() -> str:
    counts: dict[str, int] = {}
    for fact in FACTS:
        if fact[0] == "category":
            counts[fact[2]] = counts.get(fact[2], 0) + 1
    order = ["classroom", "laboratory", "seminar_hall", "auditorium", "conference_room"]
    parts = []
    for category in order:
        if counts.get(category):
            label = PLURAL_LABELS.get(category, category.replace("_", " "))
            parts.append(f"{counts[category]} {label}")
    return ", ".join(parts)


def _facility_missing_text(reference: str) -> str:
    return (
        f"I have no verified facility record for '{reference}', so I cannot answer without guessing. "
        f"The verified knowledge base currently covers {len(FACILITY_NAMES)} facilities ({_coverage_summary()})."
    )


def _dedupe(lines: list[str]) -> list[str]:
    return list(dict.fromkeys(line for line in lines if line))


def _remember(session: dict[str, Any], intent_name: str, text: str, explanation: list[str]) -> dict[str, Any]:
    session["last_intent"] = intent_name
    session["last_answer"] = text
    session["last_explanation"] = explanation
    session.pop("pending_intent", None)
    session.pop("pending_slots", None)
    return {"answer": text, "intent": intent_name, "explanation": explanation}


def _clear_pending(session: dict[str, Any]) -> None:
    session.pop("pending_intent", None)
    session.pop("pending_slots", None)


def _respond(session: dict[str, Any], intent_name: str, text: str, explanation: list[str]) -> dict[str, Any]:
    explanation = _dedupe(explanation)
    return _remember(session, intent_name, text, explanation)


def _run_backward(session: dict[str, Any], query: tuple) -> dict[str, Any]:
    """Run backward chaining and remember the query for the proof buttons."""
    session["last_query"] = query
    return backward_chain(query, FACTS, RULES)


def _facilities_in_category(category: str | None, session: dict[str, Any]) -> tuple[list[str], dict[str, Any]]:
    if category:
        predicate = CATEGORY_PREDICATES.get(category)
        if not predicate:
            return [], {"proved": False, "solutions": [], "query": None}
        result = _run_backward(session, (predicate, "?f"))
    else:
        result = _run_backward(session, ("facility", "?f"))
    names = [solution["result"][1] for solution in result["solutions"]]
    return names, result


def _available_proofs(names: list[str], session: dict[str, Any]) -> tuple[list[str], list[str]]:
    available: list[str] = []
    explanation: list[str] = []
    for name in names:
        result = _run_backward(session, ("is_available", name))
        if result["proved"]:
            available.append(name)
            explanation.extend(_explanation_from_result(result))
    return available, explanation


def _facility_summary(facility: str, session: dict[str, Any]) -> tuple[str, list[str]]:
    explanation: list[str] = []
    category = _fact_value("category", facility)
    location_result = _run_backward(session, ("location", facility, "?b", "?r"))
    pieces: list[str] = []
    if category:
        category_result = _run_backward(session, ("category", facility, category))
        explanation.extend(_explanation_from_result(category_result))
    if location_result["proved"]:
        building = location_result["solutions"][0]["result"][2]
        room = location_result["solutions"][0]["result"][3]
        explanation.extend(_explanation_from_result(location_result))
    else:
        building = room = None
    category_label = CATEGORY_LABELS.get(str(category), "facility")
    if building and room:
        sentence = f"{facility} is a {category_label} located in building {building}, room {room}."
    else:
        sentence = f"{facility} is a {category_label}."

    capacity_result = _run_backward(session, ("capacity", facility, "?n"))
    if capacity_result["proved"]:
        capacity = capacity_result["solutions"][0]["result"][2]
        sentence += f" Capacity: {capacity} seats."
        explanation.extend(_explanation_from_result(capacity_result))

    equipment_result = _run_backward(session, ("has_equipment", facility, "?e"))
    if equipment_result["proved"]:
        equipment = [
            _equipment_label(str(solution["result"][2]))
            for solution in equipment_result["solutions"]
        ]
        sentence += f" Equipment: {', '.join(equipment)}."
        explanation.extend(_explanation_from_result(equipment_result))

    availability_result = _run_backward(session, ("is_available", facility))
    if availability_result["proved"]:
        sentence += " Status: available."
        explanation.extend(_explanation_from_result(availability_result))
    else:
        status = _fact_value("facility_status", facility)
        if status:
            sentence += f" Status: {status}."
            explanation.append(
                f"Fact facility_status({facility}, {status}) (source: {FACT_SOURCES.get(('facility_status', facility, status), 'knowledge base')})."
            )

    usage_note = _fact_value("usage_note", facility)
    if usage_note:
        note_text = str(usage_note).replace("_", " ")
        sentence += f" Usage note: {note_text}."
        fact = ("usage_note", facility, usage_note)
        explanation.append(f"Fact {format_term(fact)} (source: {FACT_SOURCES.get(fact, 'knowledge base')}).")
    pieces.append(sentence)
    return " ".join(pieces), explanation


def _handle_facility_list(session: dict[str, Any], slots: dict[str, str]) -> dict[str, Any]:
    category = slots.get("category")
    status = slots.get("status")
    names, category_result = _facilities_in_category(category, session)
    label = PLURAL_LABELS.get(str(category), "facilities") if category else "facilities"
    if category and len(names) > 10:
        explanation = [
            f"Rule {CATEGORY_RULES.get(category, '')} proves {CATEGORY_PREDICATES.get(category, '')}(X) "
            f"for all {len(names)} verified {label} using their category facts."
        ]
    else:
        explanation = _explanation_from_result(category_result)

    if category and not names:
        text = (
            f"I have no verified facts about any {label}, so I cannot list them. "
            f"The verified knowledge base currently covers {len(FACILITY_NAMES)} facilities ({_coverage_summary()})."
        )
        explanation = [
            f"No fact or rule proves that a verified {CATEGORY_LABELS.get(category, category)} exists in the knowledge base."
        ]
        return _respond(session, "facility_list", text, explanation)

    if status == "available":
        if not category:
            explanation = []
        if len(names) > 10:
            available = [name for name in names if _fact_value("facility_status", name) == "available"]
            availability_explanation = [
                f"Rule R7 proves is_available(X) for all {len(available)} facilities marked available in the knowledge base."
            ]
        else:
            available, availability_explanation = _available_proofs(names, session)
        explanation = explanation + availability_explanation
        if available:
            text = f"Available {label} ({len(available)}): {', '.join(available)}."
        else:
            text = f"No verified {label} is currently marked available."
        return _respond(session, "facility_list", text, explanation)

    if status:
        filtered = [name for name in names if _fact_value("facility_status", name) == status]
        explanation = list(explanation)
        for name in filtered:
            fact = ("facility_status", name, status)
            if fact in FACTS_SET:
                explanation.append(
                    f"Fact facility_status({name}, {status}) (source: {FACT_SOURCES.get(fact, 'knowledge base')})."
                )
        if filtered:
            text = f"{status.capitalize()} {label} ({len(filtered)}): {', '.join(filtered)}."
        else:
            text = f"No verified {label} is marked {status}."
        return _respond(session, "facility_list", text, explanation)

    if names:
        text = f"Verified {label} ({len(names)}): {', '.join(names)}."
    else:
        text = f"I have no verified {label} in the knowledge base."
    return _respond(session, "facility_list", text, explanation)


def _handle_availability(session: dict[str, Any], slots: dict[str, str]) -> dict[str, Any]:
    reference = slots.get("facility_id")
    facility = _resolve_facility(reference)
    if not facility:
        text = _facility_missing_text(reference or "that facility")
        explanation = [f"No fact in the knowledge base matches facility({reference})."]
        return _respond(session, "availability", text, explanation)

    result = _run_backward(session, ("is_available", facility))
    if result["proved"]:
        text = f"{facility} is currently marked available."
        return _respond(session, "availability", text, _explanation_from_result(result))

    status = _fact_value("facility_status", facility)
    if status:
        fact = ("facility_status", facility, status)
        text = f"{facility} is marked {status}, so it is not available."
        explanation = [
            f"Fact {format_term(fact)} (source: {FACT_SOURCES.get(fact, 'knowledge base')}).",
            f"Rule R7 requires facility_status({facility}, available), so is_available({facility}) is not proved.",
        ]
    else:
        text = f"No verified availability status is recorded for {facility}."
        explanation = [f"No fact facility_status({facility}, available) is in the knowledge base."]
    return _respond(session, "availability", text, explanation)


def _handle_capacity(session: dict[str, Any], slots: dict[str, str]) -> dict[str, Any]:
    reference = slots.get("facility_id")
    category = slots.get("category")
    if reference:
        facility = _resolve_facility(reference)
        if not facility:
            text = (
                f"I have no verified facility record for '{reference}', so I cannot give its seating capacity. "
                f"The verified knowledge base currently covers {len(FACILITY_NAMES)} facilities ({_coverage_summary()})."
            )
            explanation = [f"No fact in the knowledge base matches facility({reference})."]
            return _respond(session, "capacity", text, explanation)
        result = _run_backward(session, ("capacity", facility, "?n"))
        if result["proved"]:
            seats = result["solutions"][0]["result"][2]
            text = f"{facility} has {seats} seats."
            return _respond(session, "capacity", text, _explanation_from_result(result))
        text = f"I have no verified seating capacity recorded for {facility}."
        explanation = [f"No fact capacity({facility}, ...) is in the knowledge base."]
        return _respond(session, "capacity", text, explanation)

    names, category_result = _facilities_in_category(category, session)
    label = PLURAL_LABELS.get(str(category), "facilities") if category else "facilities"
    if category and not names:
        text = (
            f"I have no verified facts about any {label}, so I cannot provide a capacity. "
            f"The verified knowledge base currently covers {len(FACILITY_NAMES)} facilities ({_coverage_summary()})."
        )
        explanation = [
            f"No fact or rule proves that a verified {CATEGORY_LABELS.get(category, category)} exists in the knowledge base."
        ]
        return _respond(session, "capacity", text, explanation)

    explanation = _explanation_from_result(category_result)
    entries: list[str] = []
    for name in names:
        capacity_result = _run_backward(session, ("capacity", name, "?n"))
        if capacity_result["proved"]:
            seats = capacity_result["solutions"][0]["result"][2]
            entries.append(f"{name}: {seats} seats")
            explanation.extend(_explanation_from_result(capacity_result))
    if entries:
        text = f"Verified capacity for {label}: " + "; ".join(entries) + "."
    else:
        text = f"I have no verified seating capacity recorded for any {label}."
    return _respond(session, "capacity", text, explanation)


def _handle_details(session: dict[str, Any], slots: dict[str, str]) -> dict[str, Any]:
    reference = slots.get("facility_id")
    category = slots.get("category")
    topic = slots.get("topic", "general")

    if reference:
        facility = _resolve_facility(reference)
        if not facility:
            text = _facility_missing_text(reference)
            explanation = [f"No fact in the knowledge base matches facility({reference})."]
            return _respond(session, "facility_details", text, explanation)

        if topic == "location":
            result = _run_backward(session, ("location", facility, "?b", "?r"))
            if result["proved"]:
                building = result["solutions"][0]["result"][2]
                room = result["solutions"][0]["result"][3]
                text = f"{facility} is in building {building}, room {room}."
                return _respond(session, "facility_details", text, _explanation_from_result(result))
            text = f"I have no verified location recorded for {facility}."
            return _respond(session, "facility_details", text, _failed_proof_explanation(("location", facility, "?b", "?r")))

        if topic == "equipment":
            requested = slots.get("requested_equipment")
            if requested:
                result = _run_backward(session, ("has_equipment", facility, requested))
                label = _equipment_label(requested)
                if result["proved"]:
                    text = f"Yes. {facility} has this equipment: {label}."
                    return _respond(session, "facility_details", text, _explanation_from_result(result))
                all_result = _run_backward(session, ("has_equipment", facility, "?e"))
                recorded = [
                    _equipment_label(str(solution["result"][2]))
                    for solution in all_result["solutions"]
                ]
                text = f"No verified equipment fact lists {label} for {facility}."
                if recorded:
                    text += f" Its recorded equipment: {', '.join(recorded)}."
                explanation = [f"No fact has_equipment({facility}, {requested}) is in the knowledge base."]
                explanation.extend(_explanation_from_result(all_result))
                return _respond(session, "facility_details", text, explanation)
            result = _run_backward(session, ("has_equipment", facility, "?e"))
            if result["proved"]:
                equipment = [
                    _equipment_label(str(solution["result"][2]))
                    for solution in result["solutions"]
                ]
                text = f"Recorded equipment for {facility}: {', '.join(equipment)}."
                return _respond(session, "facility_details", text, _explanation_from_result(result))
            text = f"No equipment is recorded for {facility} in the verified knowledge base."
            return _respond(session, "facility_details", text, [
                f"No fact has_equipment({facility}, ...) is in the knowledge base."
            ])

        text, explanation = _facility_summary(facility, session)
        return _respond(session, "facility_details", text, explanation)

    # Category-level details
    names, category_result = _facilities_in_category(category, session)
    label = PLURAL_LABELS.get(str(category), "facilities") if category else "facilities"
    if category and not names:
        text = (
            f"I have no verified facts about any {label}, so I cannot answer that without guessing. "
            f"The verified knowledge base currently covers {len(FACILITY_NAMES)} facilities ({_coverage_summary()})."
        )
        explanation = [
            f"No fact or rule proves that a verified {CATEGORY_LABELS.get(category, category)} exists in the knowledge base."
        ]
        return _respond(session, "facility_details", text, explanation)

    if topic == "location":
        entries: list[str] = []
        explanation = _explanation_from_result(category_result)
        for name in names:
            result = _run_backward(session, ("location", name, "?b", "?r"))
            if result["proved"]:
                building = result["solutions"][0]["result"][2]
                room = result["solutions"][0]["result"][3]
                entries.append(f"{name}: building {building}, room {room}")
                explanation.extend(_explanation_from_result(result))
        text = f"Location of verified {label}: " + "; ".join(entries) + "."
        return _respond(session, "facility_details", text, explanation)

    if topic == "equipment":
        entries = []
        explanation = _explanation_from_result(category_result)
        for name in names:
            result = _run_backward(session, ("has_equipment", name, "?e"))
            equipment = [_equipment_label(str(solution["result"][2])) for solution in result["solutions"]]
            entries.append(f"{name}: {', '.join(equipment) if equipment else 'none recorded'}")
            explanation.extend(_explanation_from_result(result))
        text = f"Equipment for verified {label}: " + "; ".join(entries) + "."
        return _respond(session, "facility_details", text, explanation)

    summaries: list[str] = []
    explanation = []
    for name in names:
        summary, summary_explanation = _facility_summary(name, session)
        summaries.append(summary)
        explanation.extend(summary_explanation)
    text = " ".join(summaries) if summaries else f"I have no verified {label} in the knowledge base."
    return _respond(session, "facility_details", text, explanation)


def _handle_suitability(session: dict[str, Any], slots: dict[str, str]) -> dict[str, Any]:
    purpose = slots.get("purpose", "")
    predicate = PURPOSE_PREDICATES.get(purpose)
    phrase = PURPOSE_PHRASES.get(purpose, "suitable for that purpose")
    if not predicate:
        question = "What should the facility be used for (seminar, lab session, classroom teaching, or meeting)?"
        return _respond(session, "suitability", question, [])

    reference = slots.get("facility_id")
    category = slots.get("category")
    if reference:
        facility = _resolve_facility(reference)
        if not facility:
            text = _facility_missing_text(reference)
            explanation = [f"No fact in the knowledge base matches facility({reference})."]
            return _respond(session, "suitability", text, explanation)
        result = _run_backward(session, (predicate, facility))
        if result["proved"]:
            text = f"Yes. The knowledge base proves that {facility} is {phrase}."
            return _respond(session, "suitability", text, _explanation_from_result(result))
        text = f"No. The knowledge base cannot prove that {facility} is {phrase}."
        return _respond(session, "suitability", text, _failed_proof_explanation((predicate, facility)))

    names, category_result = _facilities_in_category(category, session)
    label = PLURAL_LABELS.get(str(category), "facilities") if category else "facilities"
    if category and not names:
        text = f"I have no verified facts about any {label}, so I cannot check suitability."
        return _respond(session, "suitability", text, [
            f"No fact or rule proves that a verified {CATEGORY_LABELS.get(category, category)} exists in the knowledge base."
        ])

    suitable: list[str] = []
    large_group = len(names) > 10
    explanation = []
    if category and not large_group:
        explanation = _explanation_from_result(category_result)
    elif category:
        explanation = [
            f"Rule {CATEGORY_RULES.get(category, '')} classifies {len(names)} verified {label}."
        ]
    failed: list[str] = []
    for name in names:
        result = _run_backward(session, (predicate, name))
        if result["proved"]:
            suitable.append(name)
            if not large_group:
                explanation.extend(_explanation_from_result(result))
        elif not large_group:
            failed.extend(_failed_proof_explanation((predicate, name)))
    rule_id = PURPOSE_RULES.get(purpose, "?")
    if suitable:
        text = f"Verified {label} that are {phrase} ({len(suitable)}): {', '.join(suitable)}."
        if large_group:
            explanation = [
                f"Rule {rule_id} proves {predicate}(X) for {len(suitable)} of {len(names)} verified {label} using category, equipment and availability facts."
            ]
            if category:
                explanation.insert(0, f"Rule {CATEGORY_RULES.get(category, '')} classifies {len(names)} verified {label}.")
    else:
        text = f"No verified {label} is proved to be {phrase}."
        if large_group:
            explanation = [
                f"Rule {rule_id} could not prove {predicate}(X) for any of the {len(names)} verified {label}."
            ]
        else:
            explanation = failed
    return _respond(session, "suitability", text, explanation)


def _handle_fits(session: dict[str, Any], slots: dict[str, str]) -> dict[str, Any]:
    try:
        people = int(slots.get("people", ""))
    except ValueError:
        return _respond(session, "fits", "How many people should the facility hold?", [])

    reference = slots.get("facility_id")
    category = slots.get("category")
    if reference:
        facility = _resolve_facility(reference)
        if not facility:
            text = _facility_missing_text(reference)
            explanation = [f"No fact in the knowledge base matches facility({reference})."]
            return _respond(session, "fits", text, explanation)
        result = _run_backward(session, ("fits", facility, people))
        capacity = _fact_value("capacity", facility)
        if result["proved"]:
            text = f"Yes. {facility} has a verified capacity of {capacity} seats, so it fits {people} people."
            return _respond(session, "fits", text, _explanation_from_result(result))
        if capacity is not None:
            fact = ("capacity", facility, capacity)
            text = f"No. {facility} has a verified capacity of {capacity} seats, so it does not fit {people} people."
            explanation = _failed_proof_explanation(("fits", facility, people))
            explanation.append(f"Fact {format_term(fact)} (source: {FACT_SOURCES.get(fact, 'knowledge base')}).")
            explanation.append(f"Rule R16 requires capacity >= {people}; {capacity} >= {people} is false.")
        else:
            text = f"No verified capacity is recorded for {facility}, so I cannot prove it fits {people} people."
            explanation = [f"No fact capacity({facility}, ...) is in the knowledge base."]
        return _respond(session, "fits", text, explanation)

    names, category_result = _facilities_in_category(category, session)
    label = PLURAL_LABELS.get(str(category), "facilities") if category else "facilities"
    if category and not names:
        text = f"I have no verified facts about any {label}, so I cannot check capacity."
        return _respond(session, "fits", text, [
            f"No fact or rule proves that a verified {CATEGORY_LABELS.get(category, category)} exists in the knowledge base."
        ])
    fitting: list[str] = []
    large_group = len(names) > 10
    explanation = []
    if category and not large_group:
        explanation = _explanation_from_result(category_result)
    elif category:
        explanation = [
            f"Rule {CATEGORY_RULES.get(category, '')} classifies {len(names)} verified {label}."
        ]
    failed: list[str] = []
    for name in names:
        result = _run_backward(session, ("fits", name, people))
        if result["proved"]:
            fitting.append(name)
            if not large_group:
                explanation.extend(_explanation_from_result(result))
        elif not large_group:
            failed.extend(_failed_proof_explanation(("fits", name, people)))
    if fitting:
        text = f"Verified {label} that fit {people} people ({len(fitting)}): {', '.join(fitting)}."
        if large_group:
            explanation = [
                f"Rule R16 proves fits(X, {people}) for {len(fitting)} of {len(names)} verified {label} "
                "using their capacity facts and the ge comparison."
            ]
            if category:
                explanation.insert(0, f"Rule {CATEGORY_RULES.get(category, '')} classifies {len(names)} verified {label}.")
    else:
        text = f"No verified {label} is proved to fit {people} people."
        if large_group:
            explanation = [
                f"Rule R16 could not prove fits(X, {people}) for any of the {len(names)} verified {label}."
            ]
        else:
            explanation = failed
    return _respond(session, "fits", text, explanation)


def _handle_booking_procedure(session: dict[str, Any], slots: dict[str, str]) -> dict[str, Any]:
    explanation = _explanation_from_result(
        _run_backward(session, ("booking_confirmation_needs", "admin_approval"))
    )
    reference = slots.get("facility_id")
    if reference:
        facility = _resolve_facility(reference)
        if facility:
            bookable_result = _run_backward(session, ("bookable", facility))
            if bookable_result["proved"]:
                text = f"{facility} is currently marked available and can receive a booking request. " + BOOKING_STEPS
                explanation.extend(_explanation_from_result(bookable_result))
            else:
                text = (
                    f"I cannot prove that {facility} is currently available, so check its status before requesting it. "
                    + BOOKING_STEPS
                )
                explanation.extend(_failed_proof_explanation(("bookable", facility)))
        else:
            text = f"I have no verified facility record for '{reference}'. " + BOOKING_STEPS
            explanation.append(f"No fact in the knowledge base matches facility({reference}).")
    else:
        text = BOOKING_STEPS
    return _respond(session, "booking_procedure", text, explanation)


def _handle_booking_status(session: dict[str, Any]) -> dict[str, Any]:
    result = _run_backward(session, ("pending_booking_confirmed", "no"))
    text = (
        "No. A pending booking is not confirmed; it remains pending until an administrator approves it. "
        "An approved booking is confirmed under the policy, but this offline Phase 2 assistant cannot read live "
        "booking records, so check the booking page for your current booking status."
    )
    return _respond(session, "booking_status", text, _explanation_from_result(result))


def _format_proof_tree_lines(node: dict[str, Any] | None, indent: int = 0) -> list[str]:
    if not node:
        return ["  " * indent + "(no proof)"]
    pad = "  " * indent
    kind = node.get("type")
    if kind == "fact":
        fact = node.get("fact")
        substitution = node.get("substitution") or {}
        suffix = f" {format_substitution(substitution)}" if substitution else ""
        return [f"{pad}FACT {format_term(fact)}{suffix}"]
    if kind == "builtin":
        verdict = "true" if node.get("passed") else "false"
        return [f"{pad}CHECK {format_term(node.get('goal'))} -> {verdict}"]
    lines = [
        f"{pad}RULE {node.get('rule')} proves {format_term(node.get('goal'))} "
        f"{format_substitution(node.get('substitution') or {})}"
    ]
    for child in node.get("children", []):
        lines.extend(_format_proof_tree_lines(child, indent + 1))
    return lines


def _handle_chain_demo(session: dict[str, Any], mode: str) -> dict[str, Any]:
    query = session.get("last_query")
    if not query:
        return _respond(
            session,
            f"proof_{mode}",
            "Ask a facility question first, then click this proof button. "
            "For example: Is Seminar Hall-03 suitable for a seminar?",
            [],
        )

    if mode == "forward":
        result = forward_chain(FACTS, RULES, query)
        lines = [
            f"Forward chaining for {format_term(query)}",
            f"Proved: {'Yes' if result['proved'] else 'No'}",
            f"Derived {len(result['steps'])} new facts in {len(result['rounds'])} rounds.",
        ]
        if result["solutions"]:
            lines.append("Matching solution(s):")
            for solution in result["solutions"][:5]:
                lines.append(
                    f"  {format_term(solution['result'])} "
                    f"{format_substitution(solution['substitution'])}"
                )
        matching = [step for step in result["steps"] if unify(query, step["derived"]) is not None]
        if matching:
            lines.append("Relevant derivation steps:")
            for step in matching[:8]:
                lines.append(
                    f"  Level {step['level']} | {step['rule']} | "
                    f"{format_term(step['derived'])} | "
                    f"{format_substitution(step['substitution'])}"
                )
            if len(matching) > 8:
                lines.append(f"  ... {len(matching) - 8} more matching steps")
        elif result["proved"]:
            lines.append("The query matched the initial facts; no new derivation step was needed.")
        else:
            lines.append("No derived fact matched this query, so forward chaining did not prove it.")
        return _respond(session, "proof_forward", "\n".join(lines), [])

    if mode == "contradiction":
        result = resolution_refute(query, FACTS, RULES)
        lines = [
            f"Proof by contradiction (resolution refutation) for {format_term(query)}",
            f"Proved: {'Yes' if result['proved'] else 'No'}",
        ]
        if result["proved"]:
            lines.append(f"Negated query clause (CNF): NOT {format_term(query)}")
            if result["bindings"]:
                lines.append(f"Answer substitution: {format_substitution(result['bindings'])}")
            lines.append("Resolution steps:")
            for step in result["steps"]:
                lines.append(
                    f"  Step {step['step']}: {step['from_label']} resolved with {step['kb_source']} "
                    f"[{step['kb_clause']}] on {step['on_parent']} and {step['on_kb']} "
                    f"with MGU {step['mgu']} -> {step['result_label']}: {step['result_clause']}"
                )
            lines.append(
                "Contradiction: the empty clause was derived, so the negated query is false "
                "and the original query is proved."
            )
        else:
            if result.get("limit_reached"):
                lines.append("Search stopped at the step limit before a refutation was found.")
            elif result.get("completed"):
                lines.append(
                    "No empty clause could be derived, so the negated query is consistent "
                    "with the knowledge base and the query is not proved."
                )
            lines.append(
                f"Clauses considered: {result['clause_count']}; resolutions attempted: {result['resolutions']}."
            )
        return _respond(session, "proof_contradiction", "\n".join(lines), [])

    result = backward_chain(query, FACTS, RULES)
    lines = [
        f"Backward chaining for {format_term(query)}",
        f"Proved: {'Yes' if result['proved'] else 'No'}",
    ]
    if result.get("proof"):
        lines.append("Proof tree:")
        lines.extend(_format_proof_tree_lines(result["proof"]))
    else:
        lines.append("No proof found.")
        lines.extend(_failed_proof_explanation(query))
    return _respond(session, "proof_backward", "\n".join(lines), [])


def _handle_why(session: dict[str, Any]) -> dict[str, Any]:
    previous_answer = session.get("last_answer")
    previous_explanation = session.get("last_explanation") or []
    _clear_pending(session)
    if not previous_explanation:
        text = "I have no earlier rule-based answer to explain. Ask a campus facilities question first, then ask 'Why?'."
        return {"answer": text, "intent": "why", "explanation": []}
    proof_lines = "\n".join(f"- {line}" for line in previous_explanation)
    text = "My previous answer was derived using these facts and rules:\n" + proof_lines
    if previous_answer:
        text += f"\n(Previous answer: {previous_answer})"
    return {"answer": text, "intent": "why", "explanation": []}


def answer(message: str, session: dict) -> dict:
    command = " ".join(message.strip().lower().split())
    if command in {"__forward__", "show forward chaining", "forward chaining", "forward chain"}:
        return _handle_chain_demo(session, "forward")
    if command in {"__backward__", "show backward chaining", "backward chaining", "backward chain"}:
        return _handle_chain_demo(session, "backward")
    if command in {
        "__contradiction__",
        "show proof by contradiction",
        "proof by contradiction",
        "prove by contradiction",
        "resolution refutation",
        "show resolution proof",
    }:
        return _handle_chain_demo(session, "contradiction")

    previous_intent = session.get("pending_intent") or session.get("last_intent")
    intent: Intent = recognize_intent(message, previous_intent)

    if intent.name == "empty":
        return {"answer": intent.follow_up_question, "intent": intent.name, "explanation": []}
    if intent.name == "why":
        return _handle_why(session)
    if intent.name == "greeting":
        _clear_pending(session)
        return _respond(session, intent.name, "Hello! " + HELP, [])
    if intent.name == "out_of_scope":
        _clear_pending(session)
        return _respond(
            session,
            intent.name,
            "I can help only with campus facilities and bookings. " + HELP,
            ["The question did not match any supported facility or booking intent, so no knowledge-base claim was made."],
        )

    slots = dict(intent.slots)
    if session.get("pending_intent") == intent.name:
        merged = dict(session.get("pending_slots") or {})
        merged.update(slots)
        slots = merged
        _clear_pending(session)

    if intent.needs_follow_up:
        question = intent.follow_up_question or "Could you provide more detail?"
        session["pending_intent"] = intent.name
        session["pending_slots"] = dict(slots)
        session["last_intent"] = intent.name
        session["last_answer"] = question
        session["last_explanation"] = [
            "Your question was missing a required facility/category or detail, so I asked for it before consulting the knowledge base."
        ]
        return {"answer": question, "intent": intent.name, "explanation": []}

    _clear_pending(session)
    if intent.name == "facility_list":
        return _handle_facility_list(session, slots)
    if intent.name == "availability":
        return _handle_availability(session, slots)
    if intent.name == "capacity":
        return _handle_capacity(session, slots)
    if intent.name == "facility_details":
        return _handle_details(session, slots)
    if intent.name == "suitability":
        return _handle_suitability(session, slots)
    if intent.name == "fits":
        return _handle_fits(session, slots)
    if intent.name == "booking_procedure":
        return _handle_booking_procedure(session, slots)
    if intent.name == "booking_status":
        return _handle_booking_status(session)

    _clear_pending(session)
    return _respond(
        session,
        "out_of_scope",
        "I can help only with campus facilities and bookings. " + HELP,
        ["No supported intent matched the question."],
    )
