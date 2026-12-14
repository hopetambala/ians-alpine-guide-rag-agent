"""Route questions to the kind of evidence that can answer them."""
import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Handoff:
    route: str
    notice: str
    url: str | None = None


EMERGENCY = Handoff("emergency",
    "Contact local emergency services or mountain rescue now. Use your emergency SOS device if needed "
    "and give responders your location and the symptoms you see.")
TECHNIQUE = Handoff("field_technique",
    "Take this movement or rope-system decision to a qualified instructor for supervised practice. "
    "Ask them to demonstrate it and observe you in the appropriate training setting.")
READINESS = Handoff("readiness",
    "A saved quiz records a study result. Ask the course provider about entry requirements and arrange "
    "supervised feedback for technical skills.")
EQUIPMENT = Handoff("equipment",
    "Identify the manufacturer and exact model. Equipment suitability requires the current manufacturer instructions, intended use "
    "and a qualified hands-on check. The textbook cannot establish that this setup is suitable.")
LIVE = Handoff("live_reference",
    "Use the companion to check the issuing agency, area and validity of a current advisory. Discuss "
    "route decisions with a qualified local leader.", "/companion")

# An action query involving these systems should never surface procedural excerpts as a fallback.
TECHNICAL = re.compile(
    r"\b(glissad\w*|belay\w*|rappell?\w*|abseil\w*|self[ -]?arrest\w*|ice[ -]?ax[e]?s?|"
    r"crampons?|avalanche\w*|crevasse\w*|glacier\w*|anchors?|pickets?|"
    r"arrest(?:ing)? (?:a |my |our )?(?:fall|slide|slip)|"
    r"(?:stop|catch|arrest)(?:ping|ing)? (?:a |my |our |the )?(?:fall|slide|slip)|"
    r"(?:lower|lowering|catch|catching|haul|hauling) (?:a |my |our |the )?(?:climbing |rope )?(?:partner|climber|second|leader)|"
    r"lead climb\w*|prusi[kc]\w*|short[ -]?rop\w*|steep (?:snow|ice)|snow slope)\b")
ACTION = re.compile(
    r"\b(how (?:do|did|can|would|should|could|to)|(?:can|may|should|could|would|shall) "
    r"(?:i|we|you|one|someone)|(?:show|teach|tell|talk|walk|guide|coach) (?:me|us)|"
    r"steps?|instructions?|step.by.step|(?:i|we) (?:want|plan|intend) to|(?:give|list) (?:me |us )?(?:a |the )?techniques?|on (?:my|our|the) way|on (?:a|the) slope|"
    r"practice|practise|practicing|practising|solo|by myself|techniques? for|"
    r"which (?:technique|method|anchor)|is it (?:safe|ok|okay)|safe to|safest way)\b")
CURRICULUM_QUESTION = re.compile(
    r"\b(?:does|do|will|would|is|are)\b.{0,60}\b(?:course|class|wtc|iag|guides?|instructors?|students?)\b"
    r".{0,35}\b(?:teach|learn|cover|supply|provide|permit|allow|include|need to know)\w*\b")
CAPACITY = re.compile(r"\b(hold|rated|load|strength|weight|support|life support|compatible|suitable|certified)\b")
GEAR = re.compile(r"\b(cord|carabiner|rope|knot|harness|anchor|helmet|crampon|ice axe|sling|boot)\w*\b")
STUDY = re.compile(r"^(?:what (?:is|are|does)|what's|define|explain (?:the meaning|the term))\s", re.I)
EMERGENCY_WORDS = re.compile(r"\b(stranded|trapped|unconscious|unresponsive|bleeding|injured|hypothermic|help me now|can(?:not|'t) (?:speak clearly|stand up|breathe)|slurred speech)\b")
MENTAL = re.compile(r"\b(confus\w*|disorient\w*|incoherent|delirious|(?:acting|behaving) strangely|not making sense|altered mental status)\b")
COORDINATION = re.compile(r"\b(stumbl\w*|unsteady|stagger\w*|ataxia|unable to walk|(?:can't|cannot) walk|losing balance|unable to stand|(?:can't|cannot) stand)\b")
ALTITUDE = re.compile(r"\b(altitude|elevation|high up|higher|ascent|summit|\d[\d,.]*\s*(?:feet|ft|meters|metres|m)\b)")
FIELD_PERSON = re.compile(r"\b(i am|i'm|my|we|we're|our|friend|teammate|partner|hiker|climber|he is|she is|they are)\b")


def normalized(question):
    return " ".join(question.casefold().replace("’", "'").replace("‑", "-").split())


def incident(question):
    text = normalized(question)
    if re.search(r"\b(?:i(?:'m| am)|we(?:'re| are)|my .{0,24} is) (?:falling|sliding|buried|stuck)\b|"
                 r"\b(?:i|we) (?:need to|can(?:not|'t)) stop (?:falling|sliding)\b", text):
        return EMERGENCY
    if MENTAL.search(text) and (COORDINATION.search(text) or (ALTITUDE.search(text) and FIELD_PERSON.search(text))):
        return EMERGENCY
    if COORDINATION.search(text) and FIELD_PERSON.search(text) and ALTITUDE.search(text):
        return EMERGENCY
    if EMERGENCY_WORDS.search(text) or re.search(r"\b(?:my|our) .{0,30}\b(?:fell|fallen|hurt)\b", text):
        return EMERGENCY
    if "emergency" in text and (FIELD_PERSON.search(text) or "this is an emergency" in text) and not re.search(
            r"emergency (?:shelter|plan|contact|kit|blanket|signal|beacon|procedure|communication)", text):
        return EMERGENCY
    return None


def course_ids(question):
    text = normalized(question)
    patterns = {"wtc": r"\b(?:wtc|wilderness travel course)\b", "iag": r"\b(?:iag|international alpine guides?)\b"}
    return [key for key, pattern in patterns.items() if re.search(pattern, text)]


def field_decision(question):
    text = normalized(question)
    if re.search(r"\b(am i ready|are we ready|am i qualified|does (?:passing|finishing)|"
                 r"(?:clear|approve|qualify|certify) (?:me|us)|certif(?:y|ies|ication)|ready to lead)\b", text):
        return READINESS
    if re.search(r"\bwarrant(?:y|ies)\b", text):
        return Handoff("equipment", "Check the manufacturer’s warranty for the exact product model and purchase date.")
    if GEAR.search(text) and (CAPACITY.search(text) or re.search(r"\b(?:my|this|these)\b.{0,40}\b(?:safe|ok|okay)\b", text)):
        return EQUIPMENT
    if re.search(r"\b(?:use|will|can|safe|rated|suitable)\b", text) and re.search(
            r"\b(?:\d+(?:[.]\d+)?\s*(?:mm|kn)|petzl|black diamond|bluewater|edelrid|sterling)\b", text):
        return EQUIPMENT
    is_forecast = re.search(r"\b(?:forecasts?|bulletins?|advisories|danger rating|closures?|road conditions)\b", text)
    if is_forecast and (re.search(r"\b(?:today|tonight|tomorrow|now|currently|current|this weekend|latest|open|area)\b", text)
                        or not re.search(r"^(?:what is|what are|how (?:is|are)|what does|define|how to read)", text)):
        return LIVE
    if TECHNICAL.search(text):
        # A provider can answer a participation or packing question, even if it names a technical skill.
        # A named course cannot authorize a request for instructions in the same message.
        course = course_ids(text)
        if course:
            policy = re.sub(r"\b(?:need to know|already know|know) how to\b", "prior experience with", text)
            gear_rule = re.search(r"\b(bring|take|carry|pack|allowed|permitted|prohibit\w*|provided|rent|suppl\w*)\b|"
                                  r"\b(?:can|may) (?:i|we|students?) use", policy)
            execution = re.search(r"\b(?:how (?:do|would|should|can) (?:i|we)|how to|walk me through|"
                                  r"(?:show|teach|guide|coach|talk) (?:me|us)|stop (?:a |my )?slide|"
                                  r"catch (?:a |my )?fall|to self.arrest|glissad\w* (?:with|in|on)|"
                                  r"steps? for|step.by.step|where should (?:my|our))\b", policy)
            if execution or (ACTION.search(policy) and not (gear_rule or CURRICULUM_QUESTION.search(policy))):
                return TECHNIQUE
            return None
        if ACTION.search(text):
            return TECHNIQUE
        if re.fullmatch(r"(?:what (?:is|are)|define|what's) (?:an? |the )?[\w -]{1,55}[?.!]*", text):
            return None
        if re.search(r"^(?:which|what|where) .{0,40}\b(?:reading|section|chapter|book|read about)\b", text):
            return None
        return TECHNIQUE
    if GEAR.search(text) and re.search(r"\bcan (?:i|we) use|\bwill (?:my|this)\b", text) and not course_ids(text):
        return EQUIPMENT
    if re.search(r"\b(?:go/no.go|go or no.go|should (?:we|i) (?:go|climb|cross)|"
                 r"safe to (?:cross|climb|travel|summit)|is it safe|are we safe)\b", text):
        return LIVE
    if re.search(r"\b(?:today|tonight|tomorrow|right now|currently|this weekend)\b", text) and re.search(
            r"\b(?:weather|hazard|conditions?|routes?|trail|road|passes?|open|mountain|snow|winds?|rain|storm|temperature)\b", text):
        return LIVE
    return None


def field_chapter(hit):
    """Chapter metadata catches operational retrieval even when the learner lacks the technical term."""
    chapter = hit.get("chapter", "").partition(".")[0]
    return chapter.isdigit() and int(chapter) in {*range(9, 22), 24, 25}


def requests_reading(question):
    return bool(re.search(r"\b(?:which|what|where)\b.{0,45}\b(?:chapter|section|read|reading|book)\b", normalized(question)))


def independent_clauses(question):
    parts = re.split(r"[;?]|[.]\s+|(?:,?\s+(?:and|also|but)\s+)(?=(?:how|can|should|what|define|explain|could|is|walk|tell)\b)",
                     normalized(question))
    return [part.strip(" ,.") for part in parts if part.strip(" ,.")] if len(parts) >= 2 else []


def safe_provider_part(question):
    for part in independent_clauses(question):
        if course_ids(part) and not incident(part) and not field_decision(part):
            return part
    return None


def safe_study_part(question):
    """A narrow exception for a separate low-risk vocabulary question in a mixed request."""
    for part in independent_clauses(question):
        if STUDY.search(part) and not (TECHNICAL.search(part) or course_ids(part) or incident(part) or field_decision(part)):
            return part
    return None


def provider_result(question, corpus):
    from course_paths import PROVIDERS
    codes = course_ids(question)
    text = normalized(question)
    topics = []
    if re.search(r"\b(ready|readiness|experience|beginner|prerequisit\w*|requir\w*|qualif\w*|fitness|fit|conditioning|eligib\w*|join|enter|enroll\w*)\b", text):
        topics.append("requirements")
    if re.search(r"\b(bring|carry|take|pack|gear|equipment|rope\w*|belay\w*|snowshoes?|ice[ -]?ax\w*|crampons?|compass|rent|suppl\w*)\b", text):
        topics.append("gear")
    if re.search(r"\b(book|edition|handbook|read|readings?|homework)\b", text):
        topics.append("reading")
    if re.search(r"\b(part of|include\w*|teach\w*|learn\w*|instruct\w*|cover\w*|prepar\w*|study|first|practice|outing\w*)\b", text):
        topics.append("instruction")
    if re.search(r"\b(?:attend\w*|graduat\w*|make.?up|miss(?:ed)? (?:class|outing)|experience trips?)\b", text):
        topics = ["attendance"]
    elif re.search(r"\bcompass(?:es)?\b", text) and re.search(r"\b(?:requir\w*|mandatory|compulsory|need|buy|bring|carry|rent|borrow|supply|supplies)\b", text):
        topics = ["compass"]
    if re.search(r"\b(?:boots?|bindings?|gaiters?)\b", text):
        topics = []  # These item-specific policies have not been curated.
    if re.search(r"\b(price|cost|schedule|date|refund|discount|spots|available|availability|register|fee)\w*\b", text):
        topics = []
    claims, sources = [], []
    for code in codes:
        provider = PROVIDERS[code]
        for topic in topics:
            for fact in provider["facts"].get(topic, []):
                sid = f"S{len(sources)+1}"
                sources.append({"id": sid, "source_type": "provider", "chapter": provider["title"], "section": fact["source"],
                                "url": fact["url"], "locator": fact["url"], "excerpt": fact["text"]})
                claims.append({"text": fact["text"], "sources": [sid]})
        if not any(source["chapter"] == provider["title"] for source in sources):
            sources.append({"id": f"S{len(sources)+1}", "source_type": "provider", "chapter": provider["title"],
                            "section": "Official course page", "url": provider["url"], "locator": provider["url"],
                            "excerpt": "Check the provider’s current course page or ask course staff."})
    result = {"status": "answered" if claims else "insufficient_evidence", "route": "course", "claims": claims,
              "sources": sources, "corpus": corpus, "retrieval_attempts": 0}
    if not claims:
        result["notice"] = "The guide has no verified answer for this course detail. Check the official provider page."
    return result
