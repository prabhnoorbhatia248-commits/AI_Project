# AI Project

This repository contains the RVITM Campus Intelligence Assistant across two phases.

- `phase1/` contains the FastAPI and Gemini-backed campus portal, frontend, setup instructions, and sample files.
- `phase2/` contains the offline Phase 2 assistant: regex intent recognition, a first-order logic knowledge base (798 facts and 23 rules), forward chaining, backward chaining, proof by contradiction, a `Why?` explanation feature, and a local browser chat UI using only the Python standard library. No AI API or external network access is required.

## Run Phase 1

Open `phase1` in VS Code, create a virtual environment, install `phase1/requirements.txt`, copy `phase1/.env.example` to `phase1/.env`, configure the Gemini API key, then run the steps in `phase1/README.md`.

## Run Phase 2

Open `phase2` in VS Code or a terminal:

```powershell
cd phase2
python app.py
```

Then open http://127.0.0.1:8765 in a browser.

Run the sample queries and proof demonstrations from the terminal:

```powershell
python test_queries.py
python test_queries.py --proofs
```

The Phase 2 chat UI includes **Show forward chaining**, **Show backward chaining**, and **Show proof by contradiction** buttons for demonstrating the inference engine. See `phase2/README.md` for supported questions and proof examples.

The detailed Phase 2 technical report is included at `phase2/RVITM_Campus_Intelligence_Assistant_Phase2_Report.pdf`.

Do not commit `.env`, virtual environments, or local databases.
