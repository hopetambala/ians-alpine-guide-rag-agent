"""Provider evidence and the study graph shared by the site and the tutor."""
from collections import defaultdict


WTC = "https://wildernesstravelcourse.org/the-course/"
WTC_FAQ = "https://wildernesstravelcourse.org/faq/"
WTC_TEXT = "https://wildernesstravelcourse.org/the-course/textbooks/"
IAG = "https://www.internationalalpineguides.com/intro-mountaineering"
SOURCE_NAMES = {WTC: "WTC course outline", WTC_FAQ: "WTC FAQ", WTC_TEXT: "WTC textbooks",
                IAG: "International Alpine Guides course outline"}


def fact(text, url):
    return {"text": text, "source": SOURCE_NAMES[url], "url": url}


PROVIDERS = {
    "wtc": {
        "title": "Wilderness Travel Course", "organization": "Sierra Club Angeles Chapter", "url": WTC,
        "facts": {
            "attendance": [fact("Graduation requires attending all 10 classroom sessions and all four outings, completing two experience trips afterward, and turning in the student card. Ask the group leader about missed sessions.", WTC_FAQ)],
            "compass": [fact("WTC requires a compass with the features used in class. Ask course staff which features to look for before purchasing one.", WTC_FAQ)],
            "requirements": [fact("WTC is for adults. Its FAQ gives a 12–14 mile hike with 3,000–4,000 feet of gain as a conditioning benchmark.", WTC_FAQ)],
            "instruction": [fact("Classroom and field sessions cover navigation, low-impact camping, backpacking food, scrambling and snow travel.", WTC)],
            "gear": [fact("WTC provides snowshoes. Students may not use ropes, crampons, ice axes or other technical climbing aids during the course.", WTC),
                     fact("The FAQ advises waiting for staff guidance before buying gear or clothing.", WTC_FAQ)],
            "reading": [fact("The textbook page lists the 10th edition and the WTC Student Handbook. The handbook contains the assignments.", WTC_TEXT),
                        fact("The FAQ still names the 8th edition. Confirm assigned pages against the current handbook.", WTC_FAQ)],
        },
    },
    "iag": {
        "title": "Introduction to Mountaineering", "organization": "International Alpine Guides", "url": IAG,
        "facts": {
            "requirements": [fact("IAG requires experience hiking off trail on uneven ground and very good to excellent fitness. It recommends prior backpacking experience and welcomes people without prior climbing experience.", IAG)],
            "instruction": [fact("The three-day course includes guide-led instruction in alpine navigation, rock movement, belaying, snow climbing, crampon use and ice-axe self-arrest.", IAG)],
            "gear": [fact("IAG supplies the ice axe, crampons, harness and helmet, along with tents and group camping equipment. Participants bring clothing and footwear. Confirm personal gear with the guide.", IAG)],
        },
    },
}

PATHS = {
    "general": ("first-steps", "cord-vocabulary", "map-contours", "compass-north", "pack-essentials",
                "camp-plan", "meal-plan", "field-experience", "bulletin-reading", "instructor-prep"),
    "wtc": ("first-steps", "map-contours", "compass-north", "pack-essentials", "camp-plan",
            "meal-plan", "water-treatment", "emergency-shelter", "first-aid-prep",
            "field-experience", "bulletin-reading", "wtc-snow", "instructor-prep"),
    "iag": ("first-steps", "field-experience", "map-contours", "compass-north", "pack-essentials",
            "camp-plan", "meal-plan", "bulletin-reading", "cord-vocabulary", "iag-snow", "instructor-prep"),
}

# Multiple parents are allowed. Course membership and prior knowledge are separate.
PREREQUISITES = {
    "map-contours": ("first-steps",),
    "compass-north": ("map-contours",),
    "pack-essentials": ("first-steps",),
    "camp-plan": ("pack-essentials",),
    "field-experience": ("first-steps",),
    "meal-plan": ("pack-essentials",),
    "water-treatment": ("meal-plan",),
    "emergency-shelter": ("camp-plan",),
    "first-aid-prep": ("pack-essentials",),
    "bulletin-reading": ("map-contours",),
    "wtc-snow": ("compass-north", "camp-plan", "bulletin-reading"),
    "iag-snow": ("field-experience", "cord-vocabulary"),
    "instructor-prep": ("first-steps",),
}


# These are suggested study materials. A desk check records a concept only.
STUDY_MATERIALS = {
    "cord-vocabulary": ("practice-cord",),
    "map-contours": ("map",),
    "compass-north": ("map", "compass"),
    "pack-essentials": ("pack",),
    "wtc-snow": ("clothing",),
}
FIELD_FOLLOWUP = {"first-steps", "cord-vocabulary", "compass-north", "bulletin-reading",
                  "wtc-snow", "iag-snow", "instructor-prep", "water-treatment", "emergency-shelter",
                  "first-aid-prep"}


def ensure_schema(db):
    """Seed project-authored prerequisites independently of book or learner revisions."""
    db.execute("""CREATE TABLE IF NOT EXISTS curriculum_edges (
        lesson TEXT NOT NULL, prerequisite TEXT NOT NULL, PRIMARY KEY (lesson, prerequisite))""")
    db.execute("CREATE TABLE IF NOT EXISTS curriculum_version (id INTEGER PRIMARY KEY)")
    db.execute("""CREATE TABLE IF NOT EXISTS curriculum_relations (
        lesson TEXT NOT NULL, relation TEXT NOT NULL, target TEXT NOT NULL,
        PRIMARY KEY (lesson, relation, target))""")
    if db.execute("SELECT 1 FROM curriculum_version WHERE id=4").fetchone() is None:
        from curriculum import LESSONS, REVIEW

        db.execute("DELETE FROM curriculum_edges")
        db.executemany("INSERT INTO curriculum_edges VALUES (?,?)",
                       [(child, parent) for child, parents in PREREQUISITES.items() for parent in parents])
        db.execute("DELETE FROM curriculum_relations")
        relationships = []
        for lesson in LESSONS:
            key = lesson["id"]
            relationships.append((key, "assesses_concept", REVIEW[key][0]))
            relationships.append((key, "reading_section", lesson["chapter"] + " · " + lesson["section"]))
            relationships.extend((key, "study_material", category) for category in STUDY_MATERIALS.get(key, ()))
            relationships.extend((key, "applies_to", goal) for goal, path in PATHS.items() if key in path)
            if key in FIELD_FOLLOWUP:
                relationships.append((key, "field_followup", "instructor"))
        db.executemany("INSERT INTO curriculum_relations VALUES (?,?,?)", relationships)
        db.execute("DELETE FROM curriculum_version")
        db.execute("INSERT INTO curriculum_version VALUES (4)")


def edges_for(db):
    edges = defaultdict(list)
    for lesson, prerequisite in db.execute("SELECT lesson,prerequisite FROM curriculum_edges ORDER BY lesson,prerequisite"):
        edges[lesson].append(prerequisite)
    return edges


def relations_for(db):
    relations = defaultdict(lambda: defaultdict(list))
    for lesson, relation, target in db.execute(
            "SELECT lesson,relation,target FROM curriculum_relations ORDER BY lesson,relation,target"):
        relations[lesson][relation].append(target)
    return relations


def course_overview(db, corpus, goal=None):
    from curriculum import path_for, recommended
    from learner import get_goal

    selected = get_goal(db) if goal is None else goal
    if selected not in PATHS:
        raise ValueError("Unknown course goal")
    lessons = {item["id"]: item for item in path_for(db, corpus)}
    courses = []
    for key, provider in PROVIDERS.items():
        ordered = [lessons[lesson_id] for lesson_id in PATHS[key]]
        suggestion = recommended(ordered, key)
        cards = [{field: lesson[field] for field in ("id", "title", "minutes", "goal", "chapter", "section",
                  "reading", "completed", "prerequisites", "unmet_prerequisites", "relations")} for lesson in ordered]
        courses.append({**provider, "id": key, "lessons": cards,
                        "recommended_lesson": suggestion["id"] if suggestion else None})
    return {"goal": selected, "revision": corpus.get("revision"), "courses": courses}


# Each entry has an original desk exercise and three checks of the same objective.
# Review variants are used only after an explicitly saved miss.
COURSE_UNITS = [
    dict(id="map-contours", title="Read the shape of a hill", chapter="5. Navigation and Communication",
         section="Contour Lines", minutes=8,
         visual={"title": "Watch the elevation change from 100 to 140 metres", "url": "/contour-interval.gif"}, goal="Read a contour interval from a printed map.",
         activity="Find the interval in a topographic map legend. On a sketch, label three adjacent contours at increasing elevations, using that interval. Circle the pair with closer spacing.",
         prompt="What is a contour interval?", concept="contour-interval", label="Reading a contour interval",
         checks=[
             ("A map has a 40-foot contour interval. What changes by 40 feet between neighboring contour lines?",
              ["Elevation", "Horizontal distance", "Compass bearing"], 0),
             ("Which part of a map gives the vertical step represented by neighboring contours?",
              ["The north arrow", "The contour interval", "The date of publication"], 1),
             ("From one contour to the next higher contour on a 20-meter-interval map, how much elevation changes?",
              ["One meter", "It depends on line spacing", "20 meters"], 2)],
         feedback="The contour interval gives the elevation difference. The spacing drawn on the page can change."),
    dict(id="compass-north", title="Find the two norths", chapter="5. Navigation and Communication",
         section="MAGNETIC DECLINATION", minutes=7, goal="Identify magnetic north and true north on a map diagram.",
         activity="On a map diagram, find the true-north and magnetic-north arrows. Label each on paper and record the map date. Bring the diagram to class for help using it with your compass.",
         prompt="What is declination?", concept="declination", label="Distinguishing true and magnetic north",
         checks=[
             ("Which two directions define magnetic declination?", ["North and east", "True north and magnetic north", "Uphill and downhill"], 1),
             ("Your diagram labels one arrow true north. Which other arrow forms the declination angle with it?",
              ["Magnetic north", "The route line", "The fall line"], 0),
             ("A friend asks what the declination diagram represents. What would you point to?",
              ["The map scale", "The height of the summit", "The angle between true and magnetic north"], 2)],
         feedback="Declination describes the angle between true north and magnetic north for a location and time."),
    dict(id="pack-essentials", title="Give each item a job", chapter="2. Clothing and Equipment", section="THE MOUNTAINEERS’ TEN ESSENTIALS",
         minutes=8, goal="Connect items in a sample pack to the needs they address.",
         activity="Make two columns on paper: a need and an item that can help meet it. Start with illumination and navigation. Use the reading to identify one gap in your example.",
         prompt="What does the chapter say about the Ten Essentials?", concept="pack-functions", label="Matching equipment to a need",
         checks=[
             ("Which item in your example supplies illumination?", ["A paper map", "A headlamp", "A compass"], 1),
             ("Which pair matches an item to its intended function?", ["Headlamp and illumination", "Map and insulation", "Compass and hydration"], 0),
             ("A packing list already has a lamp. Which different need could a topographic map help meet?", ["Nutrition", "Insulation", "Navigation"], 2)],
         feedback="Describe each item by the job it serves. This makes gaps easier to discuss when checking a list with the instructor."),
    dict(id="camp-plan", title="Compare two campsites", chapter="7. Protecting the Outdoors",
         section="2. TRAVEL AND CAMP ON DURABLE SURFACES", minutes=8, goal="Use surface durability as one consideration in a paper campsite comparison.",
         activity="Sketch two otherwise comparable, permitted sites: an established campsite and a patch of delicate vegetation. Write one question about local camping restrictions and explain which surface would incur less additional impact.",
         prompt="How should I select a campsite to minimize impact?", concept="surface-durability", label="Considering campsite impact",
         checks=[
             ("At two otherwise suitable and permitted sites, which choice usually adds less impact?", ["Pitch on delicate vegetation", "Make a new clearing", "Use the established durable site"], 2),
             ("Which question belongs in a low-impact campsite comparison?", ["Which site has more flowers to flatten?", "Which surface can withstand camping?", "Which has the newest plants?"], 1),
             ("A campsite looks durable. What local information still matters?", ["Whether camping there is permitted", "The color of your pack", "The name of your stove"], 0)],
         feedback="Surface durability and local camping rules both belong in the decision."),
    dict(id="field-experience", title="Describe your hiking experience", chapter="4. Conditioning", section="Components of Fitness",
         minutes=6, goal="Describe recent outings in terms a course leader can assess.",
         activity="List the distance, elevation gain, pack weight and terrain of a recent outing, using “unknown” where needed. Mark one demand of your chosen course you want to ask its staff about.",
         prompt="What does the chapter say about components of fitness?", concept="experience-account", label="Describing prior experience",
         checks=[
             ("Which note helps a provider discuss your experience?", ["I like the mountains", "My hike covered eight miles of uneven trail with a daypack", "I know the course name"], 1),
             ("Which details would help compare two outings?", ["Terrain and elevation gain", "The color of the sign", "A quiz score alone"], 0),
             ("You cannot recall an outing's distance. What should your note say?", ["A precise guess", "A friend's best distance", "Unknown, with the details you do remember"], 2)],
         feedback="A specific account gives the course leader evidence to discuss. Staff can clarify how your experience fits the outing."),
    dict(id="meal-plan", title="Build a sample trail menu", chapter="3. Camping, Food, and Water", section="Food",
         minutes=7, goal="Describe food, preparation and cleanup for one sample meal.",
         activity="Choose one meal you would enjoy on an overnight outing. List its ingredients, needed water, cooking equipment and packaging to carry out. Circle anything the group leader needs to confirm.",
         prompt="What does the book say about food for camping?", concept="meal-logistics", label="Accounting for meal logistics",
         checks=[
             ("Which note makes a menu more useful to the group?", ["The meal name alone", "Ingredients, water, equipment and waste", "The label color"], 1),
             ("A recipe needs boiling water. What should be reflected in your plan?", ["Cooking equipment and water needs", "A second dessert", "The compass model"], 0),
             ("What happens to a meal wrapper in your sample plan?", ["Leave it at camp", "Bury it near the tent", "Include it with the waste to carry out"], 2)],
         feedback="A practical menu accounts for how to prepare the meal and what must be carried out."),
    dict(id="water-treatment", title="Compare water-treatment methods",
         chapter="3. Camping, Food, and Water", section="WATER TREATMENT", minutes=7,
         goal="Identify a limitation to discuss when comparing water-treatment methods.",
         activity="Make a paper comparison of two methods from the reading. For each, record one condition or equipment constraint that could affect its use. Choose a question to ask at the WTC field demonstration.",
         prompt="What does the book say about water treatment methods?",
         sources=[fact("WTC includes drinking-water treatment during field instruction.", WTC)],
         concept="treatment-constraints", label="Comparing treatment constraints",
         checks=[
             ("Your paper comparison includes boiling. Which resource belongs in the comparison?",
              ["A compass bearing", "Available stove fuel", "The color of the water bottle"], 1),
             ("Which question helps your instructor explain differences between treatment methods?",
              ["How do cold or cloudy water conditions affect the method?",
               "Which system has the brightest label?", "Which one fits the class logo?"], 0),
             ("Your comparison lists two methods by name. Which detail makes the notes more useful?",
              ["A claim that either works everywhere", "The longest product name",
               "A limitation of each method from the assigned reading"], 2)],
         feedback="The reading identifies fuel, cold water and cloudiness as considerations. Bring the comparison to the field demonstration."),
    dict(id="emergency-shelter", title="Trace where the shelter goes",
         chapter="2. Clothing and Equipment", section="7. Shelter", minutes=6,
         goal="Identify whether a hypothetical party has its emergency shelter with it after leaving camp.",
         activity="Sketch a base camp and a day outing. Place every item on a sample shelter list at camp or with the day party. Use the reading to identify a gap. Write one question to take to the WTC shelter-building session.",
         prompt="What does the equipment chapter say about carrying emergency shelter on day trips?",
         sources=[fact("WTC field instruction includes building emergency shelters.", WTC)],
         concept="shelter-availability", label="Tracing shelter availability",
         checks=[
             ("A party's only tent stays at base camp while they go on a day hike. What gap does the sketch show?",
              ["No record of who bought the tent", "The tent color is missing", "The party has no shelter with it"], 2),
             ("Two items appear on a shelter list. What would tell you which is available on the outing?",
              ["The catalog price", "Who carries each item and where it goes", "The order of the names"], 1),
             ("Which question follows directly from a sketch that leaves all shelter at camp?",
              ["What shelter will travel with our day group?", "Whose pack is newest?", "What color is the campsite sign?"], 0)],
         feedback="An item left at camp is unavailable to the day party. Ask the instructor about the shelter the group will carry."),
    dict(id="first-aid-prep", title="Prepare a first-aid question for class",
         chapter="2. Clothing and Equipment", section="4. First Aid", minutes=6,
         goal="Locate the kit, the book reference and the person who can guide further training.",
         activity="Draw a sample pack and mark where its first-aid kit would be identifiable and accessible. Bookmark the first-aid chapter named in the reading. Write one question for your WTC instructor about the training an unfamiliar item calls for.",
         prompt="What does the equipment chapter say about preparing a first-aid kit?",
         sources=[fact("Basic wilderness first aid is part of WTC classroom instruction.", WTC)],
         concept="first-aid-resources", label="Locating first-aid learning resources",
         checks=[
             ("Which note gives the group a useful first-aid resource before an outing?",
              ["Where the labeled kit is carried and who can explain it", "The shop's opening hours", "The kit's price alone"], 0),
             ("You find an unfamiliar item while reviewing a kit list. What belongs in your study notes?",
              ["A guess about using the item", "A question about what training its use requires", "A claim that reading gives practical experience"], 1),
             ("Which resource does the equipment section direct you to for longer study?",
              ["A packing advertisement", "A route description", "The book's first-aid chapter"], 2)],
         feedback="Mark the kit location, bookmark the first-aid chapter and bring questions about its contents to your instructor."),
    dict(id="bulletin-reading", title="Check a bulletin’s time and area", chapter="20. Avalanche Safety", section="Consult Avalanche Forecasts",
         minutes=6, goal="Distinguish a regional bulletin from a route-specific decision.",
         activity="Draw three boxes on paper for issuer, covered area and validity period. Practice filling them from an official bulletin. Note what the bulletin cannot tell you about a particular slope and discuss that limit with course staff.",
         prompt="What does the chapter say about avalanche forecasts?", concept="bulletin-scope", label="Checking the scope of a bulletin",
         checks=[
             ("A bulletin is for a different area. Which detail needs checking before using it for trip research?", ["The page font", "The area's spelling only", "Official coverage and the validity period"], 2),
             ("A bulletin’s validity period ended yesterday. How should you label it in your notes?", ["Current for all slopes", "Expired; find the current official bulletin", "A new forecast"], 1),
             ("Which question still needs local judgment even after reading an area bulletin?", ["What area is named?", "Who issued it?", "What conditions apply on a particular slope?"], 2)],
         feedback="Record the official issuer, coverage and valid times. Local conditions and field decisions still require qualified judgment."),
    dict(id="wtc-snow", title="Prepare for WTC snow travel", chapter="16. Basic Snow and Ice Climbing",
         section="SNOWSHOES", minutes=6, goal="Identify the winter equipment WTC includes in its snow outing.",
         activity="Read the WTC course outline and find the snow-travel activities and equipment policy. List what the course supplies and write a question for the group leader about winter clothing.",
         prompt="Does WTC teach students to belay or use crampons?", sources=[fact("WTC provides snowshoes and prohibits technical climbing aids for student use during the course.", WTC)],
         concept="wtc-snow-scope", label="Recognizing WTC’s winter equipment policy",
         checks=[
             ("Which equipment does WTC provide for snow travel?", ["Ice axes", "Snowshoes", "Crampons"], 1),
             ("What belongs on a list of WTC field activities?", ["Roped glacier travel", "Ice climbing", "Snowshoe travel"], 2),
             ("Where should you confirm what is permitted at WTC snow camp?", ["WTC’s published policy and your group leader", "An unrelated climbing gear list", "A product advertisement"], 0)],
         feedback="WTC lists snowshoe travel and provides the snowshoes. Confirm your personal gear list with WTC staff."),
    dict(id="iag-snow", title="Take a snow-school question to your guide", chapter="Glossary", section="self-arrest",
         minutes=5, goal="Turn a technical term into a question for guided instruction.",
         activity="Read the glossary entry, then read IAG’s itinerary. Write down one observation you want your instructor to make when they teach the snow session. Keep this exercise on paper.",
         prompt="What does the IAG introduction to mountaineering course cover?", sources=[fact("IAG teaches crampon and ice-axe skills in its guided snow session.", IAG)],
         concept="iag-supervised-snow", label="Planning supervised snow instruction",
         checks=[
             ("Which action fits this desk lesson?", ["Stage a solo snow drill", "Assess a slope from a picture", "Prepare a question for supervised snow school"], 2),
             ("Where does IAG introduce the practical ice-axe exercises?", ["In the guided snow session", "In a home quiz", "During registration"], 0),
             ("You recognize a snow-school term. What additional evidence can a guide provide?", ["A website badge", "Observation and feedback during supervised practice", "An automatic summit guarantee"], 1)],
         feedback="Your guide can demonstrate skills and observe you during the field session. Bring your question to that session."),
]


def load_units():
    lessons, reviews = [], {}
    for unit in COURSE_UNITS:
        question, options, correct = unit["checks"][0]
        public = {k: v for k, v in unit.items() if k not in ("checks", "concept", "label")}
        lessons.append(dict(public, question=question, options=options, correct=correct))
        reviews[unit["id"]] = (unit["concept"], unit["label"], unit["checks"][1:])
    return lessons, reviews
