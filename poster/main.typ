// MVA Robotics project poster — A1 portrait (594 × 841 mm)
// Compile: typst compile poster/main.typ   (or: typst watch poster/main.typ)

// ---------- Theme ----------
#let accent = rgb("#5b2a86")   // violet, matches the MVA logo gradient
#let accent2 = rgb("#009a93")  // teal, matches the ENS Paris-Saclay logo
#let ink = rgb("#1f1f24")

#set page(
  paper: "a1",
  margin: (x: 25mm, top: 10mm, bottom: 10mm),
  fill: white,
)
#set text(font: ("Helvetica Neue", "Helvetica", "Arial"), size: 28pt, fill: ink, lang: "en")
#set par(justify: true, leading: 0.6em)

// ---------- Poster info (edit here) ----------
#let poster-title-1 = [Learning Where to Start]
#let poster-title-2 = [Beyond Uniform Reference State Initialization in DeepMimic]
#let poster-subtitle = []
// (name, email) — the email is shown directly under the name
#let authors = (
  ("Jiahua Tang", "tang.jiahua@ens-paris-saclay.fr"),
  ("Jérémy Saura-Del Fabbro", "jeremy.saura@ens-paris-saclay.fr"),
)
#let affiliation = [Master MVA — ENS Paris-Saclay]
#let course = [Robotics course project · 2026]

// ---------- Header ----------
#let muted = ink.lighten(45%)

#block(width: 100%, spacing: 0pt, {
  // all vertical gaps below are explicit v(...) — no default paragraph/block spacing
  set par(spacing: 0pt)
  set block(spacing: 0pt)
  // Row 1 — logos flanking the main title
  grid(
    columns: (1fr, auto, 1fr),
    align: (left + horizon, center + horizon, right + horizon),
    image("assets/logo_mva_cropped.png", height: 26mm),
    text(size: 72pt, weight: "bold", fill: accent)[#poster-title-1],
    image("assets/ENSPS_UPSAY_logo_couleur_2.png", height: 24mm),
  )
  v(7mm)

  // Row 2 — second title line (+ optional subtitle)
  align(center, text(size: 50pt, weight: "bold", fill: ink, hyphenate: false)[#poster-title-2])
  if poster-subtitle != [] {
    v(4mm)
    align(center, text(size: 32pt, style: "italic", fill: ink.lighten(20%))[#poster-subtitle])
  }
  v(9mm)

  // Row 3 — authors, each with their email right below
  align(center, grid(
    columns: authors.len(),
    column-gutter: 30mm,
    align: center,
    ..authors.map(((name, email)) => stack(
      dir: ttb,
      spacing: 3.5mm,
      text(size: 30pt, weight: "semibold", fill: ink)[#name],
      text(size: 21pt, fill: muted)[#email],
    )),
  ))
  v(6mm)

  // Row 4 — affiliation
  align(center, text(size: 23pt, fill: muted, tracking: 0.02em)[#affiliation #h(0.6em)|#h(0.6em) #course])
  v(6mm)

  // Divider
  block(width: 100%, height: 3mm, spacing: 0pt, fill: gradient.linear(accent, accent2))
})
#v(6mm)

// ---------- Body (to be filled) ----------
// ======================================================================
// Shared styles for body sections
// ======================================================================
#let c-norsi = rgb("#44444d")   // charcoal — No RSI (dark so it separates from teal under CVD)
#let c-rsi   = accent2          // teal    — Uniform RSI
#let c-rc    = rgb("#e07b00")   // orange  — Reverse Curriculum
#let c-frsi  = accent           // violet  — Failure-prioritized RSI

#let section-title(num, title) = block(spacing: 0pt, below: 8mm, {
  set par(justify: false)
  grid(
    columns: (auto, 1fr),
    column-gutter: 5mm,
    align: horizon,
    box(fill: accent, radius: 50%, width: 14mm, height: 14mm,
      align(center + horizon, text(size: 26pt, weight: "bold", fill: white)[#num])),
    text(size: 40pt, weight: "bold", fill: ink)[#title],
  )
})

// Placeholder box for content still to be made
#let todo(h, label) = rect(
  width: 100%, height: h, radius: 3mm,
  fill: rgb("#f4f3f8"), stroke: (paint: ink.lighten(70%), thickness: 1.5pt, dash: "dashed"),
  align(center + horizon, text(size: 22pt, fill: muted, hyphenate: false)[#label]))

// ======================================================================
// ① Method — the four start-state strategies
// ======================================================================
// Mini diagram: x = training progress, y = start phase t0 within the clip [0, T].
#let pw = 96mm
#let ph = 15mm
#let ycoord(p) = (1 - p) * ph   // phase in [0,1] → vertical offset from the top
#let bar = 3mm                // thickness of a single start point

#let start-plot(fill-fn) = box(width: pw + 8mm, height: ph + 6.5mm, {
  place(top + left, dx: 8mm, box(width: pw, height: ph, clip: true, {
    place(top + left, rect(width: pw, height: ph, fill: rgb("#f4f3f8")))
    fill-fn()
  }))
  let ax = 1.2pt + ink.lighten(20%)
  place(top + left, dx: 8mm, line(start: (0pt, 0pt), end: (0pt, ph), stroke: ax))
  place(top + left, dx: 8mm, line(start: (0pt, ph), end: (pw, ph), stroke: ax))
  set text(size: 14pt, fill: muted)
  place(top + left, dx: 1mm, dy: -1mm, [$T$])
  place(top + left, dx: 1mm, dy: ph - 5mm, [$0$])
  place(top + left, dx: 8mm, dy: ph + 1mm, box(width: pw, align(right)[training #sym.arrow.r]))
})

#let plot-norsi() = {
  place(top + left, dy: ycoord(0) - bar, rect(width: pw, height: bar, fill: c-norsi))
}
#let plot-rsi() = {
  place(top + left, rect(width: pw, height: ph, fill: color.mix((c-rsi, 45%), (white, 55%))))
}
#let plot-rc() = {
  // N = 10 stages, start at the end of the clip and step back to t0 = 0
  let n = 10
  let seg = 0.07 * pw
  for i in range(n) {
    let p = (n - 1 - i) / n
    place(top + left, dx: i * seg, dy: ycoord(p) - bar - 0.3mm,
      rect(width: seg, height: bar, fill: c-rc))
  }
  place(top + left, dx: n * seg, dy: ycoord(0) - bar,
    rect(width: pw - n * seg, height: bar, fill: c-rc))
}
#let plot-frsi() = {
  // uniform background + extra mass on the "hard" phase while it is still failing
  let nx = 24
  let ny = 12
  for i in range(nx) {
    for j in range(ny) {
      let x = (i + 0.5) / nx
      let y = (j + 0.5) / ny
      let bump = calc.exp(-calc.pow((y - 0.45) / 0.1, 2)) * calc.exp(-calc.pow((x - 0.45) / 0.22, 2))
      let a = calc.min(0.25 + 0.75 * bump, 1.0)
      place(top + left, dx: i * pw / nx, dy: ycoord((j + 1) / ny),
        rect(width: pw / nx + 0.4mm, height: ph / ny + 0.4mm, stroke: none,
          fill: color.mix((c-frsi, a * 100%), (white, (1 - a) * 100%))))
    }
  }
  place(top + left, dx: pw - 29mm, dy: ycoord(0.45) - 4mm,
    text(size: 15pt, fill: c-frsi, weight: "bold")[hard phase])
}

#let method-card(color, name, fullname, plot, rule, idea) = block(
  width: 100%, spacing: 0pt, {
    set par(justify: false, spacing: 0pt)
    block(width: 100%, fill: color, inset: (x: 5mm, y: 2.8mm), radius: (top: 3mm), spacing: 0pt,
      text(fill: white)[#text(size: 26pt, weight: "bold")[#name] #h(2mm) #text(size: 16pt)[#fullname]])
    block(width: 100%, inset: (x: 4mm, top: 3.5mm, bottom: 3mm), spacing: 0pt,
      stroke: (x: 1.2pt + color.lighten(60%), bottom: 1.2pt + color.lighten(60%)),
      radius: (bottom: 3mm), {
        align(center, start-plot(plot))
        v(1.5mm)
        align(center, block(height: 10mm, align(horizon, text(size: 21pt)[#rule])))

      })
  })

// ======================================================================
// ① Background — the DeepMimic loop
// ======================================================================
// axis-aligned arrow from p1 to p2 (in mm, relative to the canvas)
#let arr(p1, p2, col: ink.lighten(20%), w: 2pt) = {
  let (x1, y1) = p1
  let (x2, y2) = p2
  place(top + left, line(start: (x1, y1), end: (x2, y2), stroke: w + col))
  let h = 3.2mm
  let tip = if x2 > x1 { ((x2, y2), (x2 - h, y2 - h / 2), (x2 - h, y2 + h / 2)) }
    else if x2 < x1 { ((x2, y2), (x2 + h, y2 - h / 2), (x2 + h, y2 + h / 2)) }
    else if y2 > y1 { ((x2, y2), (x2 - h / 2, y2 - h), (x2 + h / 2, y2 - h)) }
    else { ((x2, y2), (x2 - h / 2, y2 + h), (x2 + h / 2, y2 + h)) }
  place(top + left, polygon(fill: col, ..tip))
}
#let node(x, y, w, h, title, sub, fill: rgb("#f4f3f8"), stroke: none) = place(top + left, dx: x, dy: y, {
  set par(justify: false)
  rect(width: w, height: h, radius: 2.5mm, fill: fill, stroke: stroke, inset: 2.5mm,
    align(center + horizon, if sub == none { text(size: 21pt, weight: "bold")[#title] } else {
      stack(spacing: 2.2mm,
        text(size: 21pt, weight: "bold")[#title],
        text(size: 15pt, fill: ink.lighten(25%))[#sub]) }))
  })
#let lab(x, y, body, col: ink.lighten(25%), size: 14pt, al: left) = place(top + left, dx: x, dy: y,
  text(size: size, fill: col, hyphenate: false, body))

// ① DeepMimic as three nested loops: step loop (inside the episode frame),
// episode start/end (RSI / ET), and the PPO learning loop (dashed, outside).
#let deepmimic-loop = box(width: 310mm, height: 104mm, {
  let g = ink.lighten(20%)
  let seg(p1, p2, col: g, w: 2pt, dash: none) = place(top + left,
    line(start: p1, end: p2, stroke: (paint: col, thickness: w, dash: dash)))
  let clab(x1, x2, y, body) = place(top + left, dx: x1, dy: y, box(width: x2 - x1,
    align(center, text(size: 16pt, fill: g, hyphenate: false, body))))
  // episode frame
  place(top + left, dx: 0mm, dy: 30mm, rect(width: 310mm, height: 54mm, radius: 3mm,
    fill: rgb("#fafafc"), stroke: (paint: ink.lighten(65%), thickness: 1.3pt, dash: "dashed")))
  place(top + left, dx: 166mm, dy: 31.5mm, box(width: 92mm, align(right,
    text(size: 15pt, fill: muted, style: "italic")[one episode, step by step])))
  // nodes
  node(0mm, 0mm, 82mm, 20mm, [Reference motion], [mocap clip])
  node(10mm, 42mm, 74mm, 22mm, [Policy $pi(a | s, phi)$], none, fill: color.mix((accent, 14%), (white, 86%)))
  node(120mm, 42mm, 76mm, 22mm, [Physics simulation], none)
  node(232mm, 42mm, 74mm, 22mm, [Tracking reward $r_t$], none)
  // step loop
  arr((84mm, 56mm), (120mm, 56mm))
  clab(84mm, 120mm, 42.5mm, [target \ joint pose])
  arr((196mm, 56mm), (232mm, 56mm))
  clab(196mm, 232mm, 42.5mm, [simulated \ state])
  seg((140mm, 64mm), (140mm, 74mm))
  seg((140mm, 74mm), (49mm, 74mm))
  arr((49mm, 74mm), (49mm, 64mm))
  lab(75mm, 67.5mm, [next state], size: 16.5pt)
  // reference -> reward (what the pose is compared with)
  seg((82mm, 10mm), (263mm, 10mm))
  arr((263mm, 10mm), (263mm, 42mm))
  lab(146mm, 3.5mm, [reference state at phase $phi$], size: 16.5pt)
  // episode start: RSI puts the character in the reference pose at t0
  seg((60mm, 20mm), (60mm, 36mm), col: c-rsi, w: 3pt)
  seg((60mm, 36mm), (158mm, 36mm), col: c-rsi, w: 3pt)
  arr((158mm, 36mm), (158mm, 42mm), col: c-rsi, w: 3pt)
  lab(64mm, 21.5mm, text(fill: c-rsi, weight: "bold")[episode start: reference state at $t_0$ (RSI)], size: 17pt)
  // episode end: early termination
  arr((190mm, 64mm), (190mm, 92mm), col: c-rc, w: 3pt)
  lab(194mm, 86.5mm, text(fill: c-rc, weight: "bold")[fall → episode ends (ET), new $t_0$], size: 17pt)
  // learning loop: PPO
  seg((290mm, 64mm), (290mm, 99mm), col: accent, w: 2.2pt, dash: "dashed")
  seg((290mm, 99mm), (22mm, 99mm), col: accent, w: 2.2pt, dash: "dashed")
  arr((22mm, 99mm), (22mm, 64mm), col: accent, w: 2.2pt)
  lab(30mm, 92.5mm, text(fill: accent, weight: "bold")[collected rollouts → PPO update of $pi$], size: 17pt)
})

#section-title("1", [DeepMimic: imitating motion capture with RL])
#grid(
  columns: (auto, 1fr),
  column-gutter: 14mm,
  align: (left + horizon, left + horizon),
  scale(x: 84%, y: 84%, reflow: true, deepmimic-loop),
  {
    set par(justify: true, spacing: 0pt, leading: 0.5em)
    set text(size: 19.5pt, hyphenate: false)
    // small round badge pointing to a later section (same look as the section numbers)
    let sec(n) = box(baseline: 22%, fill: accent, radius: 50%, width: 7.5mm, height: 7.5mm,
      align(center + horizon, text(size: 14pt, weight: "bold", fill: white)[#n]))
    let head(x) = text(size: 15pt, weight: "bold", fill: accent, tracking: 0.08em)[#upper(x)]
    stack(spacing: 7mm,
      stack(spacing: 3mm, head[Background],
        [DeepMimic [1] learns character skills through motion imitation and optional task goals. We study imitation only.]),
      stack(spacing: 3mm, head[Motivation],
        [Early termination limits access to difficult
        motion phases when starting at $t = 0$.
        RSI addresses this through uniform sampling
        of reference states.]),
      stack(spacing: 3mm, head[Research questions],
        {
          set par(justify: false)
          grid(
            columns: (11mm, 1fr, auto),
            column-gutter: 2mm,
            row-gutter: 3mm,
            align: (left + top, left + top, right + top),
            text(weight: "bold")[Q1], [How does RSI affect learnability, efficiency, and robustness?], sec("3"),
            text(weight: "bold")[Q2], [Can alternative start rules outperform uniform RSI?], [#sec("4") #h(1mm) #sec("5")],
          )
        }),
    )
  },
)
#v(4mm)
// Test-protocol badges: the same line style is used in the plots (solid = ①, dashed = ②)
#let test-badge(n, dashed) = box(grid(columns: (7.5mm, 12mm), column-gutter: 2mm, align: horizon,
  box(fill: accent, radius: 50%, width: 7.5mm, height: 7.5mm,
    align(center + horizon, text(size: 14pt, weight: "bold", fill: white)[#n])),
  line(length: 12mm, stroke: (paint: ink, thickness: 2.5pt, dash: if dashed { "dashed" } else { none }))))
#block(width: 100%, fill: rgb("#f4f3f8"), radius: 3mm, inset: (x: 7mm, y: 5mm), spacing: 0pt, {
  set par(justify: false, spacing: 0pt, leading: 0.5em)
  set text(size: 19pt, fill: ink, hyphenate: false)
  let lbl(x) = text(size: 17pt, weight: "bold", fill: accent, tracking: 0.08em)[#x]
  grid(columns: (auto, auto, 1fr), column-gutter: 5mm, row-gutter: 4mm,
    align: (left + top, left + top, left + top),
    lbl[TRAIN], [],
    [MimicKit [4] humanoid · *spinkick* (1.28 s) and *sideflip* (2.44 s) · PPO, 4096 parallel envs, 300M samples, 3 seeds · early termination on for every method, *only the start rule changes* · RC on Newton, others on Isaac Gym],
    grid.cell(align: left + horizon, lbl[TEST]), grid.cell(align: left + horizon, test-badge("1", false)),
    grid.cell(align: left + horizon, [*From $t = 0$, no ET, 10 s.* Imitation quality: normalized return = return / 300 ∈ [0, 1]. #text(fill: muted)[Ablation protocol of [1].]]),
    [], grid.cell(align: left + horizon, test-badge("2", true)),
    grid.cell(align: left + horizon, [*From a random time, ET on.* Robustness: can the policy pick the motion up anywhere? #text(fill: muted)[Main-result protocol of [1].]]),
  )
})

#v(6mm)

// Big-number tile for key results
#let stat-tile(value, label) = block(width: 100%, inset: (x: 6mm, y: 6mm), radius: 3mm,
  fill: rgb("#f4f3f8"), spacing: 0pt, {
    set par(justify: false, spacing: 0pt)
    text(size: 40pt, weight: "bold", fill: ink)[#value]
    v(4mm)
    text(size: 19pt, fill: ink.lighten(25%), hyphenate: false)[#label]
  })

#let note-box(body) = block(width: 100%, inset: (left: 6mm, y: 3mm), spacing: 0pt,
  stroke: (left: 3pt + accent.lighten(40%)), {
    set par(justify: false)
    text(size: 21pt, fill: ink.lighten(10%), hyphenate: false, body)
  })

#let step-label(letter, body) = {
  set par(justify: false, spacing: 0pt)
  grid(columns: (auto, 1fr), column-gutter: 3mm, align: horizon,
    box(fill: ink, radius: 1.5mm, inset: (x: 2.5mm, y: 1.8mm),
      text(size: 17pt, weight: "bold", fill: white)[#letter]),
    text(size: 24pt, weight: "bold", fill: ink)[#body])
}
#let find-tile(head, value, label) = block(width: 100%, inset: (x: 4mm, y: 4mm), radius: 3mm,
  fill: rgb("#f4f3f8"), spacing: 0pt, {
    set par(justify: false, spacing: 0pt)
    text(size: 17pt, weight: "bold", fill: accent, tracking: 0.04em)[#upper(head)]
    v(3mm)
    text(size: 27pt, weight: "bold", fill: ink)[#value]
    v(3mm)
    text(size: 16pt, fill: ink.lighten(20%), hyphenate: false)[#label]
  })

#let flip-bar(name, color, flips, seeds) = (
  text(size: 20pt, weight: "bold")[#name],
  box(width: 100%, height: 7mm, {
    place(left + horizon, rect(width: 100%, height: 7mm, fill: rgb("#f4f3f8"), radius: 1.5mm))
    place(left + horizon, rect(width: flips / 4 * 100%, height: 7mm, fill: color, radius: 1.5mm))
  }),
  text(size: 21pt, weight: "bold")[#str(calc.round(flips, digits: 1)).replace(regex("^(\d)$"), m => m.text + ".0")],
  text(size: 16pt, fill: muted)[#seeds],
)

#let bonus-tile(head, value, label) = block(width: 100%, inset: (x: 4mm, y: 4mm), radius: 3mm,
  stroke: (paint: accent, thickness: 1.5pt, dash: "dashed"), spacing: 0pt, {
    set par(justify: false, spacing: 0pt)
    text(size: 17pt, weight: "bold", fill: accent, tracking: 0.04em)[#upper(head)]
    v(3mm)
    text(size: 27pt, weight: "bold", fill: ink)[#value]
    v(3mm)
    text(size: 16pt, fill: ink.lighten(20%), hyphenate: false)[#label]
  })

#import "@preview/tiaoma:0.3.0": qrcode
#let code-url = "https://github.com/JrmDF/mva_robotics_project"
#let video-url = "https://claude.ai/artifact/RMzkuucPM6V2MWsaCyfJdx"
#let qr-size = 21mm
#let qr-code(url) = box(width: qr-size, height: qr-size, qrcode(url, width: qr-size))
#let todo-qr = rect(width: qr-size, height: qr-size, radius: 2mm, fill: rgb("#f4f3f8"),
  stroke: (paint: ink.lighten(70%), thickness: 1.5pt, dash: "dashed"),
  align(center + horizon, text(size: 14pt, fill: muted)[QR \ videos]))
#let qr-label(head, body) = {
  set par(justify: false, spacing: 0pt)
  text(size: 22pt, weight: "bold")[#head]
  v(2mm)
  text(size: 15pt, fill: muted)[#body]
}


#let references = (
  [X. B. Peng, P. Abbeel, S. Levine, M. van de Panne. _DeepMimic: Example-Guided Deep RL of Physics-Based Character Skills._ SIGGRAPH, 2018.],
  [C. Florensa, D. Held, M. Wulfmeier, M. Zhang, P. Abbeel. _Reverse Curriculum Generation for Reinforcement Learning._ CoRL, 2017.],
  [T. Schaul, J. Quan, I. Antonoglou, D. Silver. _Prioritized Experience Replay._ ICLR, 2016.],
  [X. B. Peng. _MimicKit: A Reinforcement Learning Framework for Motion Imitation and Control._ github.com/xbpeng/MimicKit.],
)

// ======================================================================
// Helpers for the result sections
// ======================================================================
#let frame-strip(stage, rows: ("norsi", "rsi"), show-times: true, width: 100%) = {
  set par(justify: false, spacing: 0pt)
  let times = ([1.2 s · flip 1], [3.7 s · flip 2], [4.1 s], [6.3 s · flip 3], [8.5 s · flip 4])
  let row(key) = range(5).map(j => image("figs/frames_v2/sideflip_" + stage + "_" + key + "_" + str(j) + ".png", width: 100%))
  let name(k) = if k == "norsi" { [No RSI] } else if k == "rsi" { [RSI] } else { [FRSI] }
  let col(k) = if k == "norsi" { c-norsi } else if k == "rsi" { c-rsi } else { c-frsi }
  align(center, box(width: width, grid(
    columns: (12mm, 1fr, 1fr, 1fr, 1fr, 1fr),
    column-gutter: 1.2mm, row-gutter: 1.2mm, align: center + horizon,
    ..if show-times { ([], ..times.map(t => text(size: 14pt, fill: muted)[#t])) },
    ..rows.map(k => (rotate(-90deg, reflow: true, text(size: 15pt, weight: "bold", fill: col(k))[#name(k)]), ..row(k))).flatten(),
  )))
}
#let cap(body) = text(size: 17pt, fill: ink.lighten(35%), hyphenate: false, body)

// ======================================================================
// ② methods — full width, one row
// ======================================================================
#section-title("2", [Four ways to choose where a training episode starts])
#grid(
  columns: (1fr, 1fr, 1fr, 1fr),
  column-gutter: 7mm,
  method-card(c-norsi, [No RSI], [fixed start], plot-norsi, [$t_0 = 0$], none),
  method-card(c-rsi, [RSI], [DeepMimic [1]], plot-rsi, [$t_0 tilde cal(U)(0, T)$], none),
  method-card(c-rc, [RC], [reverse curriculum [2]], plot-rc, [$t_0 = k/N T, quad k: N-1 -> 0$], none),
  method-card(c-frsi, [FRSI], [failure-prioritized [3]], plot-frsi,
    text(size: 18pt)[$P(k) = 1/2 dot 1/K + 1/2 dot w_k$ \ #text(size: 16pt)[$w_k prop$ recent fall rate of phase $k$]], none),
)
#v(-4mm)

// ======================================================================
// Two columns:  ③ RSI  |  ④ FRSI + ⑤ RC
// ======================================================================
#grid(
  columns: (1fr, 1fr),
  column-gutter: 16mm,
  [
    #set block(spacing: 4.5mm)
    #section-title("3", [RSI: learned, or just learned faster?])
    #step-label([A], [DeepMimic: RSI is needed for dynamic skills])
    #block(width: 100%, inset: (left: 5mm, y: 1mm), stroke: (left: 3pt + c-rsi),
      text(size: 17pt, style: "italic", fill: ink.lighten(15%), hyphenate: false)[
        "RSI also appears vital for more dynamic skills that have significant flight phases …
        without RSI, the character often fails to reproduce the desired behaviours." [1]])
    #frame-strip("66M", width: 70%)
    #cap[Sideflip after *66M* samples (seed 0, test ①): No RSI falls on the 2nd flip, RSI on the 3rd. After *300M*, No RSI lands all 4 flips (3/3 seeds).]
    #step-label([B], [Ours: RSI learns faster, and is robust to the start])
    #{
      let ls(c) = box(baseline: -0.35em, line(length: 9mm, stroke: 3.2pt + c))
      align(center, text(size: 17pt)[#ls(c-rsi) RSI #h(5mm) #ls(c-norsi) No RSI #h(9mm) #test-badge("1", false) #h(0.5mm) from $t = 0$ #h(5mm) #test-badge("2", true) #h(0.5mm) random start])
    }
    #align(center, image("figs/rsi_two_tests.svg", width: 94%))
    #cap[RSI reaches 0.6 with *29–38% fewer samples*. No RSI catches up from $t = 0$ (①), but not from random starts (②).]
    #v(6mm)
    #block(spacing: 0pt, below: 5mm, text(size: 30pt, weight: "bold", fill: ink)[Results at a glance])
#{
  set par(justify: false, spacing: 0pt)
  set text(size: 15pt, hyphenate: false)

  let hl = color.mix((accent, 10%), (white, 90%))
  let best(x) = table.cell(
    fill: hl,
    text(weight: "bold")[#x],
  )

  let h(x) = text(
    size: 12.5pt,
    weight: "bold",
    fill: ink.lighten(20%),
  )[#x]

  let sm(x) = text(size: 11.5pt, fill: muted)[#x]
  let m(name, c) = text(
    size: 15pt,
    weight: "bold",
    fill: c,
  )[#name]

  table(
    columns: (auto,) + (1fr,) * 12,
    align: (left + horizon,) + (center + horizon,) * 12,
    inset: (x: 0.8mm, y: 2mm),
    stroke: none,

    table.hline(stroke: 1.2pt + ink.lighten(40%)),

    [],
    table.cell(colspan: 2, h[samples to 0.6 [M]]),
    table.cell(colspan: 2, h[return \@66M ①]),
    table.cell(colspan: 2, h[final return ①]),
    table.cell(colspan: 2, h[final return ②]),
    table.cell(colspan: 2, h[error \@66M [m]]),
    table.cell(colspan: 2, h[error \@300M [m]]),

    [], ..((sm[spin], sm[side]) * 6).flatten(),

    table.hline(stroke: 0.8pt + ink.lighten(70%)),

    m([No RSI], c-norsi),
    [74], [114],
    [0.60], [0.51],
    [0.89], [0.83],
    [0.79], [0.44],
    [0.13], [0.44],
    [0.032], [0.054],

    m([RSI], c-rsi),
    best[53], [70],
    best[0.68], [0.61],
    best[0.91], best[0.84],
    best[0.91], [0.78],
    best[0.09], [0.26],
    best[0.028], best[0.050],

    m([FRSI], c-frsi),
    best[53], best[66],
    best[0.68], best[0.71],
    best[0.91], [0.83],
    best[0.91], best[0.79],
    best[0.09], best[0.13],
    [0.029], [0.054],

    m([RC\*], c-rc),
    [92], [136],
    [0.39], [0.47],
    [0.87], [0.82],
    [—], [—],
    [0.57], [0.48],
    [0.036], [0.056],

    table.hline(stroke: 1.2pt + ink.lighten(40%)),
  )

  // Table caption
  text(size: 12.5pt, fill: muted)[
    Mean over 3 seeds; best values highlighted.
    Error: body position error.
    RC uses Newton;
    test ② unavailable for RC.
  ]
  v(7mm)
  // Limitations & Future Work
  text(size: 24pt, weight: "bold", fill: accent)[
    Limitations & Future Work
  ]

  v(1.5mm)
  {
    set text(size: 18pt)
    set list(spacing: 2.5mm)
    list(
      [*Scope:* two motions, 3 seeds, evaluated every 13M samples; RC on another engine.],
      [*Next:* prioritize by tracking error, not falls; advance RC on success, not on episode count.],
      [*Open:* motion-specific failure patterns; transfer to goal-directed tasks.],
    )
  }
}
  ],
  [
    #set block(spacing: 4.5mm)
    #section-title("4", [FRSI: right phases, little gain])
    #step-label([A], [FRSI targets challenging motion phases])
    #align(center, image("figs/frsi_where.svg", width: 94%))
    #cap[FRSI over-samples high-failure phases and returns to uniform as falls vanish.]
    #step-label([B], [Falls vanish before motion mastery])
    #align(center, image("figs/fall_signal.svg", width: 94%))
    #cap[Spinkick: falls vanish while the error is still high. Sideflip: early gain, same final return.]
    #v(6mm)
    #section-title("5", [RC: a schedule that stalls])
    #text(size: 24pt, weight: "bold")[Return jumps when the start moves back] #h(2mm) #text(size: 16pt, fill: muted)[(RC: Newton · RSI: Isaac Gym)]
    #align(center, image("figs/rc_combined.svg", width: 94%))
    #cap[Longer episodes slow the curriculum: RC needs 1.7–1.9× more samples to reach 0.6 (different engines).]
  ],
)
#v(7mm)

// ======================================================================
// Takeaways + QR + references — full width
// ======================================================================
#block(width: 100%, breakable: false, fill: color.mix((accent, 8%), (white, 92%)), radius: 3mm, inset: 6mm, spacing: 0pt, {
  set par(justify: false, spacing: 0pt)
  grid(
    columns: (auto, 1fr, 1fr, 1fr, 1fr, auto),
    column-gutter: 7mm,
    align: (left + top,) * 6,
    text(size: 28pt, weight: "bold", fill: accent)[Takeaways],
    ..(
        [
          *RSI accelerates learning.* \
          RSI requires *29–38% fewer samples* to reach
          0.6 return. Fixed-start training eventually
          catches up.
        ],
        [
          *RSI improves robustness.* \
          Similar fixed-start returns mask a large
          robustness gap on sideflip:
          *0.44 vs. 0.78* under random starts.
        ],
        [
          *Coarse failure signal.* \
          FRSI targets difficult phases, but falls can
          vanish before motion mastery, limiting its gains.
        ],
        [
          *Stalled curriculum.* \
          Episode-based RC slows as the policy improves:
          longer episodes delay curriculum progression.
        ],
    ).enumerate().map(((i, t)) => grid(columns: (8mm, 1fr), column-gutter: 1mm,
      text(size: 24pt, weight: "bold", fill: accent)[#(i + 1)],
      text(size: 17.5pt, hyphenate: false, t))),
    grid(columns: (auto, auto), column-gutter: 3mm, row-gutter: 3mm, align: horizon,
      qr-code(code-url), qr-label([Code], [GitHub]),
      qr-code(video-url), qr-label([Videos], [Rollouts])),
  )
    v(2.5mm)
  {
    set par(justify: true, leading: 0.45em)
    set text(size: 12.5pt, fill: ink.lighten(25%))
    [*References* #h(2mm)]
    references.enumerate().map(((i, r)) => [[#(i + 1)] #r]).join(h(3mm))
  }
})
