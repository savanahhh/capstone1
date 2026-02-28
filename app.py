diff --git a/app.py b/app.py
new file mode 100644
index 0000000000000000000000000000000000000000..58211ee20deee340c6f4bec84ea01a563bb606ff
--- /dev/null
+++ b/app.py
@@ -0,0 +1,380 @@
+from __future__ import annotations
+
+import csv
+import io
+import os
+import sqlite3
+from pathlib import Path
+from statistics import mean
+from typing import Any
+
+from flask import (
+    Flask,
+    abort,
+    flash,
+    g,
+    redirect,
+    render_template,
+    request,
+    send_file,
+    url_for,
+)
+
+BASE_DIR = Path(__file__).resolve().parent
+DB_PATH = BASE_DIR / "portal.db"
+
+
+def create_app() -> Flask:
+    app = Flask(__name__)
+    app.config.update(
+        SECRET_KEY=os.environ.get("SECRET_KEY", "dev-key-change-me"),
+        DATABASE=str(DB_PATH),
+    )
+
+    register_db(app)
+    register_routes(app)
+
+    with app.app_context():
+        init_db()
+
+    return app
+
+
+def get_db() -> sqlite3.Connection:
+    if "db" not in g:
+        g.db = sqlite3.connect(DB_PATH)
+        g.db.row_factory = sqlite3.Row
+    return g.db
+
+
+def register_db(app: Flask) -> None:
+    @app.teardown_appcontext
+    def close_db(_exception: BaseException | None) -> None:
+        db = g.pop("db", None)
+        if db is not None:
+            db.close()
+
+
+def init_db() -> None:
+    db = sqlite3.connect(DB_PATH)
+    db.executescript(
+        """
+        CREATE TABLE IF NOT EXISTS syllabi (
+            id INTEGER PRIMARY KEY AUTOINCREMENT,
+            course_code TEXT NOT NULL,
+            course_title TEXT NOT NULL,
+            semester TEXT NOT NULL,
+            learning_outcomes TEXT NOT NULL,
+            grading_policy TEXT NOT NULL,
+            topics TEXT NOT NULL,
+            references TEXT NOT NULL,
+            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
+        );
+
+        CREATE TABLE IF NOT EXISTS class_records (
+            id INTEGER PRIMARY KEY AUTOINCREMENT,
+            student_no TEXT NOT NULL,
+            student_name TEXT NOT NULL,
+            course_code TEXT NOT NULL,
+            quiz REAL NOT NULL,
+            midterm REAL NOT NULL,
+            final_exam REAL NOT NULL,
+            standing REAL NOT NULL,
+            final_grade REAL NOT NULL,
+            remarks TEXT NOT NULL,
+            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
+        );
+
+        CREATE TABLE IF NOT EXISTS tos_entries (
+            id INTEGER PRIMARY KEY AUTOINCREMENT,
+            course_code TEXT NOT NULL,
+            topic TEXT NOT NULL,
+            clo TEXT NOT NULL,
+            cognitive_level TEXT NOT NULL,
+            no_of_items INTEGER NOT NULL,
+            percentage_weight REAL NOT NULL,
+            assessment_method TEXT NOT NULL,
+            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
+        );
+        """
+    )
+    db.commit()
+    db.close()
+
+
+def normalize_score(raw_value: str, field_name: str) -> float:
+    try:
+        value = float(raw_value)
+    except ValueError as exc:
+        raise ValueError(f"{field_name} must be a number.") from exc
+
+    if not 0 <= value <= 100:
+        raise ValueError(f"{field_name} must be between 0 and 100.")
+    return value
+
+
+def compute_final_grade(quiz: float, midterm: float, final_exam: float, standing: float) -> float:
+    # Philippines HEI sample weighting for midterm term record.
+    return round((quiz * 0.2) + (midterm * 0.25) + (final_exam * 0.35) + (standing * 0.2), 2)
+
+
+def get_remarks(final_grade: float) -> str:
+    return "PASSED" if final_grade >= 75 else "FAILED"
+
+
+def fetch_one_or_404(query: str, params: tuple[Any, ...]) -> sqlite3.Row:
+    row = get_db().execute(query, params).fetchone()
+    if row is None:
+        abort(404)
+    return row
+
+
+def register_routes(app: Flask) -> None:
+    @app.route("/")
+    def index() -> str:
+        db = get_db()
+        counts = {
+            "syllabi": db.execute("SELECT COUNT(*) FROM syllabi").fetchone()[0],
+            "class_records": db.execute("SELECT COUNT(*) FROM class_records").fetchone()[0],
+            "tos_entries": db.execute("SELECT COUNT(*) FROM tos_entries").fetchone()[0],
+        }
+        return render_template("index.html", counts=counts)
+
+    @app.route("/syllabi")
+    def syllabi() -> str:
+        rows = get_db().execute("SELECT * FROM syllabi ORDER BY updated_at DESC").fetchall()
+        return render_template("syllabi.html", rows=rows)
+
+    @app.route("/syllabi/new", methods=["GET", "POST"])
+    def create_syllabus() -> str:
+        if request.method == "POST":
+            db = get_db()
+            db.execute(
+                """
+                INSERT INTO syllabi (course_code, course_title, semester, learning_outcomes, grading_policy, topics, references)
+                VALUES (?, ?, ?, ?, ?, ?, ?)
+                """,
+                (
+                    request.form["course_code"].strip().upper(),
+                    request.form["course_title"].strip(),
+                    request.form["semester"].strip(),
+                    request.form["learning_outcomes"].strip(),
+                    request.form["grading_policy"].strip(),
+                    request.form["topics"].strip(),
+                    request.form["references"].strip(),
+                ),
+            )
+            db.commit()
+            flash("Syllabus saved.", "success")
+            return redirect(url_for("syllabi"))
+        return render_template("syllabus_form.html", syllabus=None)
+
+    @app.route("/syllabi/<int:syllabus_id>/edit", methods=["GET", "POST"])
+    def edit_syllabus(syllabus_id: int) -> str:
+        db = get_db()
+        syllabus = fetch_one_or_404("SELECT * FROM syllabi WHERE id = ?", (syllabus_id,))
+
+        if request.method == "POST":
+            db.execute(
+                """
+                UPDATE syllabi
+                SET course_code = ?, course_title = ?, semester = ?,
+                    learning_outcomes = ?, grading_policy = ?, topics = ?, references = ?,
+                    updated_at = CURRENT_TIMESTAMP
+                WHERE id = ?
+                """,
+                (
+                    request.form["course_code"].strip().upper(),
+                    request.form["course_title"].strip(),
+                    request.form["semester"].strip(),
+                    request.form["learning_outcomes"].strip(),
+                    request.form["grading_policy"].strip(),
+                    request.form["topics"].strip(),
+                    request.form["references"].strip(),
+                    syllabus_id,
+                ),
+            )
+            db.commit()
+            flash("Syllabus updated.", "success")
+            return redirect(url_for("syllabi"))
+
+        return render_template("syllabus_form.html", syllabus=syllabus)
+
+    @app.route("/syllabi/<int:syllabus_id>/delete", methods=["POST"])
+    def delete_syllabus(syllabus_id: int) -> str:
+        db = get_db()
+        db.execute("DELETE FROM syllabi WHERE id = ?", (syllabus_id,))
+        db.commit()
+        flash("Syllabus deleted.", "success")
+        return redirect(url_for("syllabi"))
+
+    @app.route("/syllabi/<int:syllabus_id>/export")
+    def export_syllabus(syllabus_id: int):
+        syllabus = fetch_one_or_404("SELECT * FROM syllabi WHERE id = ?", (syllabus_id,))
+
+        buffer = io.StringIO()
+        writer = csv.writer(buffer)
+        writer.writerow(["Field", "Value"])
+        for field in [
+            "course_code",
+            "course_title",
+            "semester",
+            "learning_outcomes",
+            "grading_policy",
+            "topics",
+            "references",
+        ]:
+            writer.writerow([field, syllabus[field]])
+
+        memory_file = io.BytesIO(buffer.getvalue().encode("utf-8"))
+        memory_file.seek(0)
+        filename = f"{syllabus['course_code']}_syllabus.csv"
+        return send_file(memory_file, as_attachment=True, download_name=filename, mimetype="text/csv")
+
+    @app.route("/class-record", methods=["GET", "POST"])
+    def class_record() -> str:
+        db = get_db()
+        if request.method == "POST":
+            try:
+                quiz = normalize_score(request.form["quiz"], "Quiz")
+                midterm = normalize_score(request.form["midterm"], "Midterm")
+                final_exam = normalize_score(request.form["final_exam"], "Final exam")
+                standing = normalize_score(request.form["standing"], "Class standing")
+            except ValueError as exc:
+                flash(str(exc), "error")
+                return redirect(url_for("class_record"))
+
+            final_grade = compute_final_grade(quiz, midterm, final_exam, standing)
+            remarks = get_remarks(final_grade)
+
+            db.execute(
+                """
+                INSERT INTO class_records
+                    (student_no, student_name, course_code, quiz, midterm, final_exam, standing, final_grade, remarks)
+                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
+                """,
+                (
+                    request.form["student_no"].strip(),
+                    request.form["student_name"].strip(),
+                    request.form["course_code"].strip().upper(),
+                    quiz,
+                    midterm,
+                    final_exam,
+                    standing,
+                    final_grade,
+                    remarks,
+                ),
+            )
+            db.commit()
+            flash("Class record saved and grade computed.", "success")
+            return redirect(url_for("class_record"))
+
+        records = db.execute("SELECT * FROM class_records ORDER BY updated_at DESC").fetchall()
+        return render_template("class_record.html", records=records)
+
+    @app.route("/class-record/<int:record_id>/delete", methods=["POST"])
+    def delete_class_record(record_id: int) -> str:
+        db = get_db()
+        db.execute("DELETE FROM class_records WHERE id = ?", (record_id,))
+        db.commit()
+        flash("Class record removed.", "success")
+        return redirect(url_for("class_record"))
+
+    @app.route("/tos", methods=["GET", "POST"])
+    def tos() -> str:
+        db = get_db()
+        if request.method == "POST":
+            weight = float(request.form["percentage_weight"])
+            if not 0 <= weight <= 100:
+                flash("Weight must be between 0 and 100.", "error")
+                return redirect(url_for("tos"))
+
+            db.execute(
+                """
+                INSERT INTO tos_entries
+                (course_code, topic, clo, cognitive_level, no_of_items, percentage_weight, assessment_method)
+                VALUES (?, ?, ?, ?, ?, ?, ?)
+                """,
+                (
+                    request.form["course_code"].strip().upper(),
+                    request.form["topic"].strip(),
+                    request.form["clo"].strip(),
+                    request.form["cognitive_level"].strip(),
+                    int(request.form["no_of_items"]),
+                    weight,
+                    request.form["assessment_method"].strip(),
+                ),
+            )
+            db.commit()
+            flash("TOS entry added.", "success")
+            return redirect(url_for("tos"))
+
+        entries = db.execute("SELECT * FROM tos_entries ORDER BY updated_at DESC").fetchall()
+        total_weights = round(sum(row["percentage_weight"] for row in entries), 2)
+        return render_template("tos.html", entries=entries, total_weights=total_weights)
+
+    @app.route("/tos/<int:entry_id>/delete", methods=["POST"])
+    def delete_tos(entry_id: int) -> str:
+        db = get_db()
+        db.execute("DELETE FROM tos_entries WHERE id = ?", (entry_id,))
+        db.commit()
+        flash("TOS entry deleted.", "success")
+        return redirect(url_for("tos"))
+
+    @app.route("/reports")
+    def reports() -> str:
+        db = get_db()
+        grades = [row["final_grade"] for row in db.execute("SELECT final_grade FROM class_records").fetchall()]
+        passed = db.execute("SELECT COUNT(*) FROM class_records WHERE remarks = 'PASSED'").fetchone()[0]
+        failed = db.execute("SELECT COUNT(*) FROM class_records WHERE remarks = 'FAILED'").fetchone()[0]
+
+        summary = {
+            "average_grade": round(mean(grades), 2) if grades else 0,
+            "highest_grade": max(grades) if grades else 0,
+            "lowest_grade": min(grades) if grades else 0,
+            "passed": passed,
+            "failed": failed,
+            "total": len(grades),
+            "pass_rate": round((passed / len(grades)) * 100, 2) if grades else 0,
+        }
+
+        by_course = db.execute(
+            """
+            SELECT course_code,
+                   COUNT(*) AS students,
+                   ROUND(AVG(final_grade), 2) AS average_grade,
+                   SUM(CASE WHEN remarks = 'PASSED' THEN 1 ELSE 0 END) AS passed,
+                   SUM(CASE WHEN remarks = 'FAILED' THEN 1 ELSE 0 END) AS failed
+            FROM class_records
+            GROUP BY course_code
+            ORDER BY course_code
+            """
+        ).fetchall()
+
+        return render_template("reports.html", summary=summary, by_course=by_course)
+
+    @app.route("/reports/export")
+    def export_report_csv():
+        rows = get_db().execute(
+            """
+            SELECT student_no, student_name, course_code, quiz, midterm, final_exam, standing, final_grade, remarks
+            FROM class_records
+            ORDER BY course_code, student_name
+            """
+        ).fetchall()
+        output = io.StringIO()
+        writer = csv.writer(output)
+        writer.writerow([c for c in ["student_no", "student_name", "course_code", "quiz", "midterm", "final_exam", "standing", "final_grade", "remarks"]])
+        for row in rows:
+            writer.writerow([row["student_no"], row["student_name"], row["course_code"], row["quiz"], row["midterm"], row["final_exam"], row["standing"], row["final_grade"], row["remarks"]])
+
+        memory_file = io.BytesIO(output.getvalue().encode("utf-8"))
+        memory_file.seek(0)
+        return send_file(memory_file, as_attachment=True, download_name="class_record_report.csv", mimetype="text/csv")
+
+
+app = create_app()
+
+
+if __name__ == "__main__":
+    app.run(debug=True, host="0.0.0.0", port=5000)
