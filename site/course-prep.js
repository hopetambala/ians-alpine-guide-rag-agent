const byId = id => document.getElementById(id)
const labels = {requirements:"Before you register", instruction:"What you’ll learn", gear:"Equipment", reading:"Assigned reading", compass:"Compass requirement", attendance:"Attendance and graduation"}
let catalog

function add(parent, tag, text) {
  const node = document.createElement(tag)
  node.textContent = text
  parent.append(node)
  return node
}

function display(course) {
  for (const button of byId("choices").children) {
    button.setAttribute("aria-pressed", String(button.value === course.id))
  }
  byId("provider").textContent = course.organization
  byId("course-title").textContent = course.title
  const done = course.lessons.filter(lesson => lesson.completed).length
  byId("progress").textContent = done + " of " + course.lessons.length + " checks saved"
  const goal = byId("goal")
  goal.replaceChildren()
  goal.append(catalog.goal === course.id ? "This is your saved course goal. " : "To follow this course, select it as your goal in the field notebook. ")
  add(goal,"a","Open field notebook").href = "/companion"
  const list = byId("lessons")
  list.replaceChildren()
  const titles = new Map(course.lessons.map(item=>[item.id,item.title]))
  for (const lesson of course.lessons) {
    const item = add(list,"li","")
    if (lesson.id === course.recommended_lesson) add(item,"p","Recommended next").className="lesson-info"
    else if (lesson.completed) add(item,"p","Quiz passed").className="lesson-info"
    const title = add(item,"h4","")
    title.className="lesson-title"
    add(title,"a",lesson.title).href = "/#lesson-" + encodeURIComponent(lesson.id)
    add(item,"p",lesson.goal)
    const materials = lesson.relations.study_material || []
    if (materials.length) add(item,"p","Optional study materials · " + materials.map(name => name.replaceAll("-", " ")).join(", ")).className = "reading"
    const refs = add(item,"p","")
    refs.className="reading"
    if (lesson.reading) add(refs,"a",lesson.chapter + " · " + lesson.section).href=lesson.reading
    else refs.textContent = "Import the tenth-edition EPUB to open this reading."
    if (lesson.unmet_prerequisites.length && !lesson.completed) {
      add(item,"p","Start with " + lesson.unmet_prerequisites.map(id=>titles.get(id) || id).join(", ")).className="reading"
    }
  }
  const facts = byId("facts")
  facts.replaceChildren()
  for (const [category, group] of Object.entries(course.facts)) {
    add(facts,"h4",labels[category])
    for (const entry of group) {
      add(facts,"p",entry.text)
      const anchor = add(facts,"a",entry.source + " ↗")
      anchor.className="reference"
      anchor.href=entry.url
    }
  }
  byId("course").hidden = false
}

async function load() {
  try {
    const response = await fetch("/api/course-paths")
    if (!response.ok) throw Error("Could not load course paths")
    catalog = await response.json()
    for (const course of catalog.courses) {
      const button=add(byId("choices"),"button",course.id === "wtc" ? "Wilderness Travel Course" : "International Alpine Guides")
      button.value=course.id
      button.onclick=()=>{history.replaceState(null,"","#"+course.id);display(course)}
    }
    const selected=catalog.courses.find(c=>c.id===location.hash.slice(1)) || catalog.courses.find(c=>c.id===catalog.goal) || catalog.courses[0]
    display(selected)
    byId("status").hidden = true
  } catch {
    byId("status").textContent="The course list didn’t load. Refresh the page to try again."
  }
}
load()
