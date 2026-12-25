
from flask import Flask, render_template, request, send_file, session
from reportlab.pdfgen import canvas
from reportlab.lib.utils import simpleSplit
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from PyPDF2 import PdfReader
from werkzeug.utils import secure_filename

import sqlite3
import os
import uuid
import re
import io
import webbrowser
from threading import Timer


# Flask application
app = Flask(__name__)
app.secret_key = "resume_analyzer_secret"

app.config["UPLOAD_FOLDER"] = "uploads"
os.makedirs("uploads", exist_ok=True)


# Skills database
SKILLS = [
    "Python", "Java", "C", "C++",
    "HTML", "CSS", "JavaScript",
    "Flask", "Django",
    "SQL", "MySQL", "SQLite",
    "Machine Learning", "Deep Learning",
    "Data Science", "Pandas", "NumPy",
    "Scikit-learn", "TensorFlow",
    "React", "Node.js",
    "Git", "GitHub",
    "Communication", "Problem Solving",
    "Data Structures", "Algorithms",
    "REST API", "Web Development"
]


# Database creation
def create_database():

    conn = sqlite3.connect("resume.db")

    conn.execute("""
        CREATE TABLE IF NOT EXISTS analysis (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            filename TEXT,
            score REAL
        )
    """)

    conn.commit()
    conn.close()


create_database()


# Extract skills from text
def extract_skills(text):

    found_skills = []

    for skill in SKILLS:

        pattern = r"(?<!\w)" + re.escape(skill) + r"(?!\w)"

        if re.search(pattern, text, re.IGNORECASE):
            found_skills.append(skill)

    return found_skills


# Machine Learning analysis
def analyze_resume(resume_text, job_description):

    vectorizer = TfidfVectorizer(
        stop_words="english"
    )

    vectors = vectorizer.fit_transform(
        [resume_text, job_description]
    )

    similarity = cosine_similarity(
        vectors[0:1], vectors[1:2]
    )

    return round(similarity[0][0] * 100, 2)


# Extract text from PDF
def extract_text(filepath):

    reader = PdfReader(filepath)
    text = ""

    for page in reader.pages:
        text += page.extract_text() or ""

    return text


# Improvement suggestions
def generate_suggestions(missing_skills, score):

    suggestions = []

    if missing_skills:
        suggestions.append(
            "Consider adding relevant skills: "
            + ", ".join(missing_skills)
        )

    if score < 40:
        suggestions.append(
            "Improve your resume by adding job-related keywords."
        )

    elif score < 60:
        suggestions.append(
            "Add relevant academic or personal projects."
        )

    else:
        suggestions.append(
            "Your resume is a good match. "
            "Add relevant experience to improve it further."
        )

    suggestions.append(
        "Use clear headings and a professional resume format."
    )

    return suggestions


# Home page
@app.route("/", methods=["GET", "POST"])
def home():

    score = None
    message = ""
    extracted_skills = []
    missing_skills = []
    suggestions = []

    if request.method == "POST":

        # Clear previous analysis
        session.pop("score", None)
        session.pop("extracted_skills", None)
        session.pop("missing_skills", None)
        session.pop("suggestions", None)

        file = request.files.get("resume")

        job_description = request.form.get(
            "job_description", ""
        )

        if not file or file.filename == "":
            message = "Please upload your resume."

        elif not file.filename.lower().endswith(".pdf"):
            message = "Upload PDF files only."

        elif not job_description.strip():
            message = "Enter job description."

        else:

            filename = secure_filename(file.filename)

            if not filename:
                message = "Invalid filename."

            else:

                unique_filename = (
                    str(uuid.uuid4()) + "_" + filename
                )

                filepath = os.path.join(
                    app.config["UPLOAD_FOLDER"],
                    unique_filename
                )

                try:

                    file.save(filepath)

                    resume_text = extract_text(filepath)

                    if not resume_text.strip():

                        message = (
                            "Unable to read PDF text. "
                            "Please upload a text-based PDF."
                        )

                    else:

                        # Extract skills
                        extracted_skills = extract_skills(
                            resume_text
                        )

                        job_skills = extract_skills(
                            job_description
                        )

                        # Find missing skills
                        missing_skills = [
                            skill for skill in job_skills
                            if skill.lower() not in
                            [s.lower() for s in extracted_skills]
                        ]

                        # Calculate match score
                        score = analyze_resume(
                            resume_text,
                            job_description
                        )

                        # Generate suggestions
                        suggestions = generate_suggestions(
                            missing_skills, score
                        )

                        # Store results in session
                        session["score"] = score
                        session["extracted_skills"] = extracted_skills
                        session["missing_skills"] = missing_skills
                        session["suggestions"] = suggestions

                        # Save analysis in database
                        conn = sqlite3.connect("resume.db")

                        conn.execute(
                            """
                            INSERT INTO analysis
                            (filename, score)
                            VALUES (?, ?)
                            """,
                            (filename, score)
                        )

                        conn.commit()
                        conn.close()

                        message = (
                            "Resume analyzed successfully!"
                        )

                except Exception as e:

                    score = None
                    extracted_skills = []
                    missing_skills = []
                    suggestions = []

                    session.pop("score", None)
                    session.pop("extracted_skills", None)
                    session.pop("missing_skills", None)
                    session.pop("suggestions", None)

                    message = (
                        "Error analyzing resume: " + str(e)
                    )

                finally:

                    if os.path.exists(filepath):
                        os.remove(filepath)

    return render_template(
        "index.html",
        score=score,
        message=message,
        extracted_skills=extracted_skills,
        missing_skills=missing_skills,
        suggestions=suggestions
    )


# PDF Report Download
@app.route("/download_report")
def download_report():

    score = session.get("score")

    if score is None:
        return "Please analyze a resume first."

    extracted = session.get("extracted_skills", [])
    missing = session.get("missing_skills", [])
    suggestions = session.get("suggestions", [])

    buffer = io.BytesIO()

    pdf = canvas.Canvas(buffer)

    pdf.setTitle("AI Resume Analysis Report")

    y = 800

    def add_text(text, font="Helvetica", size=11):

        nonlocal y

        lines = simpleSplit(
            str(text),
            font,
            size,
            480
        )

        for line in lines:

            if y < 60:
                pdf.showPage()
                y = 800

            pdf.setFont(font, size)
            pdf.drawString(60, y, line)

            y -= 20

    # Report heading
    add_text(
        "AI Resume Analysis Report",
        "Helvetica-Bold",
        18
    )

    y -= 20

    # Match score
    add_text(
        f"Match Score: {score}%",
        "Helvetica-Bold",
        14
    )

    y -= 20

    # Extracted skills
    add_text(
        "Extracted Skills:",
        "Helvetica-Bold",
        13
    )

    for skill in extracted:
        add_text("- " + skill)

    y -= 15

    # Missing skills
    add_text(
        "Missing Skills:",
        "Helvetica-Bold",
        13
    )

    for skill in missing:
        add_text("- " + skill)

    y -= 15

    # Improvement suggestions
    add_text(
        "Improvement Suggestions:",
        "Helvetica-Bold",
        13
    )

    for suggestion in suggestions:
        add_text("- " + suggestion)

    pdf.save()

    buffer.seek(0)

    return send_file(
        buffer,
        as_attachment=True,
        download_name="Resume_Report.pdf",
        mimetype="application/pdf"
    )


# Run application
if __name__ == "__main__":

    Timer(
        2,
        lambda: webbrowser.open(
            "http://127.0.0.1:5000"
        )
    ).start()

    app.run(debug=True, use_reloader=False)
