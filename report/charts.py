import os
from typing import Any, Dict, List

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def _get_row(table: List[Dict[str, Any]], name: str) -> Dict[str, Any]:
    for r in table:
        if r.get("metric", "").lower() == name.lower():
            return r
    return {}


def compute_institutional_quant(payload: Dict[str, Any]) -> Dict[str, Any]:
    tables = payload.get("screener_tables", {})
    pl = tables.get("profit_loss", [])
    bs = tables.get("balance_sheet", [])
    cf = tables.get("cash_flow", [])
    price = payload.get("price_data", {})
    cmp = float(price.get("cmp") or 0)

    sales_r = _get_row(pl, "Sales")
    op_r = _get_row(pl, "Operating Profit")
    pbt_r = _get_row(pl, "Profit before tax")
    pat_r = _get_row(pl, "Net Profit")
    eps_r = _get_row(pl, "EPS in Rs")
    dep_r = _get_row(pl, "Depreciation")

    eq_r = _get_row(bs, "Equity Capital")
    res_r = _get_row(bs, "Reserves")
    borr_r = _get_row(bs, "Borrowings")
    ta_r = _get_row(bs, "Total Assets")
    fa_r = _get_row(bs, "Fixed Assets")
    oth_a_r = _get_row(bs, "Other Assets")
    oth_l_r = _get_row(bs, "Other Liabilities")

    cfo_r = _get_row(cf, "Cash from Operating Activity")
    fcf_r = _get_row(cf, "Free Cash Flow")

    years = [k for k in sales_r.keys() if k not in ("metric", "TTM") and isinstance(sales_r.get(k), (int, float))]

    # 1. 5-Step DuPont ROE Decomposition (Last 6 Years)
    dupont = []
    for y in years[-6:]:
        s = float(sales_r.get(y) or 0)
        pbt = float(pbt_r.get(y) or 0)
        pat = float(pat_r.get(y) or 0)
        ebit = float(op_r.get(y) or 0) - float(dep_r.get(y) or 0)
        ta = float(ta_r.get(y) or 0)
        nw = float(eq_r.get(y) or 0) + float(res_r.get(y) or 0)
        if s > 0 and ta > 0 and nw > 0 and pbt != 0 and ebit != 0:
            dupont.append({
                "year": y,
                "tax_burden": round(pat / pbt, 2),
                "interest_burden": round(pbt / ebit, 2),
                "ebit_margin_pct": round((ebit / s) * 100, 1),
                "asset_turnover": round(s / ta, 2),
                "leverage": round(ta / nw, 2),
                "roe_pct": round((pat / nw) * 100, 1),
            })

    # 2. Altman Z-Score & Beneish M-Score Proxy (Non-Banks)
    z_score, z_zone = None, "N/A (Bank/NBFC)"
    beneish_m, beneish_verdict = None, "N/A (Bank/NBFC)"
    if payload.get("sector_type") != "BANK_NBFC" and len(years) >= 2:
        y1, y0 = years[-1], years[-2]
        ta1 = max(float(ta_r.get(y1) or 1), 1.0)
        wc1 = float(oth_a_r.get(y1) or 0) - float(oth_l_r.get(y1) or 0)
        re1 = float(res_r.get(y1) or 0)
        ebit1 = float(op_r.get(y1) or 0) - float(dep_r.get(y1) or 0)
        s1 = float(sales_r.get(y1) or 0)
        tl1 = max(float(borr_r.get(y1) or 0) + float(oth_l_r.get(y1) or 1), 1.0)
        nw1 = float(eq_r.get(y1) or 0) + re1
        z = 1.2 * (wc1 / ta1) + 1.4 * (re1 / ta1) + 3.3 * (ebit1 / ta1) + 0.6 * (nw1 / tl1) + 1.0 * (s1 / ta1)
        z_score = round(z, 2)
        z_zone = "Safe Zone (>2.99)" if z > 2.99 else ("Grey Zone (1.81-2.99)" if z > 1.81 else "Distress Risk (<1.81)")

        s0 = max(float(sales_r.get(y0) or 1), 1.0)
        pat1 = float(pat_r.get(y1) or 0)
        cfo1 = float(cfo_r.get(y1) or 0)
        sgi = s1 / s0
        tata = (pat1 - cfo1) / ta1
        depi_num = float(dep_r.get(y0) or 1) / max(float(fa_r.get(y0) or 1), 1.0)
        depi_den = max(float(dep_r.get(y1) or 1) / max(float(fa_r.get(y1) or 1), 1.0), 0.01)
        m_val = -4.84 + 0.892 * sgi + 0.115 * (depi_num / depi_den) + 4.679 * tata
        beneish_m = round(m_val, 2)
        beneish_verdict = "Clean Earnings (<-1.78)" if m_val < -1.78 else "Elevated Accruals (>-1.78)"

    # 3. Reverse DCF, 2D Sensitivity Matrix & Monte Carlo Valuation
    ttm_eps = float(eps_r.get("TTM") or eps_r.get(years[-1]) or 0) if years else 0
    ttm_pat = float(pat_r.get("TTM") or pat_r.get(years[-1]) or 0) if years else 0
    last_fcf = float(fcf_r.get(years[-1]) or 0) if years else 0
    fcf_conv = max(0.35, min(1.10, last_fcf / ttm_pat)) if ttm_pat > 0 and last_fcf > 0 else 0.65

    wacc, tg = 0.115, 0.055

    def dcf_ps(g: float, w: float = wacc, term_g: float = tg) -> float:
        if ttm_eps <= 0:
            return 0.0
        fcf = ttm_eps * fcf_conv
        pv = 0.0
        for t in range(1, 11):
            fcf *= (1 + g)
            pv += fcf / ((1 + w) ** t)
        tv = (fcf * (1 + term_g)) / max(w - term_g, 0.02)
        pv += tv / ((1 + w) ** 10)
        return round(pv, 1)

    implied_cagr = None
    if cmp > 0 and ttm_eps > 0:
        lo, hi = -0.10, 0.50
        for _ in range(40):
            mid = (lo + hi) / 2
            if dcf_ps(mid) < cmp:
                lo = mid
            else:
                hi = mid
        implied_cagr = round(((lo + hi) / 2) * 100, 1)

    hist_5y_cagr = None
    if len(years) >= 6:
        s_start, s_end = float(sales_r.get(years[-6]) or 0), float(sales_r.get(years[-1]) or 0)
        if s_start > 0 and s_end > 0:
            hist_5y_cagr = round(((s_end / s_start) ** (1 / 5) - 1) * 100, 1)

    base_g = min(0.24, max(0.10, (hist_5y_cagr or 15.0) / 100.0))
    bear_iv = dcf_ps(max(0.06, base_g - 0.05), wacc + 0.01, tg - 0.005)
    base_iv = dcf_ps(base_g, wacc, tg)
    bull_iv = dcf_ps(base_g + 0.04, wacc - 0.005, tg + 0.005)

    wacc_grid = [0.10, 0.11, 0.115, 0.125, 0.135]
    tg_grid = [0.045, 0.05, 0.055, 0.06, 0.065]
    sensitivity_matrix = []
    for w_val in wacc_grid:
        row = {"wacc": f"{round(w_val * 100, 1)}%"}
        for t_val in tg_grid:
            row[f"TG {round(t_val * 100, 1)}%"] = dcf_ps(base_g, w_val, t_val)
        sensitivity_matrix.append(row)

    rng = np.random.default_rng(42)
    sim_g = rng.normal(base_g, 0.035, 1000)
    sim_w = rng.normal(wacc, 0.01, 1000)
    sim_vals = [dcf_ps(float(g), float(max(0.085, w))) for g, w in zip(sim_g, sim_w)]
    mc_p10 = round(float(np.percentile(sim_vals, 10)), 1) if sim_vals else 0
    mc_p50 = round(float(np.percentile(sim_vals, 50)), 1) if sim_vals else 0
    mc_p90 = round(float(np.percentile(sim_vals, 90)), 1) if sim_vals else 0

    upside_pct = round(((base_iv / cmp) - 1) * 100, 1) if cmp > 0 and base_iv > 0 else None
    rating = "HOLD"
    if upside_pct is not None:
        rating = "BUY" if upside_pct >= 20 else ("ACCUMULATE" if upside_pct >= 5 else ("HOLD" if upside_pct >= -10 else "REDUCE"))

    return {
        "rating": rating,
        "target_price_base": base_iv,
        "bear_target": bear_iv,
        "bull_target": bull_iv,
        "implied_upside_pct": upside_pct,
        "hist_5y_sales_cagr_pct": hist_5y_cagr,
        "reverse_dcf_implied_cagr_pct": implied_cagr,
        "wacc_used_pct": round(wacc * 100, 1),
        "terminal_growth_pct": round(tg * 100, 1),
        "mc_p10": mc_p10,
        "mc_p50": mc_p50,
        "mc_p90": mc_p90,
        "altman_z_score": z_score,
        "altman_zone": z_zone,
        "beneish_m_score": beneish_m,
        "beneish_verdict": beneish_verdict,
        "dupont_5step": dupont,
        "sensitivity_matrix": sensitivity_matrix,
        "sim_distribution": sim_vals[:200],
    }


def generate_svgs(symbol: str, payload: Dict[str, Any], quant: Dict[str, Any], out_dir: str):
    os.makedirs(out_dir, exist_ok=True)
    tables = payload.get("screener_tables", {})
    pl = tables.get("profit_loss", [])
    bs = tables.get("balance_sheet", [])
    cf = tables.get("cash_flow", [])
    ratios = tables.get("ratios", [])
    sh = tables.get("shareholding", [])
    cmp = float(payload.get("price_data", {}).get("cmp") or 0)

    sales_r = _get_row(pl, "Sales")
    op_r = _get_row(pl, "Operating Profit")
    opm_r = _get_row(pl, "OPM %")
    years = [k for k in sales_r.keys() if k not in ("metric", "TTM") and isinstance(sales_r.get(k), (int, float))][-8:]

    plt.rcParams.update({"font.size": 8.5, "axes.edgecolor": "#cbd5e1", "axes.linewidth": 0.7})

    # Chart 1: Revenue, Operating Profit & OPM %
    fig, ax1 = plt.subplots(figsize=(6.4, 2.5))
    if years:
        x = np.arange(len(years))
        ax1.bar(x - 0.18, [float(sales_r.get(y) or 0) for y in years], width=0.35, color="#0f172a", label="Sales (Rs Cr)")
        ax1.bar(x + 0.18, [float(op_r.get(y) or 0) for y in years], width=0.35, color="#0284c7", label="Operating Profit (Rs Cr)")
        ax1.set_xticks(x)
        ax1.set_xticklabels([y.replace("Mar ", "FY") for y in years])
        ax1.set_ylabel("Rs. Crores")
        ax2 = ax1.twinx()
        ax2.plot(x, [float(opm_r.get(y) or 0) for y in years], color="#16a34a", marker="o", linewidth=1.8, label="OPM %")
        ax2.set_ylabel("OPM %", color="#16a34a")
        ax1.set_title(f"{symbol}: 8-Year Revenue, Operating Profit & Margin Trajectory", fontweight="bold", pad=8)
        ax1.legend(loc="upper left", frameon=False, fontsize=7.5)
    plt.tight_layout()
    plt.savefig(os.path.join(out_dir, f"{symbol}_rev.svg"), format="svg")
    plt.close(fig)

    # Chart 2: ROCE % vs. Cash Conversion Cycle
    roce_r = _get_row(ratios, "ROCE %")
    ccc_r = _get_row(ratios, "Cash Conversion Cycle")
    fig, ax1 = plt.subplots(figsize=(6.4, 2.4))
    if years and roce_r:
        x = np.arange(len(years))
        ax1.plot(x, [float(roce_r.get(y) or 0) for y in years], color="#0284c7", marker="s", linewidth=2, label="ROCE %")
        ax1.set_xticks(x)
        ax1.set_xticklabels([y.replace("Mar ", "FY") for y in years])
        ax1.set_ylabel("ROCE %", color="#0284c7")
        ax2 = ax1.twinx()
        ax2.bar(x, [float(ccc_r.get(y) or 0) for y in years], width=0.35, alpha=0.3, color="#f59e0b", label="CCC (Days)")
        ax2.set_ylabel("CCC (Days)", color="#b45309")
        ax1.set_title(f"{symbol}: Capital Efficiency (ROCE %) vs. Working Capital Cycle", fontweight="bold", pad=8)
    plt.tight_layout()
    plt.savefig(os.path.join(out_dir, f"{symbol}_roce.svg"), format="svg")
    plt.close(fig)

    # Chart 3: Capex-to-Cash-Flow Inflection Tracker (Gross Block+CWIP vs CFO & FCF)
    fa_r, cwip_r = _get_row(bs, "Fixed Assets"), _get_row(bs, "CWIP")
    cfo_r, fcf_r = _get_row(cf, "Cash from Operating Activity"), _get_row(cf, "Free Cash Flow")
    fig, ax1 = plt.subplots(figsize=(6.4, 2.4))
    if years and fa_r:
        x = np.arange(len(years))
        block = [float(fa_r.get(y) or 0) + float(cwip_r.get(y) or 0) for y in years]
        cfo_v = [float(cfo_r.get(y) or 0) for y in years]
        fcf_v = [float(fcf_r.get(y) or 0) for y in years]
        ax1.bar(x, block, width=0.45, color="#e2e8f0", edgecolor="#94a3b8", label="Net Block + CWIP (Rs Cr)")
        ax1.set_xticks(x)
        ax1.set_xticklabels([y.replace("Mar ", "FY") for y in years])
        ax1.set_ylabel("Fixed Assets + CWIP (Rs Cr)")
        ax2 = ax1.twinx()
        ax2.plot(x, cfo_v, color="#0284c7", marker="o", linewidth=1.8, label="CFO (Rs Cr)")
        ax2.plot(x, fcf_v, color="#16a34a", marker="^", linewidth=1.8, label="FCF (Rs Cr)")
        ax2.set_ylabel("CFO / FCF (Rs Cr)")
        ax1.set_title(f"{symbol}: Capex-to-Cash-Flow Inflection Tracker", fontweight="bold", pad=8)
        ax2.legend(loc="upper left", frameon=False, fontsize=7.5)
    plt.tight_layout()
    plt.savefig(os.path.join(out_dir, f"{symbol}_capex.svg"), format="svg")
    plt.close(fig)

    # Chart 4: Shareholding Pattern
    prom_r, fii_r, dii_r, pub_r = _get_row(sh, "Promoters"), _get_row(sh, "FIIs"), _get_row(sh, "DIIs"), _get_row(sh, "Public")
    q_cols = [k for k in prom_r.keys() if k != "metric" and isinstance(prom_r.get(k), (int, float))][-8:]
    fig, ax = plt.subplots(figsize=(6.4, 2.4))
    if q_cols:
        x = np.arange(len(q_cols))
        p_v = np.array([float(prom_r.get(q) or 0) for q in q_cols])
        f_v = np.array([float(fii_r.get(q) or 0) for q in q_cols])
        d_v = np.array([float(dii_r.get(q) or 0) for q in q_cols])
        u_v = np.array([float(pub_r.get(q) or 0) for q in q_cols])
        ax.bar(x, p_v, color="#0f172a", label="Promoters")
        ax.bar(x, f_v, bottom=p_v, color="#0284c7", label="FIIs")
        ax.bar(x, d_v, bottom=p_v + f_v, color="#16a34a", label="DIIs")
        ax.bar(x, u_v, bottom=p_v + f_v + d_v, color="#94a3b8", label="Public")
        ax.set_xticks(x)
        ax.set_xticklabels(q_cols, rotation=15, fontsize=7.5)
        ax.set_ylabel("Ownership %")
        ax.set_title(f"{symbol}: Institutional Ownership & Handover Trend", fontweight="bold", pad=8)
        ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.18), ncol=4, frameon=False, fontsize=7.5)
    plt.tight_layout()
    plt.savefig(os.path.join(out_dir, f"{symbol}_sh.svg"), format="svg")
    plt.close(fig)

    # Chart 5: Monte Carlo Intrinsic Value Distribution
    sims = quant.get("sim_distribution", [])
    fig, ax = plt.subplots(figsize=(6.4, 2.4))
    if sims and max(sims) > 0:
        ax.hist(sims, bins=25, color="#38bdf8", edgecolor="#0284c7", alpha=0.75)
        if cmp > 0:
            ax.axvline(cmp, color="#dc2626", linestyle="--", linewidth=1.8, label=f"CMP: Rs {cmp:,.0f}")
        ax.axvline(quant.get("mc_p50", 0), color="#0f172a", linestyle="-", linewidth=1.8, label=f"Median IV: Rs {quant.get('mc_p50', 0):,.0f}")
        ax.set_xlabel("Intrinsic Value per Share (Rs.)")
        ax.set_ylabel("Frequency")
        ax.set_title(f"{symbol}: Monte Carlo Valuation Distribution (WACC 11.5%, TG 5.5%)", fontweight="bold", pad=8)
        ax.legend(frameon=False, fontsize=8)
    plt.tight_layout()
    plt.savefig(os.path.join(out_dir, f"{symbol}_mc.svg"), format="svg")
    plt.close(fig)
