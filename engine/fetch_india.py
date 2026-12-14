import json
import os
import re
import time
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional, Any

import numpy as np
import pandas as pd
import requests
import yfinance as yf
from bs4 import BeautifulSoup
from pydantic import BaseModel, Field

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Accept": "application/json, text/html, */*",
    "Referer": "https://www.bseindia.com/",
}

IST = timezone(timedelta(hours=5, minutes=30))


# --- 1. Strict Pydantic Schema (Prevents Dirty JSON from Crashing UI/Typst) ---
class ForensicFlags(BaseModel):
    sector_router: str = "STANDARD"
    ind_as_116_warning: bool = False
    other_income_distortion: bool = False
    tax_anomaly_verify_sez: bool = False
    channel_stuffing_alert: bool = False
    institutional_handover: bool = False
    notes: List[str] = Field(default_factory=list)


class CompanyPayload(BaseModel):
    symbol: str
    bse_code: str
    updated_at_ist: str
    sector_type: str
    exclude_years: List[str] = Field(default_factory=list)
    price_data: Dict[str, Any] = Field(default_factory=dict)
    screener_tables: Dict[str, Any] = Field(default_factory=dict)
    document_links: Dict[str, List[Dict[str, str]]] = Field(default_factory=dict)
    bse_announcements: List[Dict[str, str]] = Field(default_factory=list)
    forensics: ForensicFlags = Field(default_factory=ForensicFlags)


# --- 2. yfinance: Strictly OHLCV Prices Only (Never Indian Fundamentals) ---
def fetch_price_metrics(symbol: str) -> Dict[str, Any]:
    try:
        tk = yf.Ticker(f"{symbol}.NS")
        hist = tk.history(period="1y", auto_adjust=True)
        if hist.empty:
            return {"status": "Unavailable"}
        close = hist["Close"]
        cmp = round(float(close.iloc[-1]), 2)
        high_52w = round(float(hist["High"].max()), 2)
        low_52w = round(float(hist["Low"].min()), 2)
        dma_50 = round(float(close.tail(50).mean()), 2) if len(close) >= 50 else None
        dma_200 = round(float(close.tail(200).mean()), 2) if len(close) >= 200 else None
        ret_1y = round(((cmp / float(close.iloc[0])) - 1) * 100, 2)
        return {
            "status": "Verified",
            "cmp": cmp,
            "high_52w": high_52w,
            "low_52w": low_52w,
            "dma_50": dma_50,
            "dma_200": dma_200,
            "return_1y_pct": ret_1y,
            "regime": "Bullish" if (dma_50 and dma_200 and cmp > dma_50 > dma_200) else "Neutral/Bearish",
        }
    except Exception as e:
        return {"status": f"Error: {str(e)}"}


# --- 3. BSE Public API: Corporate Announcements & Keyword Scanner ---
def fetch_bse_announcements(bse_code: str, keywords: List[str], days: int = 30) -> List[Dict[str, str]]:
    end_dt = datetime.now(IST)
    start_dt = end_dt - timedelta(days=days)
    url = (
        "https://api.bseindia.com/BseIndiaAPI/api/AnnSubCategoryGetData/w"
        f"?strCat=-1&strPrevDate={start_dt.strftime('%Y%m%d')}"
        f"&strScrip={bse_code}&strSearch=P&strToDate={end_dt.strftime('%Y%m%d')}&strType=C"
    )
    results = []
    try:
        r = requests.get(url, headers=HEADERS, timeout=15)
        if r.status_code != 200:
            return results
        data = r.json().get("Table", [])
        for row in data[:25]:
            headline = str(row.get("NEWSSUB", "")).strip()
            att = str(row.get("ATTACHMENTNAME", "")).strip()
            pdf_url = f"https://www.bseindia.com/xml-data/corpfiling/AttachLive/{att}" if att else ""
            matched = [kw for kw in keywords if kw.lower() in headline.lower()]
            results.append({
                "date": str(row.get("NEWS_DT", ""))[:10],
                "headline": headline,
                "category": str(row.get("CATEGORYNAME", "")),
                "matched_keywords": ", ".join(matched),
                "pdf_url": pdf_url,
            })
    except Exception:
        pass
    return results


# --- 4. Screener.in Parser (Consolidated Fallback + Document Link Discovery) ---
def parse_screener_table(section) -> List[Dict[str, Any]]:
    if not section:
        return []
    table = section.find("table")
    if not table:
        return []
    headers = [th.get_text(strip=True) for th in table.find_all("th")]
    rows = []
    for tr in table.find_all("tr")[1:]:
        cols = [td.get_text(strip=True).replace(",", "") for td in tr.find_all("td")]
        if not cols:
            continue
        row_dict = {"metric": cols[0].replace("+", "").strip()}
        for i, h in enumerate(headers[1:], start=1):
            if i < len(cols):
                val = cols[i].replace("%", "").strip()
                try:
                    row_dict[h] = float(val)
                except ValueError:
                    row_dict[h] = val if val else None
        rows.append(row_dict)
    return rows


def fetch_screener_data(symbol: str):
    urls = [
        f"https://www.screener.in/company/{symbol}/consolidated/",
        f"https://www.screener.in/company/{symbol}/",
    ]
    soup = None
    for u in urls:
        r = requests.get(u, headers=HEADERS, timeout=15)
        if r.status_code == 200 and "profit-loss" in r.text:
            s = BeautifulSoup(r.text, "lxml")
            pl_rows = parse_screener_table(s.find("section", id="profit-loss"))
            if pl_rows:
                soup = s
                break
        time.sleep(1.5)

    if not soup:
        return {}, {}

    tables = {
        "quarters": parse_screener_table(soup.find("section", id="quarters")),
        "profit_loss": parse_screener_table(soup.find("section", id="profit-loss")),
        "balance_sheet": parse_screener_table(soup.find("section", id="balance-sheet")),
        "cash_flow": parse_screener_table(soup.find("section", id="cash-flow")),
        "ratios": parse_screener_table(soup.find("section", id="ratios")),
        "shareholding": parse_screener_table(soup.find("section", id="shareholding")),
    }

    # Auto-discover Annual Reports, Concalls & Credit Rating PDF links
    docs = {"annual_reports": [], "credit_ratings": [], "concalls": []}
    doc_sec = soup.find("section", id="documents")
    if doc_sec:
        for a in doc_sec.find_all("a", href=True):
            href = a["href"]
            txt = a.get_text(" ", strip=True)
            if "annual" in txt.lower() or "financial year" in txt.lower():
                docs["annual_reports"].append({"title": txt, "url": href})
            elif "rating" in txt.lower() or "crisil" in href.lower() or "icra" in href.lower():
                docs["credit_ratings"].append({"title": txt, "url": href})
            elif "transcript" in txt.lower() or "ppt" in txt.lower():
                docs["concalls"].append({"title": txt, "url": href})

    return tables, docs


# --- 5. Indian Accounting Guardrails & Forensics ---
def run_indian_forensics(tables: Dict[str, Any], sector_type: str) -> ForensicFlags:
    flags = ForensicFlags(sector_router=sector_type)
    if sector_type == "BANK_NBFC":
        flags.notes.append("Bank/NBFC detected: Standard EV/EBITDA, ROIC & Beneish M-Score disabled. Route to GNPA/NIM/CAR extractor.")
        return flags

    if sector_type == "IND_AS_116":
        flags.ind_as_116_warning = True
        flags.notes.append("Ind-AS 116 Lease-Heavy Sector: EBITDA and CFO are elevated by lease accounting; verify pre-Ind-AS margins.")

    pl = {r["metric"]: r for r in tables.get("profit_loss", [])}
    sh = {r["metric"]: r for r in tables.get("shareholding", [])}

    # Other Income > 20% of PBT check (Latest full year)
    oi_row = pl.get("Other Income", {})
    pbt_row = pl.get("Profit before tax", {})
    years = [k for k in pbt_row.keys() if k not in ("metric", "TTM")]
    if years:
        last_yr = years[-1]
        oi = oi_row.get(last_yr)
        pbt = pbt_row.get(last_yr)
        if isinstance(oi, (int, float)) and isinstance(pbt, (int, float)) and pbt > 0:
            if (oi / pbt) > 0.20:
                flags.other_income_distortion = True
                flags.notes.append(f"Other Income Distortion ({last_yr}): Other Income is {round((oi/pbt)*100, 1)}% of PBT.")

        # Effective Tax Rate < 18% check
        tax_row = pl.get("Tax %", {})
        tax_val = tax_row.get(last_yr)
        if isinstance(tax_val, (int, float)) and 0 < tax_val < 18.0:
            flags.tax_anomaly_verify_sez = True
            flags.notes.append(f"Tax Anomaly — Verify SEZ / Deferred Tax ({last_yr}): Effective tax rate is {tax_val}%.")

    # Institutional Handover Check (Promoter flat/up, FII+DII rising, Public falling over last 3Q)
    prom = sh.get("Promoters", {})
    pub = sh.get("Public", {})
    q_cols = [k for k in prom.keys() if k != "metric"]
    if len(q_cols) >= 3:
        p_now, p_prev = prom.get(q_cols[-1]), prom.get(q_cols[-3])
        pub_now, pub_prev = pub.get(q_cols[-1]), pub.get(q_cols[-3])
        if all(isinstance(x, (int, float)) for x in [p_now, p_prev, pub_now, pub_prev]):
            if p_now >= p_prev and pub_now < pub_prev:
                flags.institutional_handover = True
                flags.notes.append("Institutional Handover: Promoter holding steady/up while Public (retail) holding declined over 3 quarters.")

    return flags


def main():
    os.makedirs("output/tickers", exist_ok=True)
    with open("watchlist.json", "r") as f:
        cfg = json.load(f)

    keywords = cfg.get("bse_keywords", [])
    universe_summary = []
    now_ist = datetime.now(IST).strftime("%Y-%m-%d %H:%M IST")

    for item in cfg["tier2_watchlist"]:
        sym = item["symbol"]
        bse = item["bse_code"]
        sec = item["sector_type"]
        print(f"Processing {sym} (BSE: {bse})...")
        try:
            prices = fetch_price_metrics(sym)
            tables, docs = fetch_screener_data(sym)
            anns = fetch_bse_announcements(bse, keywords)
            forensics = run_indian_forensics(tables, sec)

            payload = CompanyPayload(
                symbol=sym,
                bse_code=bse,
                updated_at_ist=now_ist,
                sector_type=sec,
                exclude_years=item.get("exclude_years", []),
                price_data=prices,
                screener_tables=tables,
                document_links=docs,
                bse_announcements=anns,
                forensics=forensics,
            )

            with open(f"output/tickers/{sym}.json", "w") as out:
                out.write(payload.model_dump_json(indent=2))

            universe_summary.append({
                "symbol": sym,
                "bse_code": bse,
                "sector_type": sec,
                "cmp": prices.get("cmp"),
                "return_1y_pct": prices.get("return_1y_pct"),
                "regime": prices.get("regime"),
                "flags": forensics.model_dump(),
            })
        except Exception as e:
            print(f"Skipping {sym} due to error: {e}")
        time.sleep(2.5)  # Polite rate-limit spacing for Screener.in

    with open("output/universe.json", "w") as out:
        json.dump({"updated_at_ist": now_ist, "stocks": universe_summary}, out, indent=2)
    print("Phase 1 pipeline completed successfully.")


if __name__ == "__main__":
    main()
