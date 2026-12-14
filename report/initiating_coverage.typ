#let data = json("/" + sys.inputs.data_path)
#let intel = data.at("document_intel", default: (:))
#let price = data.at("price_data", default: (:))
#let foren = data.at("forensics", default: (:))

#set page(
  paper: "a4",
  margin: (top: 18mm, bottom: 18mm, left: 15mm, right: 15mm),
  header: [
    #set text(size: 8pt, fill: luma(100))
    *PRAMAAN INSTITUTIONAL RESEARCH* | #data.symbol (BSE: #data.bse_code)
    #h(1fr)
    Updated: #data.updated_at_ist
    #line(length: 100%, stroke: 0.4pt + luma(200))
  ],
  footer: [
    #line(length: 100%, stroke: 0.4pt + luma(200))
    #set text(size: 7.5pt, fill: luma(110))
    Zero-Fabrication Primary Filing & Exchange Data | Strictly for Institutional Research
    #h(1fr)
    Page #context counter(page).display() of #context counter(page).final().first()
  ]
)

#set text(font: ("Liberation Sans", "DejaVu Sans", "New Computer Modern"), size: 9.5pt, fill: luma(25))

// --- PAGE 1: INSTITUTIONAL TEAR SHEET ---
#rect(fill: rgb("#0f172a"), width: 100%, inset: 12pt, radius: 4pt)[
  #text(fill: rgb("#38bdf8"), size: 8.5pt, weight: "bold")[PRAMAAN RESEARCH — INITIATING COVERAGE DOSSIER] \
  #text(fill: white, size: 18pt, weight: "bold")[#data.symbol] #h(8pt)
  #text(fill: luma(180), size: 10pt)[BSE: #data.bse_code | Sector Classification: #data.sector_type]
]

#v(8pt)
#grid(
  columns: (1fr, 1fr, 1fr, 1fr),
  gutter: 8pt,
  rect(stroke: 0.6pt + luma(210), inset: 8pt, radius: 3pt)[*CMP (NSE)* \ #text(size: 13pt, weight: "bold")[₹#price.at("cmp", default: "N/A")]],
  rect(stroke: 0.6pt + luma(210), inset: 8pt, radius: 3pt)[*52W Range* \ #text(size: 11pt)[₹#price.at("low_52w", default: "N/A") – ₹#price.at("high_52w", default: "N/A")]],
  rect(stroke: 0.6pt + luma(210), inset: 8pt, radius: 3pt)[*1Y Return* \ #text(size: 13pt, weight: "bold")[#price.at("return_1y_pct", default: "N/A")%]],
  rect(stroke: 0.6pt + luma(210), inset: 8pt, radius: 3pt)[*Trend Regime* \ #text(size: 13pt, weight: "bold")[#price.at("regime", default: "N/A")]],
)

#v(10pt)
== 1. Business Model & Executive Overview (Primary Filing Backed)
#intel.at("business_overview", default: "Not Disclosed")

#v(8pt)
== 2. Segment, Geography & Product Portfolio Mix
#let segs = intel.at("segment_and_geo_mix", default: ())
#if segs.len() > 0 [
  #for item in segs [
    - #item
  ]
] else [
  - Not Disclosed
]
#for item in intel.at("product_and_brand_portfolio", default: ()) [
  - #item
]

#v(8pt)
== 3. Unit Economics, Operations & Capex Runway
#let units = intel.at("unit_economics_and_drivers", default: ())
#if units.len() > 0 [
  #for item in units [
    - #item
  ]
] else [
  - Not Disclosed
]
#for item in intel.at("capex_and_expansion_pipeline", default: ()) [
  - #item
]

#pagebreak()

// --- PAGE 2: FORENSICS, CREDIT RATING & GOVERNANCE AUDIT ---
== 4. Indian Accounting Guardrails & Forensic Audit
#let fnotes = foren.at("notes", default: ())
#if fnotes.len() > 0 [
  #for note in fnotes [
    - *Audit Note:* #note
  ]
] else [
  - No automated forensic anomalies triggered.
]

#v(8pt)
== 5. Credit Rating Rationale & Liquidity Profile
#let credits = intel.at("credit_rating_and_liquidity", default: ())
#if credits.len() > 0 [
  #for item in credits [
    - #item
  ]
] else [
  - Not Disclosed
]

#v(8pt)
== 6. Key Operating & Governance Risks
#let risks = intel.at("key_risks_and_flags", default: ())
#if risks.len() > 0 [
  #for item in risks [
    - #item
  ]
] else [
  - Not Disclosed
]

#pagebreak()

// --- PAGE 3+: HISTORICAL 10-YEAR FINANCIAL TABLES ---
== 7. Historical Profit & Loss Statement (Rs. Crores)
#let pl = data.at("screener_tables", default: (:)).at("profit_loss", default: ())
#if pl.len() > 0 [
  #let cols = pl.first().keys().filter(k => k != "metric")
  #let recent = cols.slice(calc.max(0, cols.len() - 7))
  #table(
    columns: (2.2fr,) + (1fr,) * recent.len(),
    stroke: 0.4pt + luma(210),
    fill: (x, y) => if y == 0 { rgb("#f1f5f9") } else { white },
    table.header([*Metric*], ..recent.map(c => [*#c*])),
    ..pl.map(row => (
      [*#row.at("metric", default: "")*],
      ..recent.map(c => [#row.at(c, default: "-")])
    )).flatten()
  )
]

#v(10pt)
== 8. Balance Sheet Summary (Rs. Crores)
#let bs = data.at("screener_tables", default: (:)).at("balance_sheet", default: ())
#if bs.len() > 0 [
  #let cols = bs.first().keys().filter(k => k != "metric")
  #let recent = cols.slice(calc.max(0, cols.len() - 7))
  #table(
    columns: (2.2fr,) + (1fr,) * recent.len(),
    stroke: 0.4pt + luma(210),
    fill: (x, y) => if y == 0 { rgb("#f1f5f9") } else { white },
    table.header([*Balance Sheet*], ..recent.map(c => [*#c*])),
    ..bs.map(row => (
      [*#row.at("metric", default: "")*],
      ..recent.map(c => [#row.at(c, default: "-")])
    )).flatten()
  )
]
