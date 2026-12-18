"""Run sample Phase 2 queries from the terminal.

Usage (from the phase2 folder):
    python test_queries.py
    python test_queries.py --proofs
"""
from __future__ import annotations

import sys

from dialogue import answer
from inference_engine import (
    backward_chain,
    format_substitution,
    format_term,
    forward_chain,
    resolution_refute,
)
from knowledge_base import FACTS, RULES

SAMPLE_QUERIES = [
    ("How many seats does Classroom-01 have?", "Simple verified fact"),
    ("Where is Seminar Hall-01?", "Rule-based location proof"),
    ("Is Seminar Hall-01 suitable for a seminar?", "Chained rules proof"),
    ("Why did you say that?", "Explanation of the previous answer"),
    ("Which labs are available?", "List query using rules"),
    ("Show the free laboratories", "Same question worded differently"),
    ("Can Seminar Hall-01 hold 60 people?", "NO proof using capacity comparison"),
    ("How do I request a room?", "Booking procedure"),
    ("How many seats does Classroom-61 have?", "Missing verified information"),
    ("Write my programming assignment", "Out-of-domain refusal"),
]

FOLLOW_UP_DEMO = [
    "How many seats does it have?",
    "Classroom-01",
]


def run_sample_queries() -> None:
    session: dict = {}
    print(f"Knowledge base: {len(FACTS)} facts, {len(RULES)} rules\n")
    for number, (query, note) in enumerate(SAMPLE_QUERIES, start=1):
        result = answer(query, session)
        print(f"{number}. {query}  [{note}]")
        print(f"   Intent: {result.get('intent')}")
        print(f"   Answer: {result.get('answer')}")
        for line in result.get("explanation", []):
            print(f"   Why: {line}")
        print()


def run_follow_up_demo() -> None:
    print("Follow-up demo (missing facility, then user supplies it):")
    session: dict = {}
    for query in FOLLOW_UP_DEMO:
        result = answer(query, session)
        print(f"   User: {query}")
        print(f"   Bot ({result.get('intent')}): {result.get('answer')}")
    print()


def show_proofs() -> None:
    yes_query = ("seminar_suitable", "Seminar Hall-01")
    forward_result = forward_chain(FACTS, RULES, yes_query)
    print(f"Forward chaining for {format_term(yes_query)} -> proved={forward_result['proved']}")
    for step in forward_result["steps"]:
        print(
            f"  Level {step['level']} | {step['rule']} | {format_term(step['derived'])} "
            f"| substitution {format_substitution(step['substitution'])}"
        )

    backward_result = backward_chain(yes_query, FACTS, RULES)
    print(f"\nBackward chaining for {format_term(yes_query)} -> proved={backward_result['proved']}")
    print_proof_tree(backward_result.get("proof"))

    no_query = ("fits", "Seminar Hall-01", 60)
    no_result = backward_chain(no_query, FACTS, RULES)
    print(f"\nNO query {format_term(no_query)} -> proved={no_result['proved']}")

    print("\n=== Proof by contradiction (resolution refutation) ===")
    for query in [yes_query, ("location", "Seminar Hall-01", "?b", "?r"), no_query]:
        proof = resolution_refute(query, FACTS, RULES)
        print(
            f"\nQuery {format_term(query)} -> proved={proof['proved']} "
            f"(clauses={proof['clause_count']}, resolutions={proof['resolutions']})"
        )
        if proof["bindings"]:
            print(f"Answer substitution: {format_substitution(proof['bindings'])}")
        if proof["proved"]:
            print(f"Initial clause (negated query): NOT {format_term(query)}")
            for step in proof["steps"]:
                print(
                    f"  Step {step['step']}: {step['from_label']} resolved with {step['kb_source']} "
                    f"[{step['kb_clause']}] on {step['on_parent']} / {step['on_kb']} "
                    f"MGU {step['mgu']} -> {step['result_label']}: {step['result_clause']}"
                )
        else:
            print("  No empty clause derived; negated query is consistent, so query is not proved.")


def print_proof_tree(node: dict | None, indent: int = 0) -> None:
    pad = "  " * indent
    if not node:
        print(pad + "(no proof)")
        return
    if node["type"] == "fact":
        print(pad + f"FACT {format_term(node['fact'])} {format_substitution(node.get('substitution', {}))}")
    elif node["type"] == "builtin":
        print(pad + f"CHECK {format_term(node['goal'])} -> {node['passed']}")
    else:
        print(
            pad
            + f"RULE {node['rule']} proves {format_term(node['goal'])} "
            + format_substitution(node.get("substitution", {}))
        )
        for child in node.get("children", []):
            print_proof_tree(child, indent + 1)


if __name__ == "__main__":
    run_sample_queries()
    run_follow_up_demo()
    if "--proofs" in sys.argv:
        show_proofs()
