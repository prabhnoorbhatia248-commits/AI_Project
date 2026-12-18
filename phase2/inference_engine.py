# First-order logic inference engine for Phase 2.
# Facts and goals are tuples: ('predicate', arg1, arg2, ...).
# Variables are strings beginning with '?', e.g. '?facility'.
# Rules are (head, body, rule_id, explanation), where head is a goal tuple
# and body is a list of goal tuples. Comparison predicates are built in:
# eq, ne, ge, gt, le, lt.
from __future__ import annotations

from collections import deque
from typing import Any, Iterable

BUILTINS = {"eq", "ne", "ge", "gt", "le", "lt"}


def is_variable(term: Any) -> bool:
    return isinstance(term, str) and term.startswith("?")


def apply_substitution(term: Any, substitution: dict[str, Any]) -> Any:
    """Return term with all bound variables replaced recursively."""
    if is_variable(term):
        if term in substitution:
            value = substitution[term]
            if value == term:
                return value
            return apply_substitution(value, substitution)
        return term
    if isinstance(term, tuple):
        return tuple(apply_substitution(part, substitution) for part in term)
    if isinstance(term, list):
        return [apply_substitution(part, substitution) for part in term]
    return term


def _occurs(variable: str, term: Any, substitution: dict[str, Any]) -> bool:
    if is_variable(term) and term in substitution:
        term = substitution[term]
    if term == variable:
        return True
    if isinstance(term, tuple):
        return any(_occurs(variable, part, substitution) for part in term)
    if isinstance(term, list):
        return any(_occurs(variable, part, substitution) for part in term)
    return False


def _unify(pattern: Any, datum: Any, substitution: dict[str, Any]) -> dict[str, Any] | None:
    if is_variable(pattern):
        return _bind(pattern, datum, substitution)
    if is_variable(datum):
        return _bind(datum, pattern, substitution)
    if isinstance(pattern, tuple) and isinstance(datum, tuple):
        if len(pattern) != len(datum):
            return None
        current = substitution
        for pattern_part, datum_part in zip(pattern, datum):
            current = _unify(pattern_part, datum_part, current)
            if current is None:
                return None
        return current
    if isinstance(pattern, list) and isinstance(datum, list):
        if len(pattern) != len(datum):
            return None
        current = substitution
        for pattern_part, datum_part in zip(pattern, datum):
            current = _unify(pattern_part, datum_part, current)
            if current is None:
                return None
        return current
    if type(pattern) is bool or type(datum) is bool:
        return substitution if pattern is datum else None
    return substitution if pattern == datum else None


def _bind(variable: str, term: Any, substitution: dict[str, Any]) -> dict[str, Any] | None:
    if variable in substitution:
        return _unify(substitution[variable], term, substitution)
    if is_variable(term) and term in substitution:
        return _unify(variable, substitution[term], substitution)
    if _occurs(variable, term, substitution):
        return None
    updated = dict(substitution)
    updated[variable] = term
    return updated


def unify(pattern: Any, datum: Any, substitution: dict[str, Any] | None = None):
    """First-order unification.

    Returns a new substitution dictionary (bindings) on success, or None when
    the two terms cannot be made equal. Uses an occurs check to avoid cycles.
    Examples:
        unify(('capacity', '?f', '?n'), ('capacity', 'Classroom-01', 60))
        -> {'?f': 'Classroom-01', '?n': 60}
    """
    return _unify(pattern, datum, dict(substitution) if substitution else {})


def _variables(term: Any) -> set[str]:
    if is_variable(term):
        return {term}
    if isinstance(term, (tuple, list)):
        found: set[str] = set()
        for part in term:
            found |= _variables(part)
        return found
    return set()


def _ground(term: Any) -> bool:
    return not _variables(term)


def _builtin_holds(goal: tuple, substitution: dict[str, Any]) -> bool:
    if not goal or goal[0] not in BUILTINS:
        return False
    args = [apply_substitution(arg, substitution) for arg in goal[1:]]
    if any(is_variable(arg) for arg in args):
        return False
    if len(args) != 2:
        return False
    left, right = args
    predicate = goal[0]
    try:
        if predicate == "eq":
            return left == right
        if predicate == "ne":
            return left != right
        if predicate == "ge":
            return left >= right
        if predicate == "gt":
            return left > right
        if predicate == "le":
            return left <= right
        if predicate == "lt":
            return left < right
    except TypeError:
        return False
    return False


def _rename(term: Any, suffix: str) -> Any:
    if is_variable(term):
        return f"{term}__{suffix}"
    if isinstance(term, tuple):
        return tuple(_rename(part, suffix) for part in term)
    if isinstance(term, list):
        return [_rename(part, suffix) for part in term]
    return term


def _strip_suffix(variable: str) -> str:
    if "__" in variable:
        return variable.split("__", 1)[0]
    return variable


def _solve_body(body: list[tuple], facts: list[tuple], substitution: dict[str, Any], index: int = 0):
    """Yield substitutions that satisfy every goal in body for forward chaining."""
    if index >= len(body):
        yield substitution
        return
    goal = body[index]
    if isinstance(goal, tuple) and goal and goal[0] in BUILTINS:
        if _builtin_holds(goal, substitution):
            yield from _solve_body(body, facts, substitution, index + 1)
        return
    for fact in facts:
        extended = unify(goal, fact, substitution)
        if extended is not None:
            yield from _solve_body(body, facts, extended, index + 1)


def _canonical(term: Any) -> Any:
    if isinstance(term, tuple):
        return tuple(_canonical(part) for part in term)
    if isinstance(term, list):
        return tuple(_canonical(part) for part in term)
    return term


def _proof_signature(node: dict[str, Any]) -> Any:
    kind = node.get("type")
    if kind == "fact":
        return ("fact", _canonical(node.get("fact")))
    if kind == "builtin":
        return ("builtin", _canonical(node.get("goal")), node.get("passed"))
    return (
        "rule",
        node.get("rule"),
        _canonical(node.get("goal")),
        tuple(_proof_signature(child) for child in node.get("children", [])),
    )


def format_term(term: Any) -> str:
    if isinstance(term, tuple):
        if not term:
            return "()"
        return f"{term[0]}({', '.join(format_term(part) for part in term[1:])})"
    if isinstance(term, str) and term.startswith("?"):
        return term
    return str(term)


def format_substitution(substitution: dict[str, Any]) -> str:
    if not substitution:
        return "{}"
    return "{" + ", ".join(f"{variable}/{format_term(value)}" for variable, value in substitution.items()) + "}"


def forward_chain(facts: list[tuple], rules: list[tuple], query: tuple | None = None):
    """Forward chaining from known facts.

    Fires every rule whose body matches current knowledge, level by level,
    until no new fact can be derived. Returns:
      - proved: whether query matches any known/derived fact
      - solutions: matching facts with substitutions (for variable queries)
      - steps: proof steps with rule ID, substitution, derived fact and level
      - rounds: steps grouped by round
      - facts: the final closure of facts
    """
    known: list[tuple] = []
    known_set: set[tuple] = set()
    for fact in facts:
        if fact not in known_set:
            known.append(fact)
            known_set.add(fact)

    steps: list[dict[str, Any]] = []
    rounds: list[list[dict[str, Any]]] = []
    level = 0
    while True:
        level += 1
        new_facts: list[tuple] = []
        new_set: set[tuple] = set()
        round_steps: list[dict[str, Any]] = []
        for head, body, rule_id, explanation in rules:
            for substitution in _solve_body(body, known, {}):
                derived = apply_substitution(head, substitution)
                if not _ground(derived):
                    continue
                if derived in known_set or derived in new_set:
                    continue
                rule_vars = _variables(head)
                for goal in body:
                    rule_vars |= _variables(goal)
                display_substitution = {}
                for variable in sorted(rule_vars):
                    value = apply_substitution(variable, substitution)
                    if not is_variable(value):
                        display_substitution[variable] = value
                step = {
                    "level": level,
                    "rule": rule_id,
                    "explanation": explanation,
                    "substitution": display_substitution,
                    "premises": [apply_substitution(goal, substitution) for goal in body],
                    "derived": derived,
                }
                new_facts.append(derived)
                new_set.add(derived)
                round_steps.append(step)
                steps.append(step)
        if not new_facts or level > 100:
            break
        known.extend(new_facts)
        known_set.update(new_facts)
        rounds.append(round_steps)

    solutions: list[dict[str, Any]] = []
    if query is not None:
        query_vars = sorted(_variables(query))
        seen: set[Any] = set()
        for fact in known:
            substitution = unify(query, fact, {})
            if substitution is None:
                continue
            bindings = {variable: apply_substitution(variable, substitution) for variable in query_vars}
            result = apply_substitution(query, substitution)
            signature = (_canonical(result), tuple(sorted((k, _canonical(v)) for k, v in bindings.items())))
            if signature in seen:
                continue
            seen.add(signature)
            solutions.append({"result": result, "substitution": bindings})

    return {
        "proved": bool(solutions) if query is not None else bool(known),
        "query": query,
        "solutions": solutions,
        "bindings": solutions[0]["substitution"] if solutions else {},
        "steps": steps,
        "rounds": rounds,
        "facts": known,
    }


def _prove(
    goal: tuple,
    substitution: dict[str, Any],
    facts: list[tuple],
    rules: list[tuple],
    depth: int,
    ancestors: frozenset,
    counter: list[int],
    max_depth: int,
):
    goal = apply_substitution(goal, substitution)
    if isinstance(goal, tuple) and goal and goal[0] in BUILTINS:
        if _builtin_holds(goal, substitution):
            yield substitution, {"type": "builtin", "goal": goal, "passed": True}
        return

    # Base case: matching a known fact.
    for fact in facts:
        extended = unify(goal, fact, substitution)
        if extended is not None:
            goal_vars = _variables(goal)
            delta = {}
            for variable in sorted(goal_vars):
                if variable in extended:
                    value = apply_substitution(variable, extended)
                    if not is_variable(value):
                        delta[_strip_suffix(variable)] = value
            yield extended, {
                "type": "fact",
                "goal": apply_substitution(goal, extended),
                "fact": fact,
                "substitution": delta,
            }

    if depth >= max_depth:
        return
    goal_key = _canonical(goal)
    if goal_key in ancestors:
        return
    next_ancestors = ancestors | {goal_key}

    # Recursive case: try each rule whose head matches the goal.
    for head, body, rule_id, explanation in rules:
        counter[0] += 1
        suffix = str(counter[0])
        renamed_head = _rename(head, suffix)
        renamed_body = [_rename(part, suffix) for part in body]
        initial = unify(renamed_head, goal, substitution)
        if initial is None:
            continue

        def solve_remaining(index: int, current: dict[str, Any]):
            if index >= len(renamed_body):
                yield current, []
                return
            body_goal = renamed_body[index]
            for next_substitution, node in _prove(
                body_goal,
                current,
                facts,
                rules,
                depth + 1,
                next_ancestors,
                counter,
                max_depth,
            ):
                for final_substitution, rest in solve_remaining(index + 1, next_substitution):
                    yield final_substitution, [node] + rest

        for final_substitution, children in solve_remaining(0, initial):
            rule_variables = _variables(renamed_head)
            for body_goal in renamed_body:
                rule_variables |= _variables(body_goal)
            rule_substitution: dict[str, Any] = {}
            for fresh_variable in sorted(rule_variables):
                value = apply_substitution(fresh_variable, final_substitution)
                if not is_variable(value):
                    rule_substitution[_strip_suffix(fresh_variable)] = value
            yield final_substitution, {
                "type": "rule",
                "rule": rule_id,
                "explanation": explanation,
                "goal": apply_substitution(goal, final_substitution),
                "substitution": rule_substitution,
                "children": children,
            }


def backward_chain(
    query: tuple,
    facts: list[tuple],
    rules: list[tuple],
    depth: int = 0,
    seen: set | None = None,
    max_depth: int = 12,
):
    """Backward chaining: start from query and recursively prove rule bodies.

    Returns a dictionary with:
      - proved: True if at least one proof reaches known facts
      - solutions: all proofs, each with bound query substitution and proof tree
      - bindings: substitution for the first solution
      - proof: proof tree for the first solution, or None for a NO result
    """
    counter = [0]
    ancestors = frozenset(seen or ())
    raw = list(_prove(query, {}, facts, rules, depth, ancestors, counter, max_depth))
    query_variables = sorted(_variables(query))
    solutions: list[dict[str, Any]] = []
    seen_signatures: set[Any] = set()
    for substitution, proof in raw:
        result = apply_substitution(query, substitution)
        bindings = {variable: apply_substitution(variable, substitution) for variable in query_variables}
        if any(is_variable(value) for value in bindings.values()):
            continue
        signature = (_canonical(result), _proof_signature(proof))
        if signature in seen_signatures:
            continue
        seen_signatures.add(signature)
        solutions.append({"result": result, "substitution": bindings, "proof": proof})
    return {
        "proved": bool(solutions),
        "query": query,
        "solutions": solutions,
        "bindings": solutions[0]["substitution"] if solutions else {},
        "proof": solutions[0]["proof"] if solutions else None,
    }


# ---------------------------------------------------------------------------
# Proof by contradiction using first-order resolution refutation.
#
# The definite (Horn) knowledge base is converted to CNF clauses:
#   fact  P(a, b)                  -> { P(a, b) }
#   rule  H :- B1, B2              -> { ~B1 v ~B2 v H }
# The query is negated, and resolution with unification derives the empty
# clause (box), which is a contradiction proving the original query.
# Built-in comparisons (eq, ne, ge, gt, le, lt) are evaluated once their
# arguments become ground during resolution.
# ---------------------------------------------------------------------------


def _shape(term: Any) -> Any:
    """Variable-name independent shape used for canonical clause keys."""
    if is_variable(term):
        return "?"
    if isinstance(term, (tuple, list)):
        return tuple(_shape(part) for part in term)
    return (type(term).__name__, term)


def _clause_key(literals: tuple) -> tuple:
    ordered = sorted(literals, key=lambda lit: (lit[1][0], lit[0], repr(_shape(lit[1]))))
    mapping: dict[str, str] = {}

    def rename(term: Any) -> Any:
        if is_variable(term):
            if term not in mapping:
                mapping[term] = f"?v{len(mapping)}"
            return mapping[term]
        if isinstance(term, (tuple, list)):
            return tuple(rename(part) for part in term)
        return term

    return tuple((sign, rename(atom)) for sign, atom in ordered)


def _display_term(term: Any) -> Any:
    if is_variable(term):
        return _strip_suffix(term)
    if isinstance(term, tuple):
        return tuple(_display_term(part) for part in term)
    if isinstance(term, list):
        return [_display_term(part) for part in term]
    return term


def format_literal(literal: tuple) -> str:
    sign, atom = literal
    text = format_term(_display_term(atom))
    return text if sign else f"NOT {text}"


def format_clause(literals: tuple | list) -> str:
    if not literals:
        return "EMPTY CLAUSE (contradiction)"
    ordered = sorted(literals, key=lambda lit: (lit[1][0], lit[0], repr(_shape(lit[1]))))
    return " OR ".join(format_literal(lit) for lit in ordered)


def _builtin_atom_holds(atom: tuple) -> bool:
    return _builtin_holds(atom, {})


def _simplify_clause_literals(literals: tuple) -> tuple | None:
    """Evaluate ground built-ins. Return None when the clause is satisfied."""
    simplified: list[tuple] = []
    seen: set[tuple] = set()
    for sign, atom in literals:
        if atom and atom[0] in BUILTINS and not _variables(atom):
            holds = _builtin_atom_holds(atom)
            literal_is_true = sign == holds
            if literal_is_true:
                return None  # clause is a tautology/satisfied
            continue  # false literal is removed
        key = (sign, repr(atom))
        if key in seen:
            continue
        seen.add(key)
        simplified.append((sign, atom))
    for sign, atom in simplified:
        if (not sign, repr(atom)) in seen:
            return None  # exact complementary pair is always true
    return tuple(simplified)


def _kb_clauses(facts: list[tuple], rules: list[tuple]) -> list[dict[str, Any]]:
    clauses: list[dict[str, Any]] = []
    for fact in facts:
        clauses.append(
            {
                "source": "Fact",
                "rule_id": None,
                "literals": ((True, tuple(fact)),),
            }
        )
    for head, body, rule_id, explanation in rules:
        literals = [(True, tuple(head))]
        literals.extend((False, tuple(goal)) for goal in body)
        clauses.append(
            {
                "source": f"Rule {rule_id}",
                "rule_id": rule_id,
                "explanation": explanation,
                "literals": tuple(literals),
            }
        )
    return clauses


def resolution_refute(
    query: tuple,
    facts: list[tuple],
    rules: list[tuple],
    max_steps: int = 4000,
    max_clauses: int = 4000,
):
    """Prove a query by contradiction with resolution refutation.

    Returns a dictionary containing:
      - proved / refutation: True when the empty clause is derived
      - bindings: answer substitution for query variables in the refutation
      - steps: linear resolution steps with parent clauses, resolved atoms,
        MGU substitution and the resulting clause
      - clause_count, resolutions, completed / limit_reached
    """
    query = tuple(query)
    kb_clauses = _kb_clauses(facts, rules)
    kb_by_predicate: dict[str, list[dict[str, Any]]] = {}
    for clause in kb_clauses:
        head_predicate = next(atom[0] for sign, atom in clause["literals"] if sign)
        kb_by_predicate.setdefault(head_predicate, []).append(clause)

    initial_literals = ((False, query),)
    initial_bindings = {variable: variable for variable in sorted(_variables(query))}
    clauses: list[dict[str, Any]] = [
        {
            "id": 0,
            "literals": initial_literals,
            "bindings": initial_bindings,
            "parent": None,
            "step": None,
        }
    ]
    seen_keys = {_clause_key(initial_literals)}
    queue: deque[int] = deque([0])
    fresh_counter = [0]
    resolutions = 0
    refuted_id: int | None = None
    limit_reached = False

    while queue and refuted_id is None:
        clause_id = queue.popleft()
        clause = clauses[clause_id]

        # SLD-style selection: resolve the negative literal with the fewest
        # candidate knowledge-base clauses. Built-ins are evaluated by
        # simplification after their variables become ground.
        choice: tuple[tuple, list[dict[str, Any]]] | None = None
        for literal in clause["literals"]:
            sign, atom = literal
            if sign or not atom or atom[0] in BUILTINS:
                continue
            candidates = kb_by_predicate.get(atom[0], [])
            if not candidates:
                continue
            if choice is None or len(candidates) < len(choice[1]):
                choice = (literal, candidates)
        if choice is None:
            continue
        chosen_literal, candidates = choice
        chosen_index = clause["literals"].index(chosen_literal)

        for kb_clause in candidates:
            if resolutions >= max_steps or len(clauses) >= max_clauses:
                limit_reached = True
                break
            fresh_counter[0] += 1
            suffix = f"__r{fresh_counter[0]}"
            kb_literals = [
                (sign, _rename(atom, suffix)) for sign, atom in kb_clause["literals"]
            ]
            positive_index = next(
                index for index, (sign, _atom) in enumerate(kb_literals) if sign
            )
            positive_literal = kb_literals[positive_index]
            substitution = unify(chosen_literal[1], positive_literal[1], {})
            if substitution is None:
                continue
            resolutions += 1

            new_literals: list[tuple] = []
            for index, (sign, atom) in enumerate(clause["literals"]):
                if index == chosen_index:
                    continue
                new_literals.append((sign, apply_substitution(atom, substitution)))
            for index, (sign, atom) in enumerate(kb_literals):
                if index == positive_index:
                    continue
                new_literals.append((sign, apply_substitution(atom, substitution)))

            simplified = _simplify_clause_literals(tuple(new_literals))
            new_bindings = {
                variable: apply_substitution(value, substitution)
                for variable, value in clause["bindings"].items()
            }
            if simplified is None:
                continue
            if simplified:
                key = _clause_key(simplified)
                if key in seen_keys:
                    continue
                seen_keys.add(key)

            display_mgu = {
                _strip_suffix(variable): _display_term(value)
                for variable, value in substitution.items()
            }
            step = {
                "from_id": clause_id,
                "kb_source": kb_clause["source"],
                "kb_rule_id": kb_clause.get("rule_id"),
                "kb_clause": format_clause(kb_clause["literals"]),
                "on_parent": format_literal(chosen_literal),
                "on_kb": format_literal(positive_literal),
                "mgu": format_substitution(display_mgu),
                "result_clause": format_clause(simplified),
            }

            new_id = len(clauses)
            step["result_id"] = new_id
            clauses.append(
                {
                    "id": new_id,
                    "literals": simplified,
                    "bindings": new_bindings,
                    "parent": clause_id,
                    "step": step,
                }
            )
            if not simplified:
                refuted_id = new_id
                break
            queue.append(new_id)
        if limit_reached:
            break

    if refuted_id is None:
        return {
            "proved": False,
            "refutation": False,
            "query": query,
            "bindings": {},
            "steps": [],
            "clause_count": len(clauses),
            "resolutions": resolutions,
            "completed": not limit_reached,
            "limit_reached": limit_reached,
        }

    chain: list[dict[str, Any]] = []
    current = refuted_id
    while clauses[current]["parent"] is not None:
        node = clauses[current]
        step = dict(node["step"])
        step["result_id"] = node["id"]
        step["from_id"] = clauses[current]["parent"]
        chain.append(step)
        current = clauses[current]["parent"]
    chain.reverse()
    for number, step in enumerate(chain, start=1):
        step["step"] = number
        step["from_label"] = "Negated query" if step["from_id"] == 0 else f"C{step['from_id']}"
        step["result_label"] = f"C{step['result_id']}"

    final_bindings = clauses[refuted_id]["bindings"]
    bindings: dict[str, Any] = {}
    for variable in sorted(_variables(query)):
        value = apply_substitution(final_bindings.get(variable, variable), {})
        bindings[variable] = value
    result = apply_substitution(query, bindings) if bindings else query
    return {
        "proved": True,
        "refutation": True,
        "query": query,
        "result": result,
        "bindings": bindings,
        "steps": chain,
        "clause_count": len(clauses),
        "resolutions": resolutions,
        "completed": True,
        "limit_reached": False,
    }
