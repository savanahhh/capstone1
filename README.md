# University Instructor Portal (Flask)

A Flask web portal prototype for Philippine university educators/instructors with four key modules:

1. **Syllabus Management** – create, update, store, export, and remove standardized syllabi.
2. **Automated Class Record (MT)** – encode student grades and auto-compute final grades with pass/fail remarks.
3. **Dynamic Table of Specifications (TOS)** – align assessments with CLOs, cognitive level, and topic distribution.
4. **Course Assessment & Evaluation Reports** – generate course-level and global performance summaries.

## Features added in this revision

- Application factory pattern (`create_app`) for easier testing/deployment.
- Input validation for grade entries and TOS weights.
- Delete actions for syllabus, class record, and TOS entries.
- CSV export for both a single syllabus and class-record report.

## Run locally

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Open `http://localhost:5000`.
