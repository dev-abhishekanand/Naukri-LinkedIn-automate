"""Mock interview turn generator."""

import json
from .jobpitch import extract_resume_text
from .profile import _get_env_or_profile


def run_mock_interview_turn(company: str, role: str, mode: str, history: list[dict], user_answer: str) -> dict:
    import urllib.request

    resume_text = extract_resume_text()[:2500]
    comp = (company or "Target Tech Company").strip()
    rl = (role or "Frontend / React Engineer").strip()
    mode_desc = {
        "defend_resume": "Grill the candidate specifically on claims, metrics, and tech choices in their resume.",
        "behavioral": "Ask STAR-format behavioral and ownership questions.",
        "technical": "Ask progressive Frontend/React/TypeScript/System Design technical questions.",
    }.get(mode, "Ask technical interview questions.")

    prompt = (
        f"You are a senior interviewer at {comp} interviewing for {rl}. Mode: {mode_desc}\n"
        f"Candidate Resume:\n{resume_text}\n\n"
        f"Conversation so far: {json.dumps(history[-6:])}\n"
        f"Candidate's latest answer: {user_answer or '[START SESSION]'}\n\n"
        "Return ONLY valid JSON with keys: "
        "score (integer 1-10 if user_answer provided else 0), "
        "feedback (2 concise sentences evaluating the answer if provided else 'Session started — answer clearly with metrics.'), "
        "next_question (1 sharp, realistic next interview question)."
    )

    parsed = None
    groq_key = _get_env_or_profile("groq_api_key", "GROQ_API_KEY") if use_ai else ""
    if groq_key:
        try:
            req_body = json.dumps({
                "model": "llama-3.3-70b-versatile",
                "messages": [{"role": "user", "content": prompt}],
                "response_format": {"type": "json_object"},
                "temperature": 0.4,
            }).encode("utf-8")
            req = urllib.request.Request(
                "https://api.groq.com/openai/v1/chat/completions",
                data=req_body,
                headers={"Content-Type": "application/json", "Authorization": f"Bearer {groq_key}", "User-Agent": "JobPitchAI/1.0"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=20) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            parsed = json.loads(data["choices"][0]["message"]["content"])
        except Exception:
            parsed = None

    if not isinstance(parsed, dict):
        turn = len(history) // 2
        fallback_qs = {
            "defend_resume": [
                "Walk me through the hardest performance optimization on your resume — how did you measure LCP/INP before and after?",
                "Why did you choose that state management / caching strategy over alternatives, and what broke at scale?",
                "Tell me about a production bug in your React/Next.js app that was hardest to reproduce.",
            ],
            "behavioral": [
                "Tell me about a time you pushed back on a product or design requirement with technical data.",
                "Describe a production outage or missed deadline you owned and what you changed afterward.",
                "How do you mentor junior devs or run code reviews without slowing velocity?",
            ],
            "technical": [
                f"Design a real-time searchable data table for {comp} handling 50k rows without frame drops.",
                "Explain React Fiber scheduling, useTransition, and when memoization actually hurts performance.",
                "How would you architect auth token refresh + optimistic UI updates in Next.js App Router?",
            ],
        }
        qs = fallback_qs.get(mode, fallback_qs["technical"])
        parsed = {
            "score": 8 if user_answer.strip() else 0,
            "feedback": "Good structure; add concrete before/after metrics and edge-case trade-offs." if user_answer.strip() else "Mock interview started. Answer using concrete metrics and trade-offs.",
            "next_question": qs[turn % len(qs)],
        }
    return parsed

