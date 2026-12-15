import json

from services import ai_service
from services.ai_service import AIError

DIFFICULTIES = ("easy", "medium", "difficult")
SYSTEM = "You are an experienced examiner writing accurate multiple-choice questions. Respond with JSON only."


def generate_quiz(source, num_questions, difficulty, document_based, max_chars):
    source, _ = ai_service.source_limit_note(source.strip(), max_chars)
    if document_based:
        rule = "Base every question strictly on the SOURCE text. Do not use outside facts."
        block = f"SOURCE:\n{source}"
    else:
        rule = "Use accurate, standard textbook knowledge about the topic."
        block = f"TOPIC: {source}"
    prompt = f"""Write {num_questions} multiple-choice questions at {difficulty} difficulty.
{rule}
Each question needs exactly four distinct options, one correct answer, a short explanation (1-2 sentences) of why it is correct, and a short "topic" label (2-4 words) naming the concept tested. Vary the position of the correct answer.

{block}

Return JSON: {{"title": "short quiz title", "questions": [{{"question": "...", "options": ["...", "...", "...", "..."], "correct_index": 0, "explanation": "...", "topic": "..."}}]}}"""
    raw = ai_service.generate_json(prompt, SYSTEM, temperature=0.5)
    return validate_quiz(raw, num_questions)


def validate_quiz(raw, wanted):
    if not isinstance(raw, dict) or not isinstance(raw.get("questions"), list):
        raise AIError("The AI did not return a usable quiz. Please try again.")
    questions = []
    for item in raw["questions"]:
        if not isinstance(item, dict):
            continue
        options = item.get("options")
        question = str(item.get("question", "")).strip()
        if not question or not isinstance(options, list) or len(options) != 4:
            continue
        options = [str(o).strip() for o in options]
        if any(not o for o in options) or len({o.lower() for o in options}) != 4:
            continue
        try:
            correct = int(item.get("correct_index"))
        except (TypeError, ValueError):
            continue
        if not 0 <= correct <= 3:
            continue
        questions.append(
            {
                "question": question,
                "options": options,
                "correct_index": correct,
                "explanation": str(item.get("explanation", "")).strip() or "No explanation provided.",
                "topic": str(item.get("topic", "")).strip()[:60] or "General",
            }
        )
    if not questions:
        raise AIError("The AI did not return any valid questions. Please try again.")
    return {"title": str(raw.get("title", "")).strip()[:100], "questions": questions[:wanted]}


def public_questions(questions):
    return [{"question": q["question"], "options": q["options"], "topic": q["topic"]} for q in questions]


def score_quiz(questions, answers):
    if not isinstance(answers, list) or len(answers) != len(questions):
        raise ValueError("Please answer every question before submitting.")
    results, topics, score = [], {}, 0
    for q, chosen in zip(questions, answers):
        if chosen is not None and (not isinstance(chosen, int) or isinstance(chosen, bool) or not 0 <= chosen <= 3):
            raise ValueError("Invalid answer submitted.")
        correct = chosen == q["correct_index"]
        score += correct
        topic = topics.setdefault(q["topic"], {"correct": 0, "total": 0})
        topic["total"] += 1
        topic["correct"] += int(correct)
        results.append(
            {
                "question": q["question"],
                "options": q["options"],
                "chosen": chosen,
                "correct_index": q["correct_index"],
                "is_correct": correct,
                "explanation": q["explanation"],
                "topic": q["topic"],
            }
        )
    return score, results, topics


def dumps(data):
    return json.dumps(data, ensure_ascii=False)
