// MVA Robotics project poster — A1 portrait (594 × 841 mm)
// Compile: typst compile poster/main.typ   (or: typst watch poster/main.typ)

// ---------- Theme ----------
#let accent = rgb("#5b2a86")   // violet, matches the MVA logo gradient
#let accent2 = rgb("#009a93")  // teal, matches the ENS Paris-Saclay logo
#let ink = rgb("#1f1f24")

#set page(
  paper: "a1",
  margin: (x: 30mm, top: 20mm, bottom: 18mm),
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
  v(9mm)

  // Row 2 — second title line (+ optional subtitle)
  align(center, text(size: 50pt, weight: "bold", fill: ink, hyphenate: false)[#poster-title-2])
  if poster-subtitle != [] {
    v(4mm)
    align(center, text(size: 32pt, style: "italic", fill: ink.lighten(20%))[#poster-subtitle])
  }
  v(12mm)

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
  v(8mm)

  // Row 4 — affiliation
  align(center, text(size: 23pt, fill: muted, tracking: 0.02em)[#affiliation #h(0.6em)|#h(0.6em) #course])
  v(7mm)

  // Divider
  block(width: 100%, height: 3mm, spacing: 0pt, fill: gradient.linear(accent, accent2))
})
#v(8mm)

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
#let pw = 100mm
#let ph = 27mm
#let ycoord(p) = (1 - p) * ph   // phase in [0,1] → vertical offset from the top
#let bar = 3.5mm                // thickness of a single start point

#let start-plot(fill-fn) = box(width: pw + 8mm, height: ph + 8mm, {
  place(top + left, dx: 8mm, box(width: pw, height: ph, clip: true, {
    place(top + left, rect(width: pw, height: ph, fill: rgb("#f4f3f8")))
    fill-fn()
  }))
  let ax = 1.2pt + ink.lighten(20%)
  place(top + left, dx: 8mm, line(start: (0pt, 0pt), end: (0pt, ph), stroke: ax))
  place(top + left, dx: 8mm, line(start: (0pt, ph), end: (pw, ph), stroke: ax))
  set text(size: 16pt, fill: muted)
  place(top + left, dx: 1mm, dy: -1mm, [$T$])
  place(top + left, dx: 1mm, dy: ph - 6mm, [$0$])
  place(top + left, dx: 8mm, dy: ph + 1.5mm, box(width: pw, align(right)[training #sym.arrow.r]))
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
    block(width: 100%, fill: color, inset: (x: 5mm, y: 4mm), radius: (top: 3mm), spacing: 0pt,
      text(fill: white)[#text(size: 30pt, weight: "bold")[#name] #h(2mm) #text(size: 17pt)[#fullname]])
    block(width: 100%, inset: (x: 4mm, top: 5mm, bottom: 5mm), spacing: 0pt,
      stroke: (x: 1.2pt + color.lighten(60%), bottom: 1.2pt + color.lighten(60%)),
      radius: (bottom: 3mm), {
        align(center, start-plot(plot))
        v(4mm)
        align(center, block(height: 12mm, align(horizon, text(size: 23pt)[#rule])))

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
#let node(x, y, w, h, title, sub, fill: rgb("#f4f3f8"), stroke: none) = place(top + left, dx: x, dy: y,
  rect(width: w, height: h, radius: 2.5mm, fill: fill, stroke: stroke, inset: 2.5mm,
    align(center + horizon, if sub == none { text(size: 21pt, weight: "bold")[#title] } else {
      stack(spacing: 2.2mm,
        text(size: 21pt, weight: "bold")[#title],
        text(size: 15pt, fill: ink.lighten(25%))[#sub]) })))
#let lab(x, y, body, col: ink.lighten(25%), size: 14pt, al: left) = place(top + left, dx: x, dy: y,
  text(size: size, fill: col, hyphenate: false, body))

#let deepmimic-loop = box(width: 300mm, height: 74mm, {
  // nodes
  node(0mm, 0mm, 78mm, 22mm, [Reference motion], [mocap clip])
  node(222mm, 0mm, 78mm, 22mm, [Tracking reward $r_t$], none)
  node(0mm, 42mm, 78mm, 22mm, [Policy $pi(a | s, phi)$], [PPO], fill: color.mix((accent, 14%), (white, 86%)))
  node(110mm, 42mm, 60mm, 22mm, [PD controller], none)
  node(202mm, 42mm, 98mm, 22mm, [Physics simulation], none)
  // arrows
  arr((78mm, 11mm), (222mm, 11mm))
  lab(118mm, 4mm, [target pose], size: 16pt)
  arr((39mm, 22mm), (39mm, 42mm), col: c-rsi, w: 3pt)
  lab(43mm, 26mm, text(fill: c-rsi, weight: "bold")[start state ← RSI], size: 17pt)
  arr((78mm, 53mm), (110mm, 53mm))
  arr((170mm, 53mm), (202mm, 53mm))
  arr((261mm, 42mm), (261mm, 22mm))
  // feedback loop: simulation -> policy
  place(top + left, line(start: (251mm, 64mm), end: (251mm, 73mm), stroke: 2pt + ink.lighten(20%)))
  place(top + left, line(start: (251mm, 73mm), end: (39mm, 73mm), stroke: 2pt + ink.lighten(20%)))
  arr((39mm, 73mm), (39mm, 64mm))
  lab(120mm, 66mm, [next state], size: 16pt)
  lab(256mm, 65mm, text(fill: c-rc, weight: "bold")[fall → end (ET)], size: 16pt)
})

#section-title("1", [DeepMimic: imitating motion capture with RL])
#grid(
  columns: (auto, 1fr),
  column-gutter: 16mm,
  align: (left + horizon, left + horizon),
  deepmimic-loop,
  {
    set par(justify: false, spacing: 0pt)
    let item(n, body) = grid(columns: (12mm, 1fr), column-gutter: 2mm, align: (left + top, left + top),
      text(size: 34pt, weight: "bold", fill: accent)[#n],
      text(size: 23pt, hyphenate: false, body))
    stack(spacing: 7mm,
      item([1], [DeepMimic trains a physics character with RL to *imitate a mocap clip*.]),
      item([2], [Dynamic skills have a *hard airborne phase* the policy must reach to learn.]),
      item([3], [So: *where should a training episode start?*]),
    )
  },
)
#v(4mm)
#align(center, text(size: 18pt, fill: ink.lighten(30%))[
  *Setup:* MimicKit [4] · spinkick (1.28 s), sideflip (2.44 s) · PPO, 4096 envs, 300M samples, 3 seeds · RC on Newton
  #h(0.4em)|#h(0.4em) *Test:* from $t = 0$, no ET, 10 s; return / 300 ∈ [0, 1]
])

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
// Two columns: ② Method + ③ RSI  |  ④ FRSI + ⑤ RC
// ======================================================================
#grid(
  columns: (1fr, 1fr),
  column-gutter: 16mm,
  [
    #section-title("2", [Four ways to choose the start])
    #grid(
      columns: (1fr, 1fr),
      column-gutter: 6mm,
      row-gutter: 6mm,
      method-card(c-norsi, [No RSI], [fixed start], plot-norsi,
        [$t_0 = 0$], none),
      method-card(c-rsi, [RSI], [DeepMimic [1]], plot-rsi,
        [$t_0 tilde cal(U)(0, T)$], none),
      method-card(c-rc, [RC], [reverse curriculum [2]], plot-rc,
        [$t_0 = k/N T, quad k: N-1 -> 0$], none),
      method-card(c-frsi, [FRSI], [failure-prioritized [3]], plot-frsi,
        text(size: 19pt)[$P(k) = 1/2 dot 1/K + 1/2 dot w_k$ \ #text(size: 16pt)[$w_k prop$ recent fall rate of phase bin $k$]], none),
    )
    #v(6mm)
    #section-title("3", [RSI: learned, or just learned faster?])
    // --- step A: what the paper reports ---
    #step-label([A], [DeepMimic: RSI is needed to learn dynamic skills])
    #v(3mm)
    #block(width: 100%, inset: (left: 5mm, y: 1mm), spacing: 0pt, stroke: (left: 3pt + c-rsi), {
      set par(justify: false, spacing: 0pt)
      text(size: 18pt, style: "italic", fill: ink.lighten(15%), hyphenate: false)[
        "RSI also appears vital for more dynamic skills that have significant flight phases
        … without RSI, the character often fails to reproduce the desired behaviours."]
      h(2mm)
    })
    #v(4mm)
    #{
      set par(justify: false, spacing: 0pt)
      let times = ([1.2 s \ flip 1], [3.7 s \ flip 2], [4.1 s], [6.3 s \ flip 3], [8.5 s \ flip 4])
      let row(key) = range(5).map(j => image("figs/frames/sideflip66M_" + key + "_" + str(j) + ".png", width: 100%))
      align(center, box(width: 80%, grid(
        columns: (14mm, 1fr, 1fr, 1fr, 1fr, 1fr),
        column-gutter: 1.5mm,
        row-gutter: 1.5mm,
        align: center + horizon,
        [], ..times.map(t => text(size: 15pt, fill: muted)[#t]),
        rotate(-90deg, reflow: true, text(size: 18pt, weight: "bold", fill: c-norsi)[No RSI]), ..row("norsi"),
        rotate(-90deg, reflow: true, text(size: 18pt, weight: "bold", fill: c-rsi)[RSI]), ..row("rsi"),
      )))
      v(2mm)
      text(size: 15pt, fill: muted)[Ours, sideflip after 66M samples (seed 0, test from $t = 0$): No RSI falls on the 2nd flip; RSI on the 3rd.]
    }
    // --- step B: what we add ---
    #stack(spacing: 3mm,
      step-label([B], [Ours: with more samples, No RSI catches up]),
      image("figs/rsi_speed.svg", width: 100%))
    #v(3mm)
    #{
      set par(justify: false, spacing: 0pt)
      set text(size: 18pt, hyphenate: false)
      stack(spacing: 3mm,
        [#text(fill: c-rsi, weight: "bold")[✓ Caught up:] body position error at 300M is the same (0.032 vs 0.028 m spinkick, 0.054 vs 0.050 m sideflip).],
        [#text(fill: accent, weight: "bold")[✗ But fragile:] tested from random starts, No RSI's sideflip return drops to 0.44 (RSI: 0.78).],
      )
    }
  ],
  [
    #set block(spacing: 5mm)
    #set par(spacing: 5mm)
    #section-title("4", [FRSI: right phases, little gain])
    #stack(spacing: 3mm,
      step-label([A], [FRSI targets the right phases]),
      image("figs/frsi_where.svg", width: 100%))
    #stack(spacing: 3mm,
      step-label([B], [Small early gain on sideflip, none on spinkick]),
      image("figs/frsi_curves.svg", width: 100%))
    #{
      set par(justify: false, spacing: 0pt)
      step-label([C], [Snapshot at 66M (sideflip)])
      v(4mm)
      grid(
        columns: (auto, 1fr, auto, auto, auto),
        column-gutter: 4mm,
        row-gutter: 3mm,
        align: horizon,
        [], text(size: 15pt, fill: muted)[flips before the first fall (of 4)], [], text(size: 15pt, fill: muted)[per seed],
        text(size: 15pt, fill: muted)[body error],
        ..flip-bar([No RSI], c-norsi, 1.0, [1 · 1 · 1]), text(size: 21pt, weight: "bold")[0.44 m],
        ..flip-bar([RSI], c-rsi, 2.3, [2 · 4 · 1]), text(size: 21pt, weight: "bold")[0.26 m],
        ..flip-bar([FRSI], c-frsi, 3.3, [4 · 3 · 3]), text(size: 21pt, weight: "bold")[0.13 m],
      )
    }
    #v(4mm)
    // ⑤ Reverse curriculum — reserved for Jérémy
    #section-title("5", [Reverse curriculum (RC)])
    #todo(100mm, [Reserved for the RC results (Jérémy)])
    #v(6mm)
    #{
      set par(justify: false, spacing: 0pt, leading: 0.45em)
      line(length: 100%, stroke: 1pt + ink.lighten(75%))
      v(3mm)
      text(size: 17pt, weight: "bold")[References]
      v(2.5mm)
      set text(size: 13pt, fill: ink.lighten(25%))
      grid(columns: (auto, 1fr), column-gutter: 2mm, row-gutter: 2mm,
        ..references.enumerate().map(((i, r)) => ([[#(i + 1)]], r)).flatten())
      v(5mm)
      grid(columns: (auto, 1fr, auto, 1fr), column-gutter: 4mm, align: horizon,
        qr-code(code-url), qr-label([Code], [GitHub repository]),
        todo-qr, qr-label([Videos], [all test rollouts]))
    }
  ],
)

#v(5mm)

// ======================================================================
// Takeaways — full width
// ======================================================================
#block(width: 100%, breakable: false, fill: color.mix((accent, 8%), (white, 92%)), radius: 3mm, inset: 7mm, spacing: 0pt, {
  set par(justify: false, spacing: 0pt)
  grid(
    columns: (auto, 1fr, 1fr, 1fr),
    column-gutter: 10mm,
    align: (left + top, left + top, left + top, left + top),
    text(size: 30pt, weight: "bold", fill: accent)[Take- \ aways],
    ..(
      [*RSI makes learning faster, not just possible:* 29–38% fewer samples; with enough samples No RSI catches up from $t = 0$, but stays fragile from other starts.],
      [*Falls are too coarse a signal for prioritizing:* FRSI targets the right phases, but reverts to uniform once falls vanish (spinkick, ≈30M); only a small early gain on the sideflip, same final return.],
      text(fill: muted)[_RC conclusion — to be added by Jérémy_],
    ).enumerate().map(((i, t)) => grid(columns: (10mm, 1fr), column-gutter: 1mm,
      text(size: 26pt, weight: "bold", fill: accent)[#(i + 1)],
      text(size: 19pt, hyphenate: false, t))),
  )
  v(5mm)
  text(size: 16pt, fill: ink.lighten(15%))[*Limitations & next steps:* two motions, 3 seeds, evaluation every 13M samples. Next: prioritize by tracking error instead of falls; add the backflip.]
})


#v(4mm)
