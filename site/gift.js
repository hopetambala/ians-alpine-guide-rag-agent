// A return visit goes straight to the guide. The replay button stays available.
(() => {
  const cover = document.getElementById("gift-screen")
  const guide = document.getElementById("field-guide")
  const open = document.getElementById("unwrap-gift")
  const skip = document.getElementById("skip-gift")
  const replay = document.getElementById("replay-gift")
  const key = "ians-alpine-guide.gift-opened.v1"
  const motion = window.matchMedia?.("(prefers-reduced-motion: reduce)")
  let timer

  function reveal(moveFocus) {
    clearTimeout(timer)
    cover.hidden = true
    cover.classList.remove("unwrapping")
    guide.hidden = false
    open.disabled = false
    try { localStorage.setItem(key, "yes") } catch { /* Storage is optional. */ }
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
    if (location.hash && !cover.hidden) reveal(false)
  })

  let opened = false
  try { opened = localStorage.getItem(key) === "yes" } catch { /* File URLs may disable storage. */ }
  if (!opened && !location.hash) wrap(false)
})()
