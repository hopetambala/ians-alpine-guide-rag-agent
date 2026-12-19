// The invitation opens like a gift. The local study desk remembers returning readers.
(async () => {
  const cover = document.getElementById("gift-screen")
  const guide = document.getElementById("field-guide")
  const open = document.getElementById("unwrap-gift")
  const tag = document.getElementById("pull-tag")
  const instrument = tag.closest(".compass-instrument")
  const skip = document.getElementById("skip-gift")
  const invitation = document.body.hasAttribute("data-invitation")
  const openedKey = "ians-alpine-guide.gift-opened.v1"
  const motion = window.matchMedia?.("(prefers-reduced-motion: reduce)")
  const opening = new URLSearchParams(location.search).get("opening") ?? document.body.dataset.opening
  const panoramic = opening === "panorama"
  if (panoramic) cover.classList.add("panorama-opening")
  const stage = cover.querySelector(".compass-stage")
  const pause = document.getElementById("compass-motion")
  const moving = [...stage.querySelectorAll(".compass-bezel, .compass-needle, .parcel-tag")]
  pause.addEventListener("click", () => {
    const stopped = stage.classList.toggle("still")
    pause.title = stopped ? "Resume compass" : "Pause compass"
    pause.setAttribute("aria-label", pause.title)
  })
  function syncVisibility() {
    stage.classList.toggle("away", document.hidden)
  }
  document.addEventListener("visibilitychange", syncVisibility)
  syncVisibility()
  let flight
  let bookKey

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
    return true
  }

  function clearFlight() {
    resetTug()
    if (!flight) return
    flight.getAnimations().forEach(animation => animation.cancel())
    flight.remove()
    flight = undefined
  }

  function reveal(moveFocus) {
    clearFlight()
    cover.hidden = true
    moving.forEach(part => part.style.removeProperty("transform"))
    cover.classList.remove("unwrapping", "panorama-landing")
    guide.hidden = false
    open.disabled = false
    if (!invitation) {
      try { localStorage.setItem(openedKey, "yes") } catch { /* Storage is optional. */ }
    }
    if (moveFocus) {
      window.scrollTo(0, 0)
      document.getElementById("guide-title")?.focus({ preventScroll: true })
    }
  }

  function wrap(moveFocus) {
    clearFlight()
    guide.hidden = true
    cover.hidden = false
    cover.classList.remove("unwrapping", "panorama-landing")
    open.disabled = false
    if (moveFocus) {
      window.scrollTo(0, 0)
      open.focus({ preventScroll: true })
    }
  }

  function frame(left, top, width, height, radius, angle = 0) {
    return {
      left: left + "px", top: top + "px", width: width + "px", height: height + "px",
      borderRadius: radius, transform: "rotate(" + angle + "rad)"
    }
  }

  async function unwrap() {
    if (open.disabled) return
    if (motion?.matches || !cover.animate) { reveal(true); return }
    open.disabled = true
    // Begin the one-shot opening from the exact angles shown at the tap.
    const angles = moving.map(part => getComputedStyle(part).transform)
    moving.forEach((part, i) => { part.style.transform = angles[i] })
    cover.classList.add("unwrapping")
    const lens = cover.querySelector(".compass-lens").getBoundingClientRect()
    const plane = document.createElement("div")
    plane.className = panoramic ? "gift-flight panorama-flight" : "gift-flight"
    plane.setAttribute("aria-hidden", "true")
    document.body.append(plane)
    flight = plane
    const start = frame(lens.left, lens.top, lens.width, lens.height, "50%")
    const panorama = frame(0, 0, document.documentElement.clientWidth, window.innerHeight, "0%")
    try {
      if (panoramic) {
        // Push through the brass rim, then linger while light crosses the ridge.
        const radius = lens.width / 2
        const x = lens.left + radius
        const y = lens.top + lens.height / 2
        const reach = Math.hypot(Math.max(x, innerWidth - x), Math.max(y, innerHeight - y))
        Object.assign(plane.style, panorama)
        const aperture = size => `circle(${size}px at ${x}px ${y}px)`
        await plane.animate([
          { opacity: 0, clipPath: aperture(radius), offset: 0 },
          { opacity: 0, clipPath: aperture(radius), offset: .14 },
          { opacity: 1, clipPath: aperture(radius), offset: .24, easing: "cubic-bezier(.54,0,.16,1)" },
          { opacity: 1, clipPath: aperture(reach + 2), offset: .64 },
          { opacity: 1, clipPath: aperture(reach + 2) }
        ], { duration: 3300, fill: "backwards" }).finished
      } else {
        await plane.animate([
          { ...start, opacity: 0, offset: 0 },
          { ...start, opacity: 0, offset: .34 },
          { ...start, opacity: 1, offset: .42, easing: "cubic-bezier(.65,0,.17,1)" },
          { ...panorama, opacity: 1, offset: .93 },
          { ...panorama, opacity: 1 }
        ], { duration: 1780, fill: "both" }).finished
      }

      // Match the same illustration in the guide, including its printed frame's tilt.
      if (panoramic) cover.classList.add("panorama-landing")
      else cover.hidden = true
      guide.hidden = false
      window.scrollTo(0, 0)
      const photo = guide.querySelector(".hero-photo img")
      const bounds = photo.getBoundingClientRect()
      const rotation = getComputedStyle(photo.parentElement).transform
      const matrix = new DOMMatrixReadOnly(rotation === "none" ? undefined : rotation)
      const angle = Math.atan2(matrix.b, matrix.a)
      const end = frame(bounds.left + (bounds.width - photo.offsetWidth) / 2,
        bounds.top + (bounds.height - photo.offsetHeight) / 2,
        photo.offsetWidth, photo.offsetHeight, "0%", angle)
      await plane.animate([panorama, end], {
        duration: panoramic ? 1100 : 820, easing: "cubic-bezier(.55,0,.13,1)", fill: "forwards"
      }).finished
    } catch {
      // Skip, replay and viewport changes can cancel either part of the camera move.
    } finally {
      if (flight === plane) reveal(true)
    }
  }

  window.addEventListener("resize", () => { if (flight) reveal(true) })
  motion?.addEventListener?.("change", () => { if (flight && motion.matches) reveal(true) })

  let tug
  let ignoreTagClick = false

  function resetTug() {
    tug = undefined
    instrument.classList.remove("tugging")
    instrument.style.removeProperty("--tug-x")
    instrument.style.removeProperty("--tug-y")
  }

  tag.addEventListener("pointerdown", event => {
    if (open.disabled || !event.isPrimary || event.button !== 0) return
    ignoreTagClick = false
    tug = { id: event.pointerId, x: event.clientX, y: event.clientY }
    tag.setPointerCapture(event.pointerId)
    instrument.classList.add("tugging")
  })
  tag.addEventListener("pointermove", event => {
    if (event.pointerId !== tug?.id || open.disabled) return
    const dx = event.clientX - tug.x
    const dy = event.clientY - tug.y
    // Give the cord a little resistance before the ribbon slips free.
    const distance = Math.hypot(dx, dy)
    const tension = 0.42 / (1 + distance / 100)
    if (!motion?.matches) {
      instrument.style.setProperty("--tug-x", dx * tension + "px")
      instrument.style.setProperty("--tug-y", dy * tension + "px")
    }
    if (distance >= 42) {
      ignoreTagClick = true
      tug = undefined
      unwrap()
    }
  })
  tag.addEventListener("lostpointercapture", () => { if (!open.disabled) resetTug() })
  tag.addEventListener("click", event => {
    if (!ignoreTagClick || !event.detail) unwrap()
  })
  open.addEventListener("click", unwrap)
  skip.addEventListener("click", () => reveal(true))
  document.addEventListener("keydown", event => {
    if (event.key === "Escape" && (!cover.hidden || flight)) reveal(true)
  })

  let opened = false
  try { opened = localStorage.getItem(openedKey) === "yes" } catch { /* File URLs may disable storage. */ }
  const fromCard = readCard()
  if (fromCard || (!location.hash && (invitation || !opened))) wrap(false)

  // The cover is interactive while the browser streams the illustrated guide.
  await new Promise(resolve => document.addEventListener("DOMContentLoaded", resolve, { once: true }))
  const downloads = Array.from(document.querySelectorAll("[data-download-book]"))
  const downloadStatuses = Array.from(document.querySelectorAll("[data-download-status]"))

  function showCard() {
    document.querySelectorAll("[data-card-unlocked], [data-download-book]").forEach(node => { node.hidden = !bookKey })
    const instructions = document.querySelectorAll("[data-card-instructions]")
    instructions.forEach(node => { node.hidden = Boolean(bookKey) })
    const message = bookKey ? "" : "Scan the QR code on your printed card again to unlock the download."
    downloadStatuses.forEach(status => { status.textContent = message })
  }
  if (fromCard) showCard()

  window.addEventListener("hashchange", () => {
    if (readCard()) { showCard(); wrap(true); return }
    if (location.hash && (!cover.hidden || flight)) reveal(false)
  })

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

  const choice = document.querySelector(".app-choice")
  const setup = document.getElementById("setup-prompt")
  const copySetup = document.getElementById("copy-prompt")
  const copyLabel = copySetup.textContent
  function chooseClient() {
    const client = choice.querySelector("input:checked").value
    const claude = client === "Claude Code"
    document.querySelectorAll("[data-client]").forEach(node => {
      node.hidden = node.dataset.client !== client
    })
    document.getElementById("setup-label").textContent = claude
      ? "Claude Code setup prompt that should do everything for you"
      : "Codex setup message"
    const instructions = claude
      ? "Connect the alpine-guide MCP server to Claude Code with local scope from the guide’s project folder."
      : "Connect the alpine-guide MCP server to my local Codex configuration."
    setup.value = instructions + "\n\n" + setup.defaultValue
    copySetup.textContent = copyLabel
    document.getElementById("copy-status").textContent = ""
  }
  choice.hidden = false
  choice.addEventListener("change", chooseClient)
  chooseClient()

  for (const button of document.querySelectorAll("[data-copy-from]")) {
    const source = document.getElementById(button.dataset.copyFrom)
    const status = button.parentElement.querySelector('[role="status"]')
    const label = button.textContent
    button.hidden = false
    button.addEventListener("click", async () => {
      const isField = source instanceof HTMLTextAreaElement
      try {
        await navigator.clipboard.writeText(isField ? source.value : source.textContent)
        button.textContent = "Copied ✓"
        status.textContent = "Paste into " + choice.querySelector("input:checked").value + "."
      } catch {
        if (isField) {
          source.focus()
          source.select()
        } else {
          const range = document.createRange()
          range.selectNodeContents(source)
          const selection = window.getSelection()
          selection.removeAllRanges()
          selection.addRange(range)
        }
        button.textContent = label
        status.textContent = "Prompt selected. Copy it, then paste it into your AI chat."
      }
    })
  }
  const replay = document.getElementById("replay-gift")
  replay.hidden = false
  replay.addEventListener("click", () => {
    wrap(true)
    if (!motion?.matches) unwrap()
  })
  document.getElementById("try-sample").addEventListener("click", () => {
    if (!motion?.matches) {
      const video = document.querySelector(".sample-figure video")
      video.play().catch(() => { /* The native play control remains available. */ })
    }
  })
})()
