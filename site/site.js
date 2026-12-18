const element = (id) => document.getElementById(id)
// Only the loopback site loads this script. The public invitation stays self-contained.
const navigation = document.querySelector(".site-head nav")
append(navigation, "a", "Lessons").href = "#path"
append(navigation, "a", "Study desk").href = "#desk"
const question = element("question")
const transcript = element("answer")
let context = null
let asking = false
function append(parent, tag, text) {
  const node = document.createElement(tag)
  node.textContent = text
  parent.append(node)
  return node
}
function citation(parent, label, url) {
  const reading = /^\/read\/[a-f0-9]{16}\/[1-9][0-9]*$/.test(url)
  let provider = false
  try { provider = new URL(url).protocol === "https:" } catch { /* A book reading is local. */ }
  if (!reading && !provider) return append(parent, "span", label)
  const link = append(parent, "a", label)
  Object.assign(link, {href:url, target:"_blank", rel:"noopener"})
  return link
}
function showVisual(parent, visual) {
  if (!visual) return
  const link = append(append(parent, "p", ""), "a", visual.title + " ↗")
  Object.assign(link, {href: visual.url, target: "_blank", rel: "noopener"})
}
let example = "What is a bight?"
async function initialize() {
  try {
    const response = await fetch("/api/status")
    if (!response.ok) throw Error()
    const {corpus, model} = await response.json()
    const names = {empty: "Import your ebook, a PDF, or the sample notebook to ask a question.",
      demo: "Sample notebook",
      book: "Imported PDF · Edition unverified"}
    element("status").textContent = names[corpus.kind] + (corpus.kind === "empty" ? "" :
      (model ? " · Local model enabled" : " · Answers show matching passages"))
    if (corpus.format === "epub") {
      element("status").textContent = corpus.chapters + " chapters · 10th edition · " +
        (model ? "On-device tutor" : "Book passages and guided lessons")
      element("start-session").hidden = false
    }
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
function askTutor(prompt) {
  if (asking) return
  question.value = prompt
  element("ask").requestSubmit()
}
element("start-session").onclick = () => askTutor("Start my lesson")
element("ask").addEventListener("submit", async (event) => {
  event.preventDefault()
  if (asking) return
  asking = true
  const prompt = question.value.trim()
  const turn = append(transcript, "article", "")
  append(turn, "h3", prompt)
  const answer = append(turn, "div", "Looking up the reading…")
  element("submit").disabled = true
  turn.scrollIntoView({block:"nearest"})
  try {
    const response = await fetch("/api/ask", {method: "POST",
      headers: {"Content-Type":"application/json"}, body: JSON.stringify({question: prompt, context})})
    const data = await response.json()
    if (!response.ok) throw Error(data.error || "Request failed.")
    context = data.context || null
    if (question.value.trim() === prompt) question.value = ""
    const headings = {lesson:"Your lesson", empty:"Add a book to get started", insufficient_evidence:"No clear answer in the readings",
      evidence_only:"Passages from the reading", answered:"Answer"}
    answer.replaceChildren()
    append(answer, "h3", headings[data.status])
    if (data.lesson) {
      append(answer, "p", data.lesson.review ? "Review " + data.lesson.review.concept.toLowerCase() + " with a new question." : data.lesson.goal)
      const go = append(answer, "a", data.lesson.title + " →")
      go.href = "#lesson-" + data.lesson.id
      go.onclick = () => { if (location.hash === go.hash) openFromHash(go.hash) }
    }
    if (data.notice) append(answer, "p", data.notice)
    if (data.redirect_url === "/companion") {
      append(answer, "a", "Find weather and advisories in your field notebook →").href = "/companion"
    }
    if (data.practice) {
      append(answer, "p", data.practice.prompt)
      append(answer, "p", data.practice.basis).className = "lesson-meta"
    }
    if (!data.notice && data.status === "insufficient_evidence") append(answer, "p", "Try a narrower question using terms from the text.")
    for (const claim of data.claims) append(answer, "p", claim.text + " [" + claim.sources.join(", ") + "]")
    if (data.figure) showVisual(answer, data.figure)
    showVisual(answer, data.visual || data.lesson?.visual)
    for (const source of data.sources) {
      const block = append(answer, "blockquote", source.source_type === "provider" && data.claims.length ? "" : source.excerpt)
      if (source.url) {
        citation(append(block, "cite", ""), [source.id, source.chapter, source.section].filter(Boolean).join(" · "), source.url)
        continue
      }
      const location = data.corpus.kind === "demo" ? "sample page" : "PDF page"
      const label = source.page_label && source.page_label !== String(source.pdf_page) ? " · label " + source.page_label : ""
      append(block, "cite", source.id + " · " + data.corpus.title + " · " + location + " " + source.pdf_page + label)
    }
    if (data.lesson?.reading) {
      if (!data.sources.some(source => source.url === data.lesson.reading)) {
        citation(answer, "Read “" + data.lesson.section + "” ↗", data.lesson.reading)
      }
      append(answer, "h4", "Try it at your desk")
      append(answer, "p", data.lesson.activity)
      addQuiz(answer, data.lesson, data.corpus.revision)
    } else if (data.study_lesson) {
      const button = append(answer, "button", "Practice · " + data.study_lesson.title)
      button.className = "text-button"
      button.onclick = () => askTutor("Teach me " + data.study_lesson.title)
    }
    if (context) {
      const more = append(answer, "button", "Give me an example")
      more.className = "text-button"
      const reading = context
      more.onclick = () => { if (!asking) { context = reading; askTutor("Can you give me an example?") } }
    }
  } catch (error) {
    context = null
    answer.textContent = "The guide couldn’t answer this question. " + error.message
  } finally {
    asking = false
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
  const list = element("lessons")
  list.replaceChildren()
  const pathway = new Set(course.pathway)
  const ordered = [...pathway].map(key => course.lessons.find(item => item.id === key)).filter(Boolean)
  const completed = ordered.filter(item => item.completed).length
  const goal = course.goal === "general" ? "General" : course.goal.toUpperCase()
  element("progress").textContent = goal + " · " + completed + " of " + ordered.length + " lessons completed"
  ordered.push(...course.lessons.filter(item => !pathway.has(item.id)))
  for (const [index, item] of ordered.entries()) {
    if (index === pathway.size && pathway.size && pathway.size < ordered.length) {
      append(list, "span", "More lessons").className = "lesson-divider"
    }
    const tab = append(list, "button", (index + 1) + ". " + item.title + (item.completed ? " ✓" : ""))
    tab.setAttribute("aria-current", String(id === item.id))
    tab.onclick = () => selectLesson(item.id)
  }
  if (list.scrollHeight > list.clientHeight) {
    const selected = list.querySelector("[aria-current=true]")
    list.scrollTop = selected.offsetTop - (list.clientHeight - selected.offsetHeight) / 2
  }
  panel.replaceChildren()
  append(panel, "p", lesson.minutes + " min · " + lesson.chapter).className = "lesson-meta"
  append(panel, "h3", lesson.title).tabIndex = -1
  append(panel, "p", lesson.goal)
  if (lesson.sources?.length) {
    append(panel, "h4", "From the course provider")
    for (const source of lesson.sources) {
      const note = append(panel, "p", source.text + " ")
      citation(note, source.source + " ↗", source.url)
    }
  }
  if (!lesson.reading) {
    append(panel, "p", "Import the tenth-edition EPUB to open this reading and its quiz.")
    return
  }
  if (lesson.review) append(panel, "p", "You saved this concept for review. Reread the section, then try a different question about " + lesson.review.concept.toLowerCase() + ".")
  const reading = append(panel, "a", (lesson.review ? "Reopen “" : "Read “") + lesson.section + "” ↗")
  reading.href = lesson.reading
  reading.target = "_blank"
  reading.rel = "noopener"
  showVisual(panel, lesson.visual)
  append(panel, "h4", "At your desk")
  append(panel, "p", lesson.activity)
  const ask = append(panel, "button", "Discuss this reading")
  ask.className = "text-button"
  ask.onclick = () => {
    askTutor("Teach me " + lesson.title)
  }
  addQuiz(panel, lesson, course.revision)
}

function addQuiz(parent, lesson, revision) {
  const quiz = lesson.review || lesson
  const id = lesson.id
  const form = append(parent, "form", "")
  form.className = "quiz"
  const group = append(form, "fieldset", "")
  append(group, "legend", quiz.question)
  for (const [index, option] of quiz.options.entries()) {
    const label = append(group, "label", "")
    const radio = append(label, "input", "")
    Object.assign(radio, {type:"radio", name:"choice", value:String(index), required:true})
    label.append(option)
  }
  const consent = append(form, "label", "")
  consent.className = "consent"
  const save = append(consent, "input", "")
  save.type = "checkbox"
  consent.append("Save my result on this computer and let me review missed questions")
  const submit = append(form, "button", "Check my answer")
  const feedback = append(form, "p", "")
  feedback.setAttribute("role", "status")
  feedback.className = "feedback"
  form.onsubmit = async event => {
    event.preventDefault()
    submit.disabled = true
    try {
      const response = await fetch("/api/check", {method:"POST", headers:{"Content-Type":"application/json"},
        body:JSON.stringify({lesson:id, choice:Number(new FormData(form).get("choice")), save:save.checked,
          remember_miss:save.checked, question_id:quiz.question_id || "initial",
          memory_version:lesson.memory_version, revision})})
      const data = await response.json()
      if (response.status === 409) {
        group.disabled = save.disabled = true
        submit.hidden = true
        feedback.textContent = data.error + " "
        const reload = append(feedback, "button", "Open the current question")
        reload.type = "button"
        reload.onclick = async () => {
          await loadPath()
          if (course) selectLesson(id)
        }
        return
      }
      if (!response.ok) throw Error(data.error || "Could not check the answer")
      if (data.saved) {
        group.disabled = save.disabled = true
        submit.hidden = true
        await loadPath()
        const notice = parent === panel ? panel.querySelector(".feedback") || append(panel, "p", "") : feedback
        notice.textContent = data.feedback + (data.correct ? " Quiz result saved." : " Saved for review.")
        if (course && (!data.correct || course.recommended_lesson)) {
          const next = append(notice, "button", data.correct ? "Continue studying →" : "Review this concept →")
          next.className = "text-button"
          next.type = "button"
          next.onclick = () => askTutor(data.correct ? "Start my lesson" : "Teach me " + lesson.title)
        }
        notice.scrollIntoView({block:"nearest"})
        return
      }
      feedback.textContent = data.feedback
      if (data.correct && course?.revision === revision) {
        const position = course.pathway.indexOf(id)
        const nextId = position >= 0 && course.pathway[position + 1]
        const nextLesson = course.lessons.find(item => item.id === nextId && item.reading)
        if (nextLesson) {
          const next = append(feedback, "button", "Continue to " + nextLesson.title + " →")
          next.className = "text-button"
          next.type = "button"
          next.onclick = () => askTutor("Teach me " + nextLesson.title)
        }
      }
    } catch (error) {
      feedback.textContent = error.message
    } finally { submit.disabled = false }
  }
}

function selectLesson(id) {
  const hash = "#lesson-" + id
  if (location.hash === hash) openFromHash(hash)
  else location.hash = hash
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
    if (active) showLesson(active)
    else if (!openFromHash(location.hash)) {
      showLesson(course.recommended_lesson || course.lessons[0].id)
      // The lesson list grows above these bookmarks after the initial fragment scroll.
      if (["#desk", "#agents"].includes(location.hash)) element(location.hash.slice(1)).scrollIntoView()
    }
  } catch {
    course = null
    panel.textContent = "The lessons didn’t load. Refresh the page to try again."
  }
}
loadPath()
