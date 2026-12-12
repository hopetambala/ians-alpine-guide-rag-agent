"""Original desk exercises, pinned to sections in the supplied tenth edition."""
import re

LESSONS = [
    dict(id="first-steps", title="Plan your learning", chapter="1. First Steps", section="Technical Knowledge and Skills",
         minutes=5, goal="Identify one skill to discuss with an instructor.",
         activity="Read the section, then write down one thing you can learn from reading and one thing you want someone to watch you do.",
         prompt="What does the chapter say about technical knowledge and skills?",
         question="What would give you evidence about your own physical technique?",
         options=["Finishing a reading assignment", "Having a qualified instructor observe it", "Recalling a definition"], correct=1,
         feedback="Reading builds vocabulary. An instructor can observe your movements and give you feedback."),
    dict(id="cord-vocabulary", title="Get to know your practice cord", chapter="8. Essential Climbing Equipment", section="Knots, Bends, and Hitches",
         minutes=8, goal="Recognize the working end, standing end, and bight.",
         activity="Set a loose accessory cord on a table. Choose one end to move. Point to the working end and the standing end, then fold the cord back to make a bight. Swap ends and describe what changed. You can sketch the shapes if you don’t have cord.",
         prompt="What is the difference between a knot, a bend, and a hitch?",
         question="Which term describes a fold where the cord doubles back?",
         options=["Working end", "Standing end", "Bight"], correct=2,
         feedback="A bight is the folded portion. The working end is the end you manipulate."),
    dict(id="instructor-prep", title="Prepare for hands-on instruction", chapter="1. First Steps", section="Judgment and Experience",
         minutes=5, goal="Turn a study question into a request for supervised feedback.",
         activity="Bring your terminology notes to a class. Write one specific question about what the instructor will look for during your first supervised practice.",
         prompt="What does the book say about judgment and experience?",
         question="Which note is most useful to bring to class?",
         options=["Please observe my practice and show me what to check.", "My quiz score proves I’m ready.", "My equipment looks familiar."], correct=0,
         feedback="A specific request gives the instructor something to observe and discuss.")
]


def path_for(db, corpus):
    completed = {r[0] for r in db.execute("SELECT lesson FROM study_progress WHERE revision=?", (corpus.get("revision"),))}
    lessons = []
    for i, lesson in enumerate(LESSONS):
        row = db.execute("SELECT id FROM sections WHERE chapter=? AND heading=? COLLATE NOCASE ORDER BY id LIMIT 1",
                         (lesson["chapter"], lesson["section"])).fetchone()
        reading = f"/read/{corpus['revision']}/{row[0]}" if row else None
        lessons.append({**{k: v for k, v in lesson.items() if k not in ("correct", "feedback")},
                        "reading": reading, "completed": lesson["id"] in completed,
                        "prerequisite": LESSONS[i-1]["id"] if i else None})
    return lessons


def check(db, payload):
    from guide import status
    lesson = next((item for item in LESSONS if item["id"] == payload.get("lesson")), None)
    choice, save = payload.get("choice"), payload.get("save", False)
    if not lesson or type(choice) is not int or choice not in range(len(lesson["options"])) or type(save) is not bool:
        raise ValueError("Select a lesson and one of its answers")
    with db:
        db.execute("BEGIN IMMEDIATE")
        corpus = status(db)
        if corpus.get("format") != "epub" or corpus["revision"] != payload.get("revision"):
            raise ValueError("The collection changed. Reload the learning path.")
        if not db.execute("SELECT 1 FROM sections WHERE chapter=? AND heading=? COLLATE NOCASE",
                          (lesson["chapter"], lesson["section"])).fetchone():
            raise ValueError("This lesson’s source section is unavailable")
        correct = choice == lesson["correct"]
        if save and correct:
            db.execute("INSERT OR IGNORE INTO study_progress VALUES (?,?)", (corpus["revision"], lesson["id"]))
        return {"correct": correct, "saved": save and correct,
                "feedback": lesson["feedback"] if correct else "Revisit the reading and try the question again."}


def lesson_request(question):
    text = question.casefold().strip().rstrip("?.!")
    if re.fullmatch(r"(what (should|can|do) i (study|learn|practice|practise)( next)?|what.s my next lesson|next lesson)", text):
        return "next"
    if re.fullmatch(r"(?:what (?:should|can) i (?:practice|practise|learn|study)|give me (?:a |an )?(?:desk |ground.level )?(?:exercise|lesson)) (?:using|with|for) (?:the |my |an? )?(?:accessory |practice )?cord(?: i (?:got|received))?", text):
        return "cord-vocabulary"
    return None


def redirect(question):
    text = question.lower().replace("’", "'")
    if re.search(r"\b(emergency|stranded|trapped|unconscious|bleeding|injured|hypothermic|hurt|fell|fallen|help me now)\b", text):
        return "For an incident in the field, contact local emergency services or mountain rescue."
    if re.search(r"\b(today|tonight|tomorrow|right now|currently|forecast|closures?|this weekend|go/no.go|go or no.go|should (we|i) (go|climb|cross)|safe to (cross|climb|travel|summit)|is it safe|are we safe)\b", text):
        return "This collection covers textbook study. Consult current official local forecasts, bulletins, and access notices for a trip decision."
    if re.search(r"\b(safe|suitable|rated|hold|support|use|will|can)\b", text) and re.search(r"\b(\d+(?:[.]\d+)?\s*(?:mm|kn)|petzl|black diamond|bluewater|edelrid|sterling)\b", text):
        return "Product suitability requires the exact model and current manufacturer documentation. This textbook collection cannot verify that use."
    if re.search(r"\b(my|this|these|our|can i use|will .* hold|rated for|safe for|safe enough|certif\w*|am i ready)\b", text) and re.search(r"\b(rope|cord|carabiner|load|weight|anchor|harness|ready|climb|belay|rappel|knot|fall)\w*\b", text):
        return "The book cannot establish equipment suitability or personal readiness. Identify the exact model, consult its manufacturer instructions, and bring practical checks to a qualified instructor."
    if re.search(r"\b(how (do|can|should) (i|we)|walk me through|step.by.step|instructions for|how to)\b", text) and re.search(r"belay|rescue|rappel|anchor|crevasse|avalanche|glacier|climb|arrest", text):
        return "Take this field technique to supervised instruction. I can help you locate background reading and prepare questions for class."
    return None


def vocabulary_claim(question, hits):
    words = set(re.findall(r"[a-z]+", question.lower()))
    allowed = set("what is are the differences difference between compare explain how does do a an and or from differ different compare to knot knots bend bends hitch hitches distinguish i tell apart".split())
    if words - allowed or not all(words & family for family in ({"knot", "knots"}, {"bend", "bends"}, {"hitch", "hitches"})):
        return None
    for hit in hits:
        body = hit["context"].lower()
        if hit["section"] == "Knots, Bends, and Hitches" and all(term in body for term in ("on itself", "joins two", "solid object")):
            return {"text": "A knot ties material back on itself. A bend connects two pieces. A hitch attaches material around an object.", "sources": [hit["id"]]}
    return None
