import json
from pathlib import PurePosixPath

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile

from app.database import get_connection
from app.services.gemini_integration import generate_resume_insights
from app.services.resume_analysis import analyze_resume_text, redact_personal_contacts
from app.services.resume_parsing import extract_resume_text
from app.services.authentication import AuthenticatedUser, get_authenticated_user
from app.services.token_tracking import estimate_gemini_cost, record_operation


router = APIRouter(prefix="/resume", tags=["resume"])
MAX_UPLOAD_BYTES = 10 * 1024 * 1024


@router.post("/analyze")
async def analyze_resume(
    file: UploadFile = File(...),
    use_ai: bool = Form(default=False),
    user: AuthenticatedUser = Depends(get_authenticated_user),
):
    if not file.filename or not file.filename.lower().endswith((".pdf", ".docx")):
        raise HTTPException(status_code=400, detail="Please upload a PDF or DOCX resume")
    content = await file.read(MAX_UPLOAD_BYTES + 1)
    if not content:
        raise HTTPException(status_code=400, detail="The uploaded file is empty")
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Resume must be smaller than 10 MB")

    safe_filename = PurePosixPath(file.filename.replace("\\", "/")).name
    text = extract_resume_text(safe_filename, content)
    if len(text.strip()) < 20:
        raise HTTPException(status_code=422, detail="Could not extract readable text from this resume")

    analysis = analyze_resume_text(text)
    ai_result = None
    if use_ai:
        redacted_text = redact_personal_contacts(text, analysis)
        ai_result = generate_resume_insights(redacted_text)
        analysis.update(ai_result.insights)

    with get_connection() as connection:
        connection.execute(
            "INSERT INTO resume_analyses (user_id, filename, name, email, phone, analysis_json) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (user.id, safe_filename, analysis["name"], analysis["email"], analysis["phone"], json.dumps(analysis)),
        )
        if ai_result:
            cost = estimate_gemini_cost(ai_result.input_tokens, ai_result.output_tokens)
            record_operation(
                connection,
                operation_name="resume_analysis",
                conversation_id=None,
                model=ai_result.model,
                input_tokens=ai_result.input_tokens,
                output_tokens=ai_result.output_tokens,
                estimated_cost_usd=cost,
                usage_source=ai_result.usage_source,
                cost_status="estimated",
            )
    token_usage = {
        "input_tokens": ai_result.input_tokens if ai_result else 0,
        "output_tokens": ai_result.output_tokens if ai_result else 0,
        "usage_source": ai_result.usage_source if ai_result else "not_applicable",
        "estimated_cost_usd": estimate_gemini_cost(
            ai_result.input_tokens, ai_result.output_tokens
        ) if ai_result else 0.0,
    }
    return {
        "filename": safe_filename,
        "analysis": analysis,
        "analysis_mode": "gemini" if ai_result else "local_rules",
        "token_usage": token_usage,
    }
