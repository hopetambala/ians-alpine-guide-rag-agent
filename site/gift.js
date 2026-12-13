// A return visit goes straight to the guide. The replay button stays available.
(() => {
  const cover = document.getElementById("gift-screen")
  const guide = document.getElementById("field-guide")
  const open = document.getElementById("unwrap-gift")
  const skip = document.getElementById("skip-gift")
  const replay = document.getElementById("replay-gift")
  const openedKey = "ians-alpine-guide.gift-opened.v1"
  const motion = window.matchMedia?.("(prefers-reduced-motion: reduce)")
  let timer
  let bookKey
  const downloads = Array.from(document.querySelectorAll("[data-download-book]"))
  const downloadStatuses = Array.from(document.querySelectorAll("[data-download-status]"))

  function readCard() {
    const fields = new URLSearchParams(location.hash.slice(1))
    if (!fields.has("book")) return false
    const values = fields.getAll("book")
    // Remove the personal fragment before navigating anywhere. Keep it only in this tab's memory.
    try {
      history.replaceState(null, "", location.pathname + location.search)
    } catch {
      location.replace("#")
    }
    const validKey = values.length === 1 && values[0].length === 43 && /^[A-Za-z0-9_-]{42}[AEIMQUYcgkosw048]$/.test(values[0])
    bookKey = validKey ? values[0] : undefined
    document.querySelectorAll("[data-card-unlocked], [data-download-book]").forEach(node => { node.hidden = !validKey })
    const instructions = document.querySelectorAll("[data-card-instructions]")
    instructions.forEach(node => { node.hidden = validKey })
    if (!validKey) instructions[0].textContent = "Scan your personal printed gift card again to open the EPUB download. Save the book on your study computer."
    downloadStatuses.forEach(status => { status.textContent = "" })
    return true
  }

  let downloadInProgress = false
  for (const button of downloads) {
    button.addEventListener("click", async () => {
      if (!bookKey || downloadInProgress) return
      downloadInProgress = true
      downloads.forEach(control => { control.disabled = true })
      downloadStatuses.forEach(status => { status.textContent = "" })
      const status = button.closest("section").querySelector("[data-download-status]")
      status.textContent = "Preparing your EPUB…"
      try {
        await window.downloadGiftBook(bookKey)
        status.textContent = "Your download has started. Save the EPUB on your study computer."
      } catch {
        status.textContent = "The download didn’t start. Check your internet connection and try again, or rescan your printed card."
      } finally {
        downloadInProgress = false
        downloads.forEach(control => { control.disabled = false })
      }
    })
  }

  function reveal(moveFocus) {
    clearTimeout(timer)
    cover.hidden = true
    cover.classList.remove("unwrapping")
    guide.hidden = false
    open.disabled = false
    try { localStorage.setItem(openedKey, "yes") } catch { /* Storage is optional. */ }
    if (moveFocus) document.getElementById("guide-title").focus()
  }

  function wrap(moveFocus) {
    clearTimeout(timer)
    guide.hidden = true
    cover.hidden = false
    cover.classList.remove("unwrapping")
    open.disabled = false
    if (moveFocus) {
      window.scrollTo(0, 0)
      open.focus()
    }
  }

  function unwrap() {
    if (open.disabled) return
    if (motion?.matches) { reveal(true); return }
    open.disabled = true
    cover.classList.add("unwrapping")
    // The CSS sequence ends with the book's title still visible before the reveal.
    timer = setTimeout(() => reveal(true), 1400)
  }

  open.addEventListener("click", unwrap)
  const prompt = document.getElementById("setup-prompt")
  const copy = document.getElementById("copy-prompt")
  const copyStatus = document.getElementById("copy-status")
  copy.hidden = false
  copy.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(prompt.value)
      copyStatus.textContent = "Copied. Paste it into your chat."
    } catch {
      // Clipboard access varies on local files, older browsers, and restricted devices.
      prompt.focus()
      prompt.select()
      prompt.setSelectionRange(0, prompt.value.length)
      copyStatus.textContent = "Prompt selected. Use your device’s Copy command, then paste into your chat."
    }
  })
  skip.addEventListener("click", () => reveal(true))
  replay.addEventListener("click", () => wrap(true))
  document.addEventListener("keydown", event => {
    if (event.key === "Escape" && !cover.hidden) reveal(true)
  })
  window.addEventListener("hashchange", () => {
    if (readCard()) { wrap(true); return }
    if (location.hash && !cover.hidden) reveal(false)
  })

  let opened = false
  try { opened = localStorage.getItem(openedKey) === "yes" } catch { /* File URLs may disable storage. */ }
  if (readCard() || (!opened && !location.hash)) wrap(false)
})()
