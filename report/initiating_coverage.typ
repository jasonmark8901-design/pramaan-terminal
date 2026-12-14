#let data = json("/" + sys.inputs.data_path)
#let intel = data.at("document_intel", default: (:))
#let price = data.at("price_data", default: (:))
#let foren = data.at("forensics", default: (:))
#let quant = data.at("quant", default: (:))
#let tables = data.at("screener_tables", default: (:))

#set page(
  paper: "a4",
  margin: (top: 18mm, bottom: 18mm, left: 13mm, right: 13mm),
  header: [
    #set text(size: 7.5pt, fill: luma(100))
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

#set text(font: ("Liberation Sans", "DejaVu Sans", "New Computer Modern"), size: 8.8pt, fill: luma(25))
#show heading.where(level: 2): it => [
  #v(6pt)
  #text(fill: rgb("#0f172a"), size: 11pt, weight: "bold")[#it.body]
  #line(length: 100%, stroke: 0.8pt + rgb("#0284c7"))
  #v(4pt)
]

#let render_table(title, rows, max_cols: 10) = {
  if rows.len() > 0 {
    let cols = rows.first().keys().filter(k => k != "metric")
    let recent = cols.slice(calc.max(0, cols.len() - max_cols))
    table(
      columns: (2.1fr,) + (1fr,) * recent.len(),
      stroke: 0.35pt + luma(210),
      inset: 3.5pt,
      fill: (x, y) => if y == 0 { rgb("#0f172a") } else if calc.rem(y, 2) == 0 { rgb("#f8fafc") } else { white },
      table.header(
        text(fill: white, weight: "bold", size: 7.5pt)[#title],
        ..recent.map(c => text(fill: white, weight: "bold", size: 7.5pt)[#c])
      ),
      ..rows.map(row => (
        text(weight: "bold", size: 7.5pt)[#row.at("metric", default: "")],
        ..recent.map(c => text(size: 7.5pt)[#row.at(c, default: "-")])
      )).flatten()
    )
  }
}

// ================= PAGE 1: COVER & EXECUTIVE TEAR SHEET =================
#rect(fill: rgb("#0f172a"), width: 100%, inset: 14pt, radius: 4pt)[
  #text(fill: rgb("#38bdf8"), size: 8.5pt, weight: "bold")[PRAMAAN INSTITUTIONAL RESEARCH — INITIATING COVERAGE] \
  #v(4pt)
  #text(fill: white, size: 20pt, weight: "bold")[#data.symbol] #h(10pt)
  #text(fill: luma(190), size: 10pt)[BSE: #data.bse_code | Classification: #data.sector_type]
  #h(1fr)
  #box(fill: rgb("#0284c7"), inset: (x: 10pt, y: 5pt), radius: 3pt)[
    #text(fill: white, size: 11pt, weight: "bold")[#quant.at("rating", default: "REVIEW")]
  ]
]

#v(8pt)
#grid(
  columns: (1fr, 1fr, 1fr, 1fr),
  gutter: 8pt,
  rect(stroke: 0.6pt + luma(200), inset: 8pt, radius: 3pt)[*CMP (NSE)* \ #text(size: 13pt, weight: "bold")[₹#price.at("cmp", default: "N/A")] \ #text(size: 7.5pt, fill: luma(100))[52W: ₹#price.at("low_52w", default: "-") – ₹#price.at("high_52w", default: "-")]],
  rect(stroke: 0.6pt + luma(200), inset: 8pt, radius: 3pt)[*Base Target Price* \ #text(size: 13pt, weight: "bold", fill: rgb("#0284c7"))[₹#quant.at("target_price_base", default: "N/A")] \ #text(size: 7.5pt, fill: luma(100))[Implied Upside: #quant.at("implied_upside_pct", default: "-")%]],
  rect(stroke: 0.6pt + luma(200), inset: 8pt, radius: 3pt)[*Reverse-DCF Implied* \ #text(size: 13pt, weight: "bold")[#quant.at("reverse_dcf_implied_cagr_pct", default: "N/A")%] \ #text(size: 7.5pt, fill: luma(100))[5Y Hist. Sales CAGR: #quant.at("hist_5y_sales_cagr_pct", default: "-")%]],
  rect(stroke: 0.6pt + luma(200), inset: 8pt, radius: 3pt)[*Technical Regime* \ #text(size: 12pt, weight: "bold")[#price.at("regime", default: "N/A")] \ #text(size: 7.5pt, fill: luma(100))[1Y Return: #price.at("return_1y_pct", default: "-")%]],
)

== 1. Executive Business Overview (Primary Filing Backed)
#intel.at("business_overview", default: "Not Disclosed")

== 2. Core Investment Thesis & Key Catalysts
#let thesis = intel.at("investment_thesis_and_catalysts", default: ())
#if thesis.len() > 0 [ #for item in thesis [ - #item ] ] else [ - Not Disclosed ]

== 3. 8-Year Revenue, Operating Profit & Margin Trajectory
#image("/output/charts/" + data.symbol + "_rev.svg", width: 100%)

#pagebreak()

// ================= PAGE 2: BUSINESS, SEGMENTS & UNIT ECONOMICS =================
== 4. Segment, Geography & Brand Portfolio Mix
#let segs = intel.at("segment_and_geo_mix", default: ())
#if segs.len() > 0 [ #for item in segs [ - #item ] ] else [ - Not Disclosed ]
#for item in intel.at("product_and_brand_portfolio", default: ()) [ - #item ]

== 5. Unit Economics, Operating Drivers & Capex Runway
#let units = intel.at("unit_economics_and_drivers", default: ())
#if units.len() > 0 [ #for item in units [ - #item ] ] else [ - Not Disclosed ]
#for item in intel.at("capex_and_expansion_pipeline", default: ()) [ - #item ]

== 6. Capex-to-Cash-Flow Inflection Tracker
#image("/output/charts/" + data.symbol + "_capex.svg", width: 100%)

#pagebreak()

// ================= PAGE 3: FORENSICS, 5-STEP DUPONT & CREDIT =================
== 7. Indian Accounting Guardrails & Forensic Scorecard
#grid(
  columns: (1fr, 1fr),
  gutter: 8pt,
  rect(fill: rgb("#f8fafc"), stroke: 0.5pt + luma(200), inset: 8pt)[
    *Altman Z-Score:* #quant.at("altman_z_score", default: "N/A") \
    _Verdict:_ #quant.at("altman_zone", default: "N/A")
  ],
  rect(fill: rgb("#f8fafc"), stroke: 0.5pt + luma(200), inset: 8pt)[
    *Beneish M-Score Proxy:* #quant.at("beneish_m_score", default: "N/A") \
    _Verdict:_ #quant.at("beneish_verdict", default: "N/A")
  ],
)
#v(4pt)
#let fnotes = foren.at("notes", default: ())
#if fnotes.len() > 0 [ #for note in fnotes [ - *Audit Flag:* #note ] ] else [ - No automated forensic anomalies triggered. ]

== 8. 5-Step DuPont ROE Decomposition (Last 6 Years)
#let dp = quant.at("dupont_5step", default: ())
#if dp.len() > 0 [
  #table(
    columns: (1.2fr, 1fr, 1fr, 1fr, 1fr, 1fr, 1fr),
    stroke: 0.35pt + luma(210),
    inset: 4.5pt,
    fill: (x, y) => if y == 0 { rgb("#0f172a") } else { white },
    table.header(
      text(fill: white, weight: "bold")[Year],
      text(fill: white, weight: "bold")[Tax Burden],
      text(fill: white, weight: "bold")[Int. Burden],
      text(fill: white, weight: "bold")[EBIT Mgn %],
      text(fill: white, weight: "bold")[Asset Turn],
      text(fill: white, weight: "bold")[Leverage],
      text(fill: white, weight: "bold")[ROE %],
    ),
    ..dp.map(r => (
      [*#r.year*], [#r.tax_burden], [#r.interest_burden], [#r.ebit_margin_pct%], [#r.asset_turnover], [#r.leverage], [*#r.roe_pct%*]
    )).flatten()
  )
]

== 9. Capital Efficiency (ROCE %) vs. Working Capital Cycle
#image("/output/charts/" + data.symbol + "_roce.svg", width: 100%)

#pagebreak()

// ================= PAGE 4: CREDIT RATING, LIQUIDITY & RISKS =================
== 10. Credit Rating Rationale & Liquidity Profile
#let credits = intel.at("credit_rating_and_liquidity", default: ())
#if credits.len() > 0 [ #for item in credits [ - #item ] ] else [ - Not Disclosed ]

== 11. Key Operating, Governance & Thesis Risks
#let risks = intel.at("key_risks_and_flags", default: ())
#if risks.len() > 0 [ #for item in risks [ - *Risk:* #item ] ] else [ - Not Disclosed ]

#pagebreak()

// ================= PAGE 5: VALUATION, SENSITIVITY & MONTE CARLO =================
== 12. Valuation Scenarios, 2D Sensitivity & Monte Carlo Distribution
#grid(
  columns: (1fr, 1fr, 1fr),
  gutter: 8pt,
  rect(stroke: 0.5pt + luma(200), inset: 8pt)[*Bear Case Target* \ #text(size: 12pt, weight: "bold")[₹#quant.at("bear_target", default: "N/A")] \ P10 Monte Carlo: ₹#quant.at("mc_p10", default: "-")],
  rect(fill: rgb("#f0f9ff"), stroke: 0.8pt + rgb("#0284c7"), inset: 8pt)[*Base Case Target* \ #text(size: 12pt, weight: "bold", fill: rgb("#0284c7"))[₹#quant.at("target_price_base", default: "N/A")] \ P50 Median: ₹#quant.at("mc_p50", default: "-")],
  rect(stroke: 0.5pt + luma(200), inset: 8pt)[*Bull Case Target* \ #text(size: 12pt, weight: "bold")[₹#quant.at("bull_target", default: "N/A")] \ P90 Monte Carlo: ₹#quant.at("mc_p90", default: "-")],
)
#v(6pt)
#let sens = quant.at("sensitivity_matrix", default: ())
#if sens.len() > 0 [
  #let scols = sens.first().keys().filter(k => k != "wacc")
  #table(
    columns: (1.2fr,) + (1fr,) * scols.len(),
    stroke: 0.35pt + luma(210),
    inset: 4pt,
    fill: (x, y) => if y == 0 { rgb("#0f172a") } else { white },
    table.header(
      text(fill: white, weight: "bold")[WACC \ Term. G],
      ..scols.map(c => text(fill: white, weight: "bold")[#c])
    ),
    ..sens.map(r => (
      [*#r.wacc*],
      ..scols.map(c => [₹#r.at(c, default: "-")])
    )).flatten()
  )
]
#v(6pt)
#image("/output/charts/" + data.symbol + "_mc.svg", width: 100%)

#pagebreak()

// ================= PAGE 6: INSTITUTIONAL OWNERSHIP & SHAREHOLDING =================
== 13. Shareholding Pattern & Institutional Handover
#image("/output/charts/" + data.symbol + "_sh.svg", width: 100%)
#v(6pt)
#render_table("Quarterly Shareholding (%)", tables.at("shareholding", default: ()), max_cols: 10)

#pagebreak()

// ================= PAGE 7+: FULL 10-YEAR FINANCIAL STATEMENTS =================
== 14. 10-Year Historical Profit & Loss Statement (Rs. Crores)
#render_table("Profit & Loss", tables.at("profit_loss", default: ()), max_cols: 10)

== 15. Quarterly Results Trajectory (Rs. Crores)
#render_table("Quarters", tables.at("quarters", default: ()), max_cols: 10)

#pagebreak()

== 16. 10-Year Balance Sheet Statement (Rs. Crores)
#render_table("Balance Sheet", tables.at("balance_sheet", default: ()), max_cols: 10)

== 17. 10-Year Cash Flow Statement & Efficiency Ratios (Rs. Crores)
#render_table("Cash Flow", tables.at("cash_flow", default: ()), max_cols: 10)
#v(6pt)
#render_table("Efficiency Ratios", tables.at("ratios", default: ()), max_cols: 10)
