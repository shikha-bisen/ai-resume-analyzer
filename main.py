from pathlib import Path
from fastapi.responses import HTMLResponse
import os
import json
from io import BytesIO
from typing import List
from datetime import datetime
from fastapi import FastAPI, UploadFile, File, Form, HTTPException, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from pypdf import PdfReader
from google import genai
from google.genai import types
from dotenv import load_dotenv

import database
from database import ResumeAnalysisRecord, get_db

load_dotenv()

# Create tables in PostgreSQL automatically
database.Base.metadata.create_all(bind=database.engine)

app = FastAPI(
    title="AI Resume & Job Matcher API (with PostgreSQL)",
    description="Analyzes PDF resumes against job descriptions using LLMs and persists results in PostgreSQL.",
    version="2.0.0"
)

api_key = os.getenv("GEMINI_API_KEY")
if not api_key:
    raise RuntimeError("GEMINI_API_KEY is missing in .env file")

client = genai.Client(api_key=api_key)

# --- Pydantic Schemas ---
class LLMAnalysisSchema(BaseModel):
    match_percentage: int = Field(..., description="ATS match score from 0 to 100")
    matched_skills: List[str] = Field(..., description="Skills found in both resume and JD")
    missing_skills: List[str] = Field(..., description="Important JD skills missing from resume")
    summary_feedback: str = Field(..., description="2-3 sentence actionable advice to improve the resume")

class AnalysisResponse(LLMAnalysisSchema):
    id: int
    filename: str
    created_at: datetime

    class Config:
        from_attributes = True

# --- Helper Function ---
def extract_text_from_pdf(file_bytes: bytes) -> str:
    try:
        reader = PdfReader(BytesIO(file_bytes))
        text = ""
        for page in reader.pages:
            page_text = page.extract_text()
            if page_text:
                text += page_text + "\n"
        return text.strip()
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Invalid PDF file: {str(e)}")

# --- API Endpoints ---
@app.get("/", response_class=HTMLResponse)
async def serve_frontend():
    html_path = Path("templates/index.html")
    return html_path.read_text(encoding="utf-8")
@app.post("/analyze-resume", response_model=AnalysisResponse)
async def analyze_resume(
    resume: UploadFile = File(..., description="Upload candidate resume in PDF format"),
    job_description: str = Form(..., min_length=20, description="Paste the target job description"),
    db: Session = Depends(get_db)
):
    if resume.content_type != "application/pdf":
        raise HTTPException(status_code=400, detail="Only PDF files are supported.")

    file_bytes = await resume.read()
    resume_text = extract_text_from_pdf(file_bytes)

    if not resume_text:
        raise HTTPException(status_code=400, detail="Could not extract text from the uploaded PDF.")

    prompt = f"""
    You are an expert Technical Recruiter and ATS (Applicant Tracking System).
    Compare the following Resume against the Job Description.
    Provide an honest match percentage, list matched skills, missing critical skills, and actionable feedback.

    --- RESUME ---
    {resume_text}

    --- JOB DESCRIPTION ---
    {job_description}
    """

    try:
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=LLMAnalysisSchema,
                temperature=0.2,
            ),
        )
        result_data = json.loads(response.text)

        # Save result to PostgreSQL
        db_record = ResumeAnalysisRecord(
            filename=resume.filename,
            job_description=job_description,
            match_percentage=result_data["match_percentage"],
            matched_skills=result_data["matched_skills"],
            missing_skills=result_data["missing_skills"],
            summary_feedback=result_data["summary_feedback"]
        )
        db.add(db_record)
        db.commit()
        db.refresh(db_record)

        return db_record

    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Analysis failed: {str(e)}")

@app.get("/history", response_model=List[AnalysisResponse])
def get_analysis_history(limit: int = 10, db: Session = Depends(get_db)):
    records = (
        db.query(ResumeAnalysisRecord)
        .order_by(ResumeAnalysisRecord.created_at.desc())
        .limit(limit)
        .all()
    )
    return records

@app.delete("/history/{record_id}")
def delete_analysis_record(record_id: int, db: Session = Depends(get_db)):
    record = db.query(ResumeAnalysisRecord).filter(ResumeAnalysisRecord.id == record_id).first()
    
    if not record:
        raise HTTPException(status_code=404, detail=f"Record with ID {record_id} not found")
    
    db.delete(record)
    db.commit()
    return {"message": f"Record {record_id} deleted successfully"}
