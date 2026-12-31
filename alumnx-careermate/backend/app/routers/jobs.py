from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from app.services.job_ranking import rank_jobs
from app.services.mcp_jobs import call_jobs_tool, normalize_jobs
from app.services.authentication import AuthenticatedUser, get_authenticated_user


router = APIRouter(prefix="/jobs", tags=["jobs"])


class ResumeJobSearchRequest(BaseModel):
    skills: list[str] = Field(default_factory=list, max_length=50)
    roles: list[str] = Field(default_factory=list, max_length=20)


@router.get("/search")
def search_jobs(
    keyword: str = Query(min_length=1, max_length=120),
    _user: AuthenticatedUser = Depends(get_authenticated_user),
):
    result = call_jobs_tool(
        "search_jobs_by_keyword",
        {"keyword": keyword, "topN": 10},
    )
    jobs = rank_jobs(normalize_jobs(result), skills=[], roles=[keyword])
    return {"source": "Alumnx Jobs MCP", "query": keyword, "jobs": jobs}


@router.post("/search-by-resume")
def search_jobs_by_resume(
    payload: ResumeJobSearchRequest,
    _user: AuthenticatedUser = Depends(get_authenticated_user),
):
    skills = [skill.strip() for skill in payload.skills if skill.strip()]
    roles = [role.strip() for role in payload.roles if role.strip()]
    if not skills and not roles:
        raise HTTPException(status_code=400, detail="Skills or target roles are required")
    query = ", ".join(roles[:3] or skills[:8])
    resume_text = f"Skills: {', '.join(skills)}\nTarget roles: {', '.join(roles)}"
    result = call_jobs_tool(
        "search_jobs_by_resume",
        {"resumeText": resume_text, "topN": 10},
    )
    jobs = rank_jobs(normalize_jobs(result), skills, roles)
    return {"source": "Alumnx Jobs MCP", "query": query, "jobs": jobs}
