def rank_jobs(jobs: list[dict], skills: list[str], roles: list[str]) -> list[dict]:
    terms = {term.lower() for term in skills + roles if term.strip()}
    ranked = []
    for job in jobs:
        haystack = f"{job['title']} {job['company']} {job['description']}".lower()
        matched = [term for term in terms if term in haystack]
        score = min(100, len(matched) * 15)
        score = min(
            100,
            score + sum(5 for role in roles if role.lower() in job["title"].lower()),
        )
        reason = (
            f"Matches your profile through: {', '.join(matched[:6])}."
            if matched
            else "Returned by the Alumnx Jobs MCP; no strong skill overlap was detected."
        )
        ranked.append({
            **job,
            "match_score": score,
            "match_reason": reason,
            "matched_skills": matched[:10],
        })
    ranked.sort(key=lambda item: item["match_score"], reverse=True)
    return ranked
