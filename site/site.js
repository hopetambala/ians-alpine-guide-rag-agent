const element = (id) => document.getElementById(id)
const question = element("question")
const answer = element("answer")
function append(parent, tag, text) {
  const node = document.createElement(tag)
  node.textContent = text
  parent.append(node)
  return node
}
async function initialize() {
  try {
    const response = await fetch("/api/status")
    if (!response.ok) throw Error()
    const {corpus, model} = await response.json()
    const names = {empty: "Empty collection · Import a PDF or load the demo.",
      demo: "Practice notebook · Original sample pages",
      book: "Freedom of the Hills · 10th edition"}
    element("status").textContent = names[corpus.kind] + (corpus.kind === "empty" ? "" :
      (model ? " · Local model enabled" : " · Evidence-only mode"))
    element("example").hidden = corpus.kind !== "demo"
  } catch {
    element("status").textContent = "The local guide could not be reached."
  }
}
element("example").addEventListener("click", () => {
  question.value = "How did Ian store his notebook?"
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
    const headings = {empty:"The collection is empty.", insufficient_evidence:"Insufficient evidence",
      evidence_only:"Retrieved passages", answered:"Study answer"}
    answer.replaceChildren()
    append(answer, "h3", headings[data.status])
    if (data.notice) append(answer, "p", data.notice)
    if (data.status === "insufficient_evidence") append(answer, "p", "Try a narrower question using terms from the text.")
    for (const claim of data.claims) append(answer, "p", claim.text + " [" + claim.sources.join(", ") + "]")
    for (const source of data.sources) {
      const block = append(answer, "blockquote", source.excerpt)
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
