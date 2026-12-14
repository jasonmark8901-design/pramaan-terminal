import io
import json
import os
import time
from typing import Any, Dict, List

import fitz  # PyMuPDF
import requests
from google import genai
from google.genai import types
from pydantic import BaseModel, Field

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Referer": "https://www.screener.in/",
}

SLICE_KEYWORDS = [
    "segment", "revenue mix", "store", "capacity", "capex", "utilization",
    "unit economics", "guidance", "outlook", "margin", "liquidity",
    "debt maturity", "working capital", "gnpa", "nnpa", "nim", "car",
    "related party", "management discussion"
]


class ExtractedIntelligence(BaseModel):
    business_overview: str = Field(default="Not Disclosed")
    segment_and_geo_mix: List[str] = Field(default_factory=list)
    product_and_brand_portfolio: List[str] = Field(default_factory=list)
    unit_economics_and_drivers: List[str] = Field(default_factory=list)
    capex_and_expansion_pipeline: List[str] = Field(default_factory=list)
    credit_rating_and_liquidity: List[str] = Field(default_factory=list)
    bank_nbfc_metrics: Dict[str, str] = Field(default_factory=dict)
    key_risks_and_flags: List[str] = Field(default_factory=list)
    citations: List[str] = Field(default_factory=list)


def download_and_slice_pdf(url: str, max_pages: int = 18) -> str:
    r = requests.get(url, headers=HEADERS, timeout=25)
    if r.status_code != 200 or b"%PDF" not in r.content[:1024]:
        return ""
    doc = fitz.open(stream=io.BytesIO(r.content), filetype="pdf")
    total_pages = len(doc)

    # Short documents (Investor PPTs / Rating Rationales <= 35 pages): take first 25 pages
    if total_pages <= 35:
        selected = list(range(min(total_pages, 25)))
    else:
        # Long Annual Reports (300+ pages): keyword-score pages to protect Gemini quota
        scored = []
        for idx in range(total_pages):
            txt = doc[idx].get_text("text").lower()
            score = sum(1 for kw in SLICE_KEYWORDS if kw in txt)
            if score > 0:
                scored.append((score, idx))
        scored.sort(key=lambda x: (-x[0], x[1]))
        selected = sorted([idx for _, idx in scored[:max_pages]])

    chunks = []
    for pno in selected:
        page_txt = doc[pno].get_text("text").strip()
        if page_txt:
            chunks.append(f"--- PAGE {pno + 1} ---\n{page_txt[:3500]}")
    return "\n\n".join(chunks)


def run_document_intelligence(
    symbol: str,
    sector_type: str,
    doc_links: Dict[str, List[Dict[str, str]]],
    cache: Dict[str, Any],
    api_key: str,
    daily_budget: List[int],
) -> Dict[str, Any]:
    existing = cache.get("ticker_intel", {}).get(symbol)
    if not api_key or daily_budget[0] <= 0:
        return existing or ExtractedIntelligence().model_dump()

    # Pick latest 1 Investor Presentation/Concall + 1 Credit Rating + 1 Annual Report
    candidates = []
    for cat in ["concalls", "credit_ratings", "annual_reports"]:
        items = doc_links.get(cat, [])
        if items:
            candidates.append((cat, items[0]))

    new_texts = []
    processed_urls = set(cache.get("processed_urls", []))

    for cat, item in candidates:
        url = item.get("url", "")
        if not url or url in processed_urls or daily_budget[0] <= 0:
            continue
        print(f"  [DocAI] Fetching {symbol} ({cat}): {item.get('title')}")
        sliced = download_and_slice_pdf(url)
        processed_urls.add(url)
        daily_budget[0] -= 1
        if sliced:
            new_texts.append(f"SOURCE ({cat} - {item.get('title')} - {url}):\n{sliced}")
        time.sleep(1.0)

    cache["processed_urls"] = list(processed_urls)

    if not new_texts:
        return existing or ExtractedIntelligence().model_dump()

    client = genai.Client(api_key=api_key)
    prompt = f"""
You are a senior institutional equity research analyst covering Indian markets (NSE/BSE).
Extract structured intelligence for {symbol} (Sector Type: {sector_type}) STRICTLY from the filing excerpts below.

CRITICAL RULES:
1. ZERO FABRICATION: Only state facts, numbers, and segments explicitly present in the text. If a metric is absent, write "Not Disclosed".
2. Attach page citations like [PPT p.12] or [CARE p.2] to every bullet point.
3. If Sector Type is BANK_NBFC, populate bank_nbfc_metrics with exact values for GNPA, NNPA, PCR, NIM, Credit_Cost, and CAR if disclosed.

FILING EXCERPTS:
{chr(10).join(new_texts)[:45000]}
"""
    try:
        resp = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=ExtractedIntelligence,
                temperature=0.1,
            ),
        )
        parsed = json.loads(resp.text)
        cache.setdefault("ticker_intel", {})[symbol] = parsed
        return parsed
    except Exception as e:
        print(f"  [DocAI] Gemini extraction error for {symbol}: {e}")
        return existing or ExtractedIntelligence().model_dump()
