import csv
import io
import json
import os
import re
import urllib.request
import numpy as np

from metrics import (
    build_improvement_matrix,
    compute_paired_cx_metrics,
    filter_by_days,
    summarize_scores,
)
from parser import _normalize_records, load_chat_qa
from summarizer import summarize_mistakes_with_llm

ISSUE_THEMES = [
    (
        "Tour / Package & Link Info Missing",
        [
            "package",
            "tour",
            "saint martin",
            "maldives",
            "link",
            "information",
            "info",
            "detail",
        ],
    ),
    (
        "Flight, Booking, Ticket & Fare",
        [
            "flight",
            "booking",
            "ticket",
            "price",
            "fare",
            "pnr",
            "air",
            "return",
        ],
    ),
    (
        "Image / Attachment Handling",
        ["image", "photo", "picture", "screenshot", "file", "media"],
    ),
    (
        "Promo / Discount / Card Offers",
        [
            "discount",
            "promo",
            "card",
            "offer",
            "voucher",
            "cashback",
            "coupon",
        ],
    ),
    (
        "Baggage, Refund & Policy",
        ["baggage", "luggage", "refund", "cancel", "policy", "rule"],
    ),
    (
        "Spam / Irrelevant / Repetitive Loop",
        [
            "spam",
            "irrelevant",
            "repeatedly",
            "continually",
            "no reason",
            "useless",
        ],
    ),
    (
        "Human Handover / Escalation",
        ["handover", "escalat", "interven", "human agent", "transfer"],
    ),
]

PRODUCT_CX_SIGNALS = [
    (
        "Content / Knowledge Base & Links Gap",
        [
            "does not know",
            "no information",
            "lack of information",
            "did not provide any external links",
            "did not provide the links",
            "card-related discounts",
        ],
    ),
    (
        "Multimodal / Image Input Limitation",
        [
            "image query",
            "image",
            "screenshot",
            "photo",
            "picture",
            "attachment",
        ],
    ),
    (
        "Booking / Self-Service / Flow Friction",
        [
            "booking id",
            "return ticket",
            "least price",
            "process",
            "spam",
            "interven",
        ],
    ),
]

EXPLICIT_PRODUCT_COLS = [
    "Product / App Issue",
    "Product Issue",
    "CX Insight",
    "App Issue",
]

CRITICAL_REMARK_RE = re.compile(
    r"\b(spam|useless|escalat\w*|critical|wrong|incorrect|failed|no information|lack of information|continually)\b",
    re.IGNORECASE,
)


def _is_valid_score(val) -> bool:
  return (
      val is not None
      and not (isinstance(val, float) and np.isnan(val))
      and str(val).strip().lower() != "nan"
  )


def _get_explicit_product_note(row: dict) -> str:
  for col in EXPLICIT_PRODUCT_COLS:
    val = row.get(col)
    if val is not None and str(val).strip().lower() not in ("", "nan", "none"):
      return str(val).strip()
  return ""


def _is_critical_row(score: float | None, note_text: str) -> bool:
  if score is not None and score == 0.0:
    return True
  return bool(CRITICAL_REMARK_RE.search(note_text or ""))


def _build_trendline(rows: list[dict]):
  by_date = {}
  for r in rows:
    d = str(r.get("Date") or "")[:10]
    sc = r.get("Total_Score_Num")
    if not d or not _is_valid_score(sc):
      continue
    s_val = float(sc)
    bucket = by_date.setdefault(d, {"all": [], "human": [], "ai": []})
    bucket["all"].append(s_val)
    if r.get("Actor") == "Human":
      bucket["human"].append(s_val)
    elif r.get("Actor") == "AI":
      bucket["ai"].append(s_val)

  points = []
  for d in sorted(by_date.keys()):
    b = by_date[d]
    points.append({
        "date": d,
        "overall_avg": round(float(np.mean(b["all"])), 2) if b["all"] else None,
        "human_avg": round(float(np.mean(b["human"])), 2) if b["human"] else None,
        "ai_avg": round(float(np.mean(b["ai"])), 2) if b["ai"] else None,
        "count": len(b["all"]),
    })
  return points


def _build_actor_comparison(rows: list[dict], crit_cols: list[str]):
  out = []
  for c in crit_cols:
    h_vals = [
        float(r[c])
        for r in rows
        if r.get("Actor") == "Human" and _is_valid_score(r.get(c))
    ]
    a_vals = [
        float(r[c])
        for r in rows
        if r.get("Actor") == "AI" and _is_valid_score(r.get(c))
    ]
    h_avg = round(float(np.mean(h_vals)), 3) if h_vals else None
    a_avg = round(float(np.mean(a_vals)), 3) if a_vals else None
    gap = (
        round(h_avg - a_avg, 3)
        if (h_avg is not None and a_avg is not None)
        else None
    )
    out.append({
        "criterion": c,
        "human_avg": h_avg,
        "ai_avg": a_avg,
        "human_minus_ai": gap,
    })
  return out


def _build_overall_summary(
    rows: list[dict], chat_freq: dict[str, int], low_threshold: float = 7.0
):
  scored = [
      float(r["Total_Score_Num"])
      for r in rows
      if _is_valid_score(r.get("Total_Score_Num"))
  ]
  human_scores = [
      float(r["Total_Score_Num"])
      for r in rows
      if r.get("Actor") == "Human" and _is_valid_score(r.get("Total_Score_Num"))
  ]
  ai_scores = [
      float(r["Total_Score_Num"])
      for r in rows
      if r.get("Actor") == "AI" and _is_valid_score(r.get("Total_Score_Num"))
  ]

  by_chat = {}
  for r in rows:
    cid = r.get("Chat ID")
    sc = r.get("Total_Score_Num")
    if cid and _is_valid_score(sc):
      by_chat.setdefault(cid, []).append(float(sc))
  chat_avgs = [float(np.mean(v)) for v in by_chat.values() if v]

  low_rows = []
  zero_cnt = 0
  critical_cnt = 0
  for r in rows:
    sc = r.get("Total_Score_Num")
    if not _is_valid_score(sc):
      continue
    s_float = float(sc)
    imp = str(r.get("Areas Of Improvements") or "").strip()
    rem = str(r.get("Remarks") or "").strip()
    combined_note = f"{imp} {rem}".strip()
    is_zero = s_float == 0.0
    is_crit = _is_critical_row(s_float, combined_note)
    if is_zero:
      zero_cnt += 1
    if is_crit:
      critical_cnt += 1
    if s_float < low_threshold or is_crit:
      cid = str(r.get("Chat ID") or "").strip()
      rep_cnt = chat_freq.get(cid, 1)
      low_rows.append({
          "date": str(r.get("Date") or "")[:10],
          "actor": r.get("Actor"),
          "agent": r.get("Agent_Clean"),
          "chat_id": cid,
          "repeat_count": rep_cnt,
          "is_repeat": rep_cnt > 1,
          "score": s_float,
          "is_zero": is_zero,
          "is_critical": is_crit,
          "improvement_note": imp,
          "remarks": rem,
      })

  return {
      "evaluated_rows": len(scored),
      "unique_chats": len(by_chat),
      "mixed_avg_score": round(float(np.mean(scored)), 2) if scored else None,
      "mixed_median_score": (
          round(float(np.median(scored)), 2) if scored else None
      ),
      "chat_level_avg_score": (
          round(float(np.mean(chat_avgs)), 2) if chat_avgs else None
      ),
      "human_avg_score": (
          round(float(np.mean(human_scores)), 2) if human_scores else None
      ),
      "ai_avg_score": (
          round(float(np.mean(ai_scores)), 2) if ai_scores else None
      ),
      "zero_score_count": zero_cnt,
      "critical_alert_count": critical_cnt,
      "low_score_rows_count": len(low_rows),
      "low_chats": low_rows,
  }


def _extract_highlights(
    rows: list[dict], crit_cols: list[str], low_threshold: float = 7.0
):
  scored = [
      float(r["Total_Score_Num"])
      for r in rows
      if _is_valid_score(r.get("Total_Score_Num"))
  ]
  low_rows = [
      r
      for r in rows
      if _is_valid_score(r.get("Total_Score_Num"))
      and float(r["Total_Score_Num"]) < low_threshold
  ]
  corpus = low_rows if low_rows else rows

  matrix = build_improvement_matrix(rows, crit_cols)
  theme_counts = []
  for label, keywords in ISSUE_THEMES:
    hits = []
    for r in corpus:
      blob = (
          f"{r.get('Areas Of Improvements') or ''} {r.get('Remarks') or ''}"
      ).lower()
      if any(kw in blob for kw in keywords):
        hits.append(r)
    if hits:
      sample_links = [
          h.get("Chat ID")
          for h in hits
          if str(h.get("Chat ID") or "").startswith("http")
      ][:3]
      theme_counts.append({
          "issue": label,
          "mentions": len(hits),
          "share_of_low_pct": round(len(hits) / len(corpus) * 100.0, 1),
          "sample_links": sample_links,
      })

  theme_counts.sort(key=lambda x: x["mentions"], reverse=True)

  # Dedicated product/app column first, plus fallback text extraction from remarks/improvements
  explicit_notes = []
  for r in rows:
    ex_val = _get_explicit_product_note(r)
    if ex_val:
      explicit_notes.append({
          "date": str(r.get("Date") or "")[:10],
          "actor": r.get("Actor"),
          "chat_id": r.get("Chat ID"),
          "note": ex_val,
      })

  product_insights = []
  if explicit_notes:
    product_insights.append({
        "area": "Dedicated Sheet Column (Product / App CX)",
        "source": "sheet_column",
        "mentions": len(explicit_notes),
        "example_note": explicit_notes[0]["note"],
        "sample_links": [
            n["chat_id"]
            for n in explicit_notes
            if str(n.get("chat_id") or "").startswith("http")
        ][:3],
    })

  for label, phrases in PRODUCT_CX_SIGNALS:
    matched = []
    for r in rows:
      if _get_explicit_product_note(r):
        continue
      blob = (
          f"{r.get('Areas Of Improvements') or ''} {r.get('Remarks') or ''}"
      ).lower()
      if any(p in blob for p in phrases):
        matched.append(r)
    if matched:
      ex_notes = [
          str(m.get("Areas Of Improvements") or m.get("Remarks") or "").strip()
          for m in matched
          if str(m.get("Areas Of Improvements") or m.get("Remarks") or "").strip()
      ]
      product_insights.append({
          "area": label,
          "source": "text_extraction",
          "mentions": len(matched),
          "example_note": ex_notes[0] if ex_notes else "",
          "sample_links": [
              m.get("Chat ID")
              for m in matched
              if str(m.get("Chat ID") or "").startswith("http")
          ][:3],
      })

  product_insights.sort(key=lambda x: x["mentions"], reverse=True)

  return {
      "overall_avg": round(sum(scored) / len(scored), 2) if scored else None,
      "top_dissatisfaction_issues": theme_counts[:5],
      "product_cx_insights": product_insights[:5],
      "explicit_product_column_notes": explicit_notes[:20],
  }


def _slim_records(rows: list[dict], crit_cols: list[str], chat_freq: dict[str, int]):
  slim = []
  for r in rows:
    sc = r.get("Total_Score_Num")
    crit_vals = {}
    for c in crit_cols:
      v = r.get(c)
      crit_vals[c] = float(v) if _is_valid_score(v) else None
    cid = str(r.get("Chat ID") or "").strip()
    rep_cnt = chat_freq.get(cid, 1)
    imp = str(r.get("Areas Of Improvements") or "").strip()
    rem = str(r.get("Remarks") or "").strip()
    s_float = float(sc) if _is_valid_score(sc) else None
    slim.append({
        "date": str(r.get("Date") or "")[:10],
        "actor": r.get("Actor"),
        "agent": r.get("Agent_Clean"),
        "chat_id": cid,
        "repeat_count": rep_cnt,
        "is_repeat": rep_cnt > 1,
        "score": s_float,
        "is_zero": s_float == 0.0 if s_float is not None else False,
        "is_critical": _is_critical_row(s_float, f"{imp} {rem}".strip()),
        "improvement_note": imp,
        "remarks": rem,
        "product_note": _get_explicit_product_note(r),
        "criteria": crit_vals,
    })
  return slim


def load_chat_qa_from_gsheet_csv(spreadsheet_id: str, gid: str = "0"):
  url = (
      f"https://docs.google.com/spreadsheets/d/{spreadsheet_id}/export"
      f"?format=csv&gid={gid}"
  )
  req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
  with urllib.request.urlopen(req, timeout=25) as resp:
    text = resp.read().decode("utf-8-sig")

  reader = csv.reader(io.StringIO(text))
  headers = [h.strip() for h in next(reader)]
  raw_records = []
  for row in reader:
    if any(cell.strip() != "" for cell in row):
      padded = row + [""] * (len(headers) - len(row))
      raw_records.append(dict(zip(headers, padded)))

  return _normalize_records(headers, raw_records)


def build_window_report(
    rows: list[dict],
    crit_cols: list[str],
    period_label: str,
    days: int | None,
    chat_freq: dict[str, int],
    low_threshold: float = 7.0,
    use_llm: bool = True,
    cache: dict | None = None,
):
  sub_rows = filter_by_days(rows, days=days)
  summaries = summarize_scores(sub_rows, low_threshold=low_threshold)
  paired_cx = compute_paired_cx_metrics(sub_rows)
  overall_summary = _build_overall_summary(
      sub_rows, chat_freq=chat_freq, low_threshold=low_threshold
  )
  overall_matrix = build_improvement_matrix(sub_rows, crit_cols)
  actor_comparison = _build_actor_comparison(sub_rows, crit_cols)
  trendline = _build_trendline(sub_rows)
  overall_highlights = _extract_highlights(
      sub_rows, crit_cols, low_threshold=low_threshold
  )

  by_entity = {}
  for r in sub_rows:
    by_entity.setdefault(r["Agent_Clean"], []).append(r)

  entities_out = {}
  for entity, stats in summaries.items():
    ent_rows = by_entity.get(entity, [])
    matrix = build_improvement_matrix(ent_rows, crit_cols)
    enriched_low = []
    for lc in stats.get("low_chats", []):
      cid = str(lc.get("chat_id") or "").strip()
      rep_cnt = chat_freq.get(cid, 1)
      sc_val = float(lc["score"]) if _is_valid_score(lc.get("score")) else None
      note_txt = f"{lc.get('improvement_note') or ''} {lc.get('remarks') or ''}".strip()
      enriched_low.append({
          **lc,
          "repeat_count": rep_cnt,
          "is_repeat": rep_cnt > 1,
          "is_zero": sc_val == 0.0 if sc_val is not None else False,
          "is_critical": _is_critical_row(sc_val, note_txt),
      })

    summary_text = (
        summarize_mistakes_with_llm(
            entity=entity,
            period_label=period_label,
            low_chats=enriched_low,
            matrix=matrix,
            cache=cache,
        )
        if use_llm
        else None
    )

    entities_out[entity] = {
        **stats,
        "low_chats": enriched_low,
        "improvement_matrix": matrix,
        "mistake_summary": summary_text,
    }

  return {
      "period": period_label,
      "total_records": len(sub_rows),
      "paired_cx": paired_cx,
      "overall_summary": overall_summary,
      "overall_matrix": overall_matrix,
      "actor_comparison": actor_comparison,
      "trendline": trendline,
      "overall_highlights": overall_highlights,
      "entities": entities_out,
  }


def generate_report_bundle(
    source_path: str | None = None,
    spreadsheet_id: str | None = None,
    gid: str = "0",
    low_threshold: float = 7.0,
    use_llm: bool = True,
):
  if spreadsheet_id:
    rows, crit_cols = load_chat_qa_from_gsheet_csv(spreadsheet_id, gid=gid)
    source_label = f"gsheet:{spreadsheet_id} (gid={gid})"
  elif source_path:
    rows, crit_cols = load_chat_qa(source_path)
    source_label = source_path
  else:
    raise ValueError(
        "Provide either `source_path` (.xlsx/.csv) or `spreadsheet_id`."
    )

  chat_freq = {}
  for r in rows:
    cid = str(r.get("Chat ID") or "").strip()
    if cid:
      chat_freq[cid] = chat_freq.get(cid, 0) + 1

  cache = {}
  return {
      "source": source_label,
      "low_threshold": low_threshold,
      "criteria": crit_cols,
      "records": _slim_records(rows, crit_cols, chat_freq),
      "daily": build_window_report(
          rows,
          crit_cols,
          "Daily (Latest Day)",
          days=1,
          chat_freq=chat_freq,
          low_threshold=low_threshold,
          use_llm=use_llm,
          cache=cache,
      ),
      "weekly": build_window_report(
          rows,
          crit_cols,
          "Weekly (Last 7 Days)",
          days=7,
          chat_freq=chat_freq,
          low_threshold=low_threshold,
          use_llm=use_llm,
          cache=cache,
      ),
      "monthly": build_window_report(
          rows,
          crit_cols,
          "Monthly (Last 30 Days)",
          days=30,
          chat_freq=chat_freq,
          low_threshold=low_threshold,
          use_llm=use_llm,
          cache=cache,
      ),
      "all_time": build_window_report(
          rows,
          crit_cols,
          "All Loaded Data",
          days=None,
          chat_freq=chat_freq,
          low_threshold=low_threshold,
          use_llm=use_llm,
          cache=cache,
      ),
  }


if __name__ == "__main__":
  sheet_id = os.getenv("GSHEET_ID", "").strip()
  sheet_gid = os.getenv("GSHEET_GID", "0").strip()
  local_file = "GoZayaan_Chat_QA_Proper_Chat_Scorecard (2).xlsx"

  if sheet_id:
    bundle = generate_report_bundle(spreadsheet_id=sheet_id, gid=sheet_gid)
  else:
    bundle = generate_report_bundle(source_path=local_file)

  with open("report_data.json", "w", encoding="utf-8") as f:
    json.dump(bundle, f, indent=2, default=str)

  print("Wrote report_data.json successfully.")