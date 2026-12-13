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


# Each lesson currently assesses one concept. Stable concept IDs keep memory tied
# to the learning objective even if the title or display order changes.
REVIEW = {
    "first-steps": ("observed-technique", "Getting feedback on technique", [
        ("You can explain a movement from memory. What would help you check how you perform it?",
         ["Read the chapter again", "Ask an instructor to watch you try it", "Time how fast you describe it"], 1),
        ("Which note describes feedback on a physical skill?",
         ["I finished the chapter", "I remembered the name", "My instructor watched and corrected my movement"], 2),
    ]),
    "cord-vocabulary": ("bight", "Recognizing a bight", [
        ("You draw a U in the middle of a loose cord. Where is the bight?",
         ["At the folded middle", "At the loose tip you move", "At the other tip"], 0),
        ("Which sketch would you label “bight”?",
         ["A dot marking one free end", "An arrow along a straight strand", "A strand folded back alongside itself"], 2),
    ]),
    "instructor-prep": ("request-observation", "Asking for supervised feedback", [
        ("You are preparing a question for class. Which one asks for feedback an instructor can actually give?",
         ["Does finishing the quiz certify me?", "Will reading alone settle this?", "Could you watch my attempt and point out one improvement?"], 2),
        ("Which follow-up would help after a classroom demonstration?",
         ["Can you observe me trying it?", "Can I count watching as a practical assessment?", "How many pages should I memorize?"], 0),
    ]),
}


def path_for(db, corpus):
    revision = corpus.get("revision")
    completed = {r[0] for r in db.execute("SELECT lesson FROM study_progress WHERE revision=?", (revision,))}
    memory = {r["concept"]: r for r in db.execute("SELECT * FROM concept_memory WHERE revision=?", (revision,))}
    lessons = []
    for i, lesson in enumerate(LESSONS):
        row = db.execute("SELECT id FROM sections WHERE chapter=? AND heading=? COLLATE NOCASE ORDER BY id LIMIT 1",
                         (lesson["chapter"], lesson["section"])).fetchone()
        reading = f"/read/{revision}/{row[0]}" if row else None
        concept, label, variants = REVIEW[lesson["id"]]
        state = memory.get(concept)
        review = None
        if state and state["variant"] is not None:
            variant = state["variant"]
            question, options, _ = variants[variant]
            review = {"question_id": f"review-{variant}", "concept": label, "question": question, "options": options}
        lessons.append({**{k: v for k, v in lesson.items() if k not in ("correct", "feedback")},
                        "reading": reading, "completed": lesson["id"] in completed, "review": review,
                        "memory_version": state["version"] if state else 0,
                        "prerequisite": LESSONS[i-1]["id"] if i else None})
    return lessons


def recommended(lessons):
    readable = [lesson for lesson in lessons if lesson["reading"]]
    return (next((lesson for lesson in readable if lesson["review"]), None)
            or next((lesson for lesson in readable if not lesson["completed"]), None)
            or next(iter(readable), None))


def learning_path(db, corpus):
    lessons = path_for(db, corpus)
    suggestion = recommended(lessons)
    return {"revision": corpus.get("revision"), "lessons": lessons,
            "recommended_lesson": suggestion["id"] if suggestion else None}


class StaleCheck(ValueError):
    pass


def check(db, payload):
    from guide import status
    lesson = next((item for item in LESSONS if item["id"] == payload.get("lesson")), None)
    choice = payload.get("choice")
    save, remember = payload.get("save", False), payload.get("remember_miss", False)
    if not lesson or type(choice) is not int or type(save) is not bool or type(remember) is not bool:
        raise ValueError("Select a lesson and one of its answers")
    with db:
        db.execute("BEGIN IMMEDIATE")
        corpus = status(db)
        revision = corpus.get("revision")
        if corpus.get("format") != "epub" or revision != payload.get("revision"):
            raise ValueError("The collection changed. Reload the learning path.")
        current = next(item for item in path_for(db, corpus) if item["id"] == lesson["id"])
        if not current["reading"]:
            raise ValueError("This lesson’s source section is unavailable")
        concept, label, variants = REVIEW[lesson["id"]]
        version = current["memory_version"]
        expected = payload.get("memory_version")
        question_id = payload.get("question_id", "initial")
        if (remember or question_id != "initial" or expected is not None) and type(expected) is not int:
            raise ValueError("Include the memory_version from the lesson")
        if expected is not None and expected != version:
            raise StaleCheck("This knowledge check has changed. Reload the lesson for the current question.")
        review = current["review"]
        active_variant = None
        if question_id == "initial":
            options, answer = lesson["options"], lesson["correct"]
        elif review and question_id == review["question_id"]:
            active_variant = int(question_id.split("-")[1])
            _, options, answer = variants[active_variant]
        else:
            raise ValueError("Unknown or inactive review question")
        if choice not in range(len(options)):
            raise ValueError("Select an available answer")

        correct = choice == answer
        saved = save and (correct or remember)
        if saved and correct:
            db.execute("INSERT OR IGNORE INTO study_progress VALUES (?,?)", (revision, lesson["id"]))
        # A legacy completion can coexist with an outstanding follow-up. Only an
        # answer to the displayed follow-up can resolve an existing review.
        if saved and (not correct or active_variant is not None or (expected is not None and not review)):
            variant = None
            if not correct:
                variant = 0 if active_variant is None else (active_variant + 1) % len(variants)
            db.execute("""INSERT INTO concept_memory(revision,concept,variant,version) VALUES (?,?,?,?)
                          ON CONFLICT(revision,concept) DO UPDATE SET variant=excluded.variant,version=excluded.version""",
                       (revision, concept, variant, version + 1))
        updated = next(item for item in path_for(db, corpus) if item["id"] == lesson["id"])
        feedback = lesson["feedback"] if correct else f"Revisit “{lesson['section']}” and look for the idea behind this check. Focus on {label.lower()}."
        return {"correct": correct, "saved": saved, "feedback": feedback, "lesson": updated}


def lesson_request(question):
    text = question.casefold().strip().rstrip("?.!")
    if re.fullmatch(r"(what (should|can|do) i (study|learn|practice|practise|review)( next)?|what.s my next lesson|next lesson)", text):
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
