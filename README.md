# AI Resume & Job Description Analyzer

An asynchronous full-stack web application built with **FastAPI**, **PostgreSQL**, and **Google Gemini API** that evaluates PDF resumes against job descriptions and provides structured ATS match insights.

## Features
- **PDF Resume Parsing:** Extracts text from uploaded PDF resumes using `pypdf`.
- **AI-Powered ATS Evaluation:** Uses Google Gemini (`gemini-2.5-flash`) with **Pydantic** structured schemas to return match percentage, matched skills, missing skills, and actionable feedback.
- **Persistent History (CRUD):** Stores and manages past evaluations in **PostgreSQL** via **SQLAlchemy ORM**.
- **Interactive Web UI:** Lightweight HTML5/CSS3/JS frontend served directly by FastAPI, plus auto-generated Swagger UI (`/docs`).

## Tech Stack
- **Backend:** Python, FastAPI, Uvicorn, Pydantic
- **Database:** PostgreSQL, SQLAlchemy, Psycopg
- **AI & Parsing:** Google GenAI SDK, PyPDF
- **Frontend:** HTML5, CSS3, Vanilla JavaScript
