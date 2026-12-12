const element = (id) => document.getElementById(id)
const question = element("question")
const answer = element("answer")
function append(parent, tag, text) {
  const node = document.createElement(tag)
  node.textContent = text
  parent.append(node)
  return node
}
let example = "What is a bight?"
async function initialize() {
  try {
    const response = await fetch("/api/status")
    if (!response.ok) throw Error()
    const {corpus, model} = await response.json()
    const names = {empty: "Empty collection · Import your EPUB, PDF, or practice notebook.",
      demo: "Practice notebook · Original sample pages",
      book: "Freedom of the Hills · 10th edition"}
    element("status").textContent = names[corpus.kind] + (corpus.kind === "empty" ? "" :
      (model ? " · Local model enabled" : " · Evidence-only mode"))
    if (corpus.format === "epub") element("status").textContent = corpus.chapters + " chapters · 10th edition · Private EPUB"
    if (corpus.kind === "demo") example = "How did Ian store his notebook?"
    element("example").hidden = corpus.kind === "empty"
  } catch {
    element("status").textContent = "The local guide could not be reached."
  }
}
element("example").addEventListener("click", () => {
  question.value = example
  question.focus()
})
element("ask").addEventListener("submit", async (event) => {
  event.preventDefault()
  element("submit").disabled = true
  answer.textContent = "Looking up passages…"
  try {
    const response = await fetch("/api/ask", {method: "POST",
      headers: {"Content-Type":"application/json"}, body: JSON.stringify({question: question.value})})
    const data = await response.json()
    if (!response.ok) throw Error(data.error || "Request failed.")
    const headings = {lesson:"Recommended lesson", empty:"The collection is empty.", insufficient_evidence:"Insufficient evidence",
      evidence_only:"Retrieved passages", answered:"Study answer"}
    answer.replaceChildren()
    append(answer, "h3", headings[data.status])
    if (data.lesson) {
      append(answer, "p", data.lesson.goal)
      const go = append(answer, "a", data.lesson.title + " →")
      go.href = "#lesson-" + data.lesson.id
      go.onclick = () => { if (course) openFromHash(go.hash) }
    }
    if (data.notice) append(answer, "p", data.notice)
    if (!data.notice && data.status === "insufficient_evidence") append(answer, "p", "Try a narrower question using terms from the text.")
    for (const claim of data.claims) append(answer, "p", claim.text + " [" + claim.sources.join(", ") + "]")
    for (const source of data.sources) {
      const block = append(answer, "blockquote", source.excerpt)
      if (source.url) {
        const link = append(append(block, "cite", ""), "a", source.id + " · " + source.chapter + " · " + source.section)
        link.href = source.url
        link.target = "_blank"
        link.rel = "noopener"
        continue
      }
      const location = data.corpus.kind === "demo" ? "sample page" : "PDF page"
      append(block, "cite", source.id + " · " + data.corpus.title + " · " + location + " " + source.pdf_page)
    }
  } catch (error) {
    answer.textContent = "Could not complete the query. " + error.message
  } finally {
    element("submit").disabled = false
  }
})
initialize()

let course
let active
const panel = element("lesson")
element("instruction").append(" " + location.origin + "/llms.txt")

function showLesson(id) {
  active = id
  const lesson = course.lessons.find(item => item.id === id)
  element("lessons").replaceChildren()
  const completed = course.lessons.filter(item => item.completed).length
  element("progress").textContent = completed + " of " + course.lessons.length + " checks saved"
  for (const [index, item] of course.lessons.entries()) {
    const tab = append(element("lessons"), "button", (index + 1) + ". " + item.title + (item.completed ? " ✓" : ""))
    tab.setAttribute("aria-current", String(id === item.id))
    tab.onclick = () => { showLesson(item.id); panel.querySelector("h3").focus() }
  }
  panel.replaceChildren()
  append(panel, "p", lesson.minutes + " min · " + lesson.chapter).className = "lesson-meta"
  append(panel, "h3", lesson.title).tabIndex = -1
  append(panel, "p", lesson.goal)
  if (!lesson.reading) {
    append(panel, "p", "Import the tenth-edition EPUB to open this reading and its knowledge check.")
    return
  }
  const reading = append(panel, "a", "Read “" + lesson.section + "” ↗")
  reading.href = lesson.reading
  reading.target = "_blank"
  reading.rel = "noopener"
  append(panel, "h4", "At your desk")
  append(panel, "p", lesson.activity)
  const ask = append(panel, "button", "Discuss this reading")
  ask.className = "text-button"
  ask.onclick = () => {
    question.value = lesson.prompt
    question.focus()
    element("ask").requestSubmit()
  }
  const form = append(panel, "form", "")
  const group = append(form, "fieldset", "")
  append(group, "legend", lesson.question)
  for (const [index, option] of lesson.options.entries()) {
    const label = append(group, "label", "")
    const radio = append(label, "input", "")
    Object.assign(radio, {type:"radio", name:"choice", value:String(index), required:true})
    label.append(option)
  }
  const consent = append(form, "label", "")
  consent.className = "consent"
  const save = append(consent, "input", "")
  save.type = "checkbox"
  consent.append("Save this knowledge check on this computer")
  const submit = append(form, "button", "Check my answer")
  const feedback = append(form, "p", "")
  feedback.setAttribute("role", "status")
  feedback.className = "feedback"
  form.onsubmit = async event => {
    event.preventDefault()
    submit.disabled = true
    try {
      const response = await fetch("/api/check", {method:"POST", headers:{"Content-Type":"application/json"},
        body:JSON.stringify({lesson:id, choice:Number(new FormData(form).get("choice")), save:save.checked, revision:course.revision})})
      const data = await response.json()
      if (!response.ok) throw Error(data.error || "Could not check the answer")
      if (data.saved) {
        lesson.completed = true
        if (active === id) {
          showLesson(id)
          const updated = panel.querySelector(".feedback")
          updated.textContent = data.feedback + " Knowledge check saved."
          updated.tabIndex = -1
          updated.focus()
          return
        }
      }
      feedback.textContent = data.feedback
    } catch (error) {
      feedback.textContent = error.message
    } finally { submit.disabled = false }
  }
}

function openFromHash(hash) {
  const id = hash.replace(/^#lesson-/, "")
  if (course?.lessons.some(l => l.id === id)) {
    showLesson(id)
    panel.querySelector("h3").focus()
    return true
  }
  return false
}
window.addEventListener("hashchange", () => openFromHash(location.hash))

async function loadPath() {
  try {
    const response = await fetch("/api/lessons")
    if (!response.ok) throw Error()
    course = await response.json()
    if (!openFromHash(location.hash)) showLesson((course.lessons.find(item => !item.completed) || course.lessons[0]).id)
  } catch {
    panel.textContent = "The learning path could not be loaded. Reload to try again."
  }
}
loadPath()
