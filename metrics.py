from collections import defaultdict
from datetime import date, datetime, timedelta
import numpy as np


def _parse_date(val):
  if val is None or val == "":
    return None
  if isinstance(val, datetime):
    return val.date()
  if isinstance(val, date):
    return val

  s = str(val).strip()
  if not s or s.lower() in ("nan", "nat", "none"):
    return None

  # Strip trailing timestamp if present, e.g. "2026-12-08 00:00:00"
  s_clean = s[:10]
  formats = (
      "%Y-%m-%d",
      "%Y/%m/%d",
      "%d/%m/%Y",
      "%m/%d/%Y",
      "%d-%m-%Y",
      "%m-%d-%Y",
      "%b %d, %Y",
      "%B %d, %Y",
      "%d %b %Y",
      "%d %B %Y",
  )
  for candidate in (s, s_clean):
    for fmt in formats:
      try:
        return datetime.strptime(candidate, fmt).date()
      except ValueError:
        continue
  return None


def filter_by_days(rows: list[dict], days: int | None = None):
  """Keep rows within the last `days` from the latest date in the dataset.
    Pass `days=None` to use all parsed rows."""
  if not days:
    return rows
  dated = [
      (r, _parse_date(r.get("Date")))
      for r in rows
      if _parse_date(r.get("Date"))
  ]
  if not dated:
    return rows
  max_date = max(d for _, d in dated)
  cutoff = max_date - timedelta(days=days - 1)
  return [r for r, d in dated if d is not None and cutoff <= d <= max_date]


def summarize_scores(rows: list[dict], low_threshold: float = 7.0):
  """Group rows by `Agent_Clean` (which includes `AI` and each human agent)."""
  grouped = defaultdict(list)
  for r in rows:
    grouped[r["Agent_Clean"]].append(r)

  summaries = {}
  for agent, items in grouped.items():
    scores = [
        float(x["Total_Score_Num"])
        for x in items
        if x.get("Total_Score_Num") is not None and not np.isnan(x["Total_Score_Num"])
    ]
    low_chats = [
        {
            "date": str(x.get("Date") or "")[:10],
            "chat_id": x.get("Chat ID"),
            "score": x.get("Total_Score_Num"),
            "remarks": x.get("Remarks"),
            "improvement_note": x.get("Areas Of Improvements"),
        }
        for x in items
        if x.get("Total_Score_Num") is not None
        and not np.isnan(x["Total_Score_Num"])
        and float(x["Total_Score_Num"]) < low_threshold
    ]
    summaries[agent] = {
        "count": len(items),
        "scored_count": len(scores),
        "avg_score": round(float(np.mean(scores)), 2) if scores else None,
        "median_score": round(float(np.median(scores)), 2) if scores else None,
        "min_score": float(np.min(scores)) if scores else None,
        "max_score": float(np.max(scores)) if scores else None,
        "low_score_count": len(low_chats),
        "low_chats": low_chats,
    }
  return summaries


def build_improvement_matrix(rows: list[dict], crit_cols: list[str]):
  """Build a 2D improvement matrix across the 11 criteria for a subset of rows."""
  raw_stats = []
  total_lost = 0.0

  for c in crit_cols:
    vals = [
        float(r[c])
        for r in rows
        if r.get(c) is not None and not np.isnan(r[c])
    ]
    if not vals:
      continue
    arr = np.array(vals, dtype=float)
    avg_val = float(np.mean(arr))
    deficit = 1.0 - avg_val
    lost_pts = float(np.sum(1.0 - arr))
    bad_rate = float(np.mean(arr == 0.0))
    total_lost += lost_pts
    raw_stats.append((c, len(arr), avg_val, deficit, lost_pts, bad_rate))

  if not raw_stats:
    return []

  matrix = []
  for c, n, avg_val, deficit, lost_pts, bad_rate in raw_stats:
    share_pct = (lost_pts / total_lost * 100.0) if total_lost > 0 else 0.0
    matrix.append({
        "criterion": c,
        "count": n,
        "avg_score": round(avg_val, 3),
        "deficit": round(deficit, 3),
        "lost_points": round(lost_pts, 2),
        "loss_share_pct": round(share_pct, 1),
        "bad_rate_pct": round(bad_rate * 100.0, 1),
    })

  med_share = float(np.median([m["loss_share_pct"] for m in matrix]))
  med_def = float(np.median([m["deficit"] for m in matrix]))

  for m in matrix:
    high_f = m["loss_share_pct"] >= med_share
    high_d = m["deficit"] >= med_def
    if high_f and high_d:
      m["quadrant"] = "Fix First"
    elif (not high_f) and high_d:
      m["quadrant"] = "Edge-Case Coaching"
    elif high_f and (not high_d):
      m["quadrant"] = "Polish"
    else:
      m["quadrant"] = "Maintain"

  matrix.sort(
      key=lambda x: (x["loss_share_pct"], x["deficit"]), reverse=True
  )
  return matrix


def compute_paired_cx_metrics(rows: list[dict]):
  """Compute Human vs AI gap, AI rescue rate, and double-miss rate on shared Chat IDs."""
  by_chat_human = {}
  by_chat_ai = {}

  for r in rows:
    cid = r.get("Chat ID")
    score = r.get("Total_Score_Num")
    if not cid or score is None or np.isnan(score):
      continue
    score = float(score)
    if r["Actor"] == "Human" and cid not in by_chat_human:
      by_chat_human[cid] = score
    elif r["Actor"] == "AI" and cid not in by_chat_ai:
      by_chat_ai[cid] = score

  shared_ids = sorted(set(by_chat_human) & set(by_chat_ai))
  if not shared_ids:
    return {}

  gaps = [by_chat_human[cid] - by_chat_ai[cid] for cid in shared_ids]
  ai_low_ids = [cid for cid in shared_ids if by_chat_ai[cid] < 6.0]
  rescued = [cid for cid in ai_low_ids if by_chat_human[cid] >= 8.0]
  double_miss = [
      cid
      for cid in shared_ids
      if by_chat_ai[cid] < 6.0 and by_chat_human[cid] < 6.0
  ]

  return {
      "paired_chats": len(shared_ids),
      "avg_human_minus_ai": round(float(np.mean(gaps)), 2),
      "ai_rescue_rate_pct": (
          round(len(rescued) / len(ai_low_ids) * 100.0, 1)
          if ai_low_ids
          else None
      ),
      "double_miss_rate_pct": round(
          len(double_miss) / len(shared_ids) * 100.0, 1
      ),
  }


if __name__ == "__main__":
  from parser import load_chat_qa

  rows, crit_cols = load_chat_qa(
      "GoZayaan_Chat_QA_Proper_Chat_Scorecard (2).xlsx"
  )
  print("Paired CX:", compute_paired_cx_metrics(rows))

  summaries = summarize_scores(rows, low_threshold=7.0)
  for entity, stats in list(summaries.items())[:4]:
    print(
        f"\n{entity}: chats={stats['count']}, avg={stats['avg_score']},"
        f" low_chats={stats['low_score_count']}"
    )

  ai_rows = [r for r in rows if r["Actor"] == "AI"]
  print("\nTop AI Improvement Matrix items:")
  for item in build_improvement_matrix(ai_rows, crit_cols)[:5]:
    print(" ", item)