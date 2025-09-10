import os
import re
import json
from datetime import datetime
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv
from bson import ObjectId

from models import (
    AskRequest, AskResponse, SavedQuery,
    QuizRequest, QuizResponse, QuizQuestion,
    EvaluateRequest, EvaluateResponse
)
from database import queries_col

import google.generativeai as genai

load_dotenv()

# ---------------- INIT APP ----------------
app = FastAPI(title="Chat + Quiz Backend", version="1.0.0")

# CORS
allowed = [o.strip() for o in os.getenv("ALLOWED_ORIGINS", "").split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed or ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Gemini setup
genai.configure(api_key=os.getenv("GEMINI_API_KEY"))
model = genai.GenerativeModel("gemini-1.5-flash")


# ---------------- HEALTH ----------------
@app.get("/health")
async def health():
    return {"status": "ok"}


# ---------------- CHAT ENDPOINT ----------------
@app.post("/ask", response_model=AskResponse)
async def ask(req: AskRequest):
    doc = {
        "question": req.question,
        "answer": None,
        "created_at": datetime.utcnow()
    }
    inserted = await queries_col.insert_one(doc)

    try:
        # ✅ Force Gemini to return Markdown
        response = model.generate_content(
            f"""Answer the following in **Markdown format**:
- Use headings (##, ###)
- Use **bold**, bullet points, emojis
- Add fenced code blocks (```python) if needed
- Keep it structured and readable

Question: {req.question}"""
        )
        markdown_answer = response.text.strip()

    except Exception as e:
        await queries_col.update_one(
            {"_id": inserted.inserted_id},
            {"$set": {"answer": f"ERROR: {e}"}}
        )
        raise HTTPException(status_code=502, detail="Gemini error. Check server logs.")

    # ✅ Save Markdown directly
    await queries_col.update_one(
        {"_id": inserted.inserted_id},
        {"$set": {"answer": markdown_answer}}
    )

    return AskResponse(
        id=str(inserted.inserted_id),
        question=req.question,
        answer=markdown_answer,
        created_at=doc["created_at"]
    )



@app.get("/history", response_model=list[SavedQuery])
async def history(limit: int = 20):
    cursor = queries_col.find().sort("created_at", -1).limit(max(1, min(limit, 100)))
    items = []
    async for d in cursor:
        items.append(SavedQuery(
            id=str(d["_id"]),
            question=d.get("question", ""),
            answer=d.get("answer"),
            created_at=d["created_at"]
        ))
    return items


# ---------------- QUIZ ENDPOINTS ----------------
@app.post("/generate_quiz", response_model=QuizResponse)
async def generate_quiz(req: QuizRequest):
    try:
        prompt = f"""
        Generate 5 multiple-choice quiz questions from the following syllabus:
        {req.syllabus}

        Output only valid JSON in this format:
        [
          {{
            "question": "string",
            "options": ["A", "B", "C", "D"],
            "correct_answer": "A"
          }}
        ]
        Do not include markdown, explanations, or any text outside JSON.
        """

        response = model.generate_content(prompt)
        quiz_text = response.text.strip()

        # 🛠 Clean Gemini output if it adds markdown fences
        if quiz_text.startswith("```"):
            quiz_text = quiz_text.split("```")[1]
        if quiz_text.startswith("json"):
            quiz_text = quiz_text[len("json"):].strip()

        print("RAW QUIZ RESPONSE:", quiz_text)  # ✅ Debug log

        data = json.loads(quiz_text)

        questions = [
            QuizQuestion(
                question=q["question"],
                options=q["options"],
                correct_answer=q["correct_answer"]
            ) for q in data
        ]

        return QuizResponse(questions=questions)

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Quiz generation failed: {e}")

@app.post("/evaluate_quiz", response_model=EvaluateResponse)
async def evaluate_quiz(req: EvaluateRequest):
    quiz = req.quiz
    user_answers = req.user_answers

    correct = 0
    details = []

    for idx, q in enumerate(quiz.questions):
        user_ans = user_answers.get(idx)

        if user_ans:
            # 🔧 Normalize both answers
            cleaned_user = user_ans.strip().lower()
            # remove "A:", "B:" etc. if present
            if ":" in cleaned_user:
                cleaned_user = cleaned_user.split(":", 1)[1].strip()

            cleaned_correct = q.correct_answer.strip().lower()
        else:
            cleaned_user = ""
            cleaned_correct = q.correct_answer.strip().lower()

        is_correct = (cleaned_user == cleaned_correct)

        if is_correct:
            correct += 1

        details.append({
            "question": q.question,
            "your_answer": user_ans,
            "correct_answer": q.correct_answer,
            "result": "✅" if is_correct else "❌"
        })

    score = round((correct / len(quiz.questions)) * 100, 2)

    return EvaluateResponse(
        total=len(quiz.questions),
        correct=correct,
        score=score,
        details=details
    )

