# Campus Facilities Assistant - Phase 2

Separate offline version of the RVITM campus chatbot. It uses only Python's standard library, regular-expression intent recognition, a first-order logic knowledge base, and a local browser interface. There are no AI APIs, model dependencies, CDNs, or external assets.

## Run in VS Code (Windows)

1. Open this `phase2` folder in VS Code.
2. Open **Terminal > New Terminal**, run `python --version`, then `python app.py`.
3. Open http://127.0.0.1:8765. Press Ctrl+C in the terminal to stop.
4. To check offline operation, start it and disconnect Wi-Fi. The app makes no external network requests.

Run the sample 10-query runner from the `phase2` folder:

```powershell
python test_queries.py
python test_queries.py --proofs
```

## What is implemented

- `inference_engine.py`: `unify()` with occurs check, `forward_chain()`, `backward_chain()`, and `resolution_refute()` (proof by contradiction) with substitutions, rule IDs, proof trees, comparison built-ins (`eq`, `ne`, `ge`, `gt`, `le`, `lt`), and cycle protection.
- `knowledge_base.py`: 798 facts with a recorded source for every fact, plus 23 first-order rules (`R1`-`R23`). It imports all 77 Classroom/Laboratory/Seminar Hall/Auditorium rows from `rvitm_facilities_import.csv` and keeps the populated Computer Laboratory and Conference Room records.
- `intents.py`: local regex intent recognition for greeting, why/explanation, facility listing, availability, capacity, capacity fit, suitability, location/equipment/details, booking procedure, booking status, follow-ups, and out-of-scope refusal.
- `dialogue.py`: maps intents/slots to queries, answers with proofs, asks follow-up questions when required information is missing, and handles **Why?** using the previous proof.
- `app.py` and `index.html`: standard-library local HTTP server and browser chat UI (offline), including visible **Show forward chaining**, **Show backward chaining**, and **Show proof by contradiction** buttons for viva demonstrations.

## Proof demonstration in the browser

1. Ask a question such as `Is Seminar Hall-03 suitable for a seminar?`.
2. Click **Show backward chaining** to see the proof tree and rule substitutions.
3. Click **Show forward chaining** to see the forward-chaining closure summary and the relevant derivation steps.
4. Click **Show proof by contradiction** to see the negated query clause, the CNF clause used at each resolution step, the most general unifier (MGU), and the empty clause (contradiction). For a NO query such as `Can Auditorium-01 hold 300 people?`, the panel explains that no empty clause can be derived, so the query is not proved.
5. The buttons reuse the most recent facility query. Ask a new question to change the proof target.

## Verified facts used

The official-looking populated records from the Phase 1 database are kept as-is:

- Classroom-01 - B-1, CL01, 60 seats, projector, available
- Seminar Hall-01 - B-1, SH-01, 50 seats, projector, audio system, available
- Computer Laboratory - B-1, L715, 30 seats, computers, projector, benches, white board, available
- Conference Room - B-1, L011, 110 seats, display, benches, AC, available, staff meetings only

All 77 Classroom, Laboratory, Seminar Hall and Auditorium rows from `rvitm_facilities_import.csv` are imported at the team's request and marked as team-verified demo records. Building, capacity and equipment were filled for every row with deterministic demo values derived from each facility name. The project CSV and the Phase 1 database (`../data/rvitm_campus.db`) were updated with the same complete details:

- 60 classrooms (40-80 seats, building B-1/B-2/B-3, projector + white board + benches plus optional AC/display)
- 11 laboratories including Computer Laboratory (20-40 seats, computers + benches + white board plus optional projector/display/AC)
- 5 seminar halls (60-150 seats, projector + audio system + benches plus optional AC/display)
- 2 auditoriums (200-400 seats, projector + audio system + benches plus optional display/AC)
- 1 conference room (110 seats)

Confirm the generated values against an official RVITM source before presenting them as official campus information.

Booking policy facts come from `../knowledge.md`.

## Example questions supported

- "How many seats does Classroom-01 have?"
- "Where is Seminar Hall-01?"
- "Which labs are available?" / "Show the free laboratories"
- "Is Seminar Hall-01 suitable for a seminar?"
- "Can Conference Room hold 100 people?" / "Can Seminar Hall-01 hold 60 people?"
- "How do I request a room?"
- "Can you confirm my pending booking?"
- "What is the capacity of the auditorium?" / "How many seats does Classroom-61 have?" (out-of-scope room gives no verified fact)
- "How many seats does it have?" (asks which facility, then accepts "Classroom-01")
- "Why did you say that?"
- "Write my programming assignment" (politely refuses as out of scope)

## Submission notes

Still prepare separately for the report:

- Actual results for the same 10 questions in both phases; do not guess the comparison.
- Forward/backward/resolution proof trees (CNF clauses, negated query, resolution steps) for three queries, including a NO query.
- Names/USNs, repository link, and accurate AI-use declaration as required by the assignment PDF.

The assignment PDF requires each team to understand and explain the inference engine and domain rules at the viva. Review the code and facts before submission and declare any AI assistance as instructed in the PDF.
