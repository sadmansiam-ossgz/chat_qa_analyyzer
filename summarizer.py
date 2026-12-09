import hashlib
import json
import os
import urllib.error
import urllib.request


def _build_cache_key(
    entity: str, period_label: str, low_chats: list[dict], matrix: list[dict]
):
  payload = json.dumps(
      {"entity": entity, "period": period_label, "low_chats": low_chats, "matrix": matrix},
      sort_keys=True,
      default=str,
  )
  return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _fallback_summary(
    entity: str, low_chats: list[dict], matrix: list[dict]
) -> dict:
  """Deterministic fallback when no LLM API key is configured, so testing still works."""
  top_criteria = [
      m["criterion"]
      for m in matrix
      if m.get("quadrant") in ("Fix First", "Polish")
  ][:3]
  if not top_criteria and matrix:
    top_criteria = [m["criterion"] for m in matrix[:3]]

  notes = []
  for c in low_chats:
    txt = (c.get("improvement_note") or c.get("remarks") or "").strip()
    if txt and txt.lower() not in ("nan", "none"):
      notes.append(txt)

  return {
      "entity": entity,
      "source": "rule_fallback",
      "headline": (
          f"{len(low_chats)} low-score chat(s); primary focus: "
          + (", ".join(top_criteria) if top_criteria else "General QA")
      ),
      "mistake_themes": (
          top_criteria if top_criteria else ["Review low-score remarks"]
      ),
      "sample_notes": notes[:5],
      "action_items": [
          f"Audit low-score chats on '{crit}' and verify SOP/link accuracy."
          for crit in top_criteria[:2]
      ],
  }


def summarize_mistakes_with_llm(
    entity: str,
    period_label: str,
    low_chats: list[dict],
    matrix: list[dict],
    cache: dict | None = None,
    api_key: str | None = None,
    model: str = "gemini-2.5-flash",
) -> dict:
  """Summarize an agent's or AI's mistakes using Gemini API, with caching and fallback."""
  if cache is None:
    cache = {}
  key = _build_cache_key(entity, period_label, low_chats, matrix)
  if key in cache:
    return cache[key]

  key = api_key or os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
  if not key or not low_chats:
    res = _fallback_summary(entity, low_chats, matrix)
    cache[key] = res
    return res

  # Keep prompt compact and grounded only in actual sheet evidence
  evidence = [
      {
          "date": item.get("date"),
          "score": item.get("score"),
          "chat_id": item.get("chat_id"),
          "improvement": item.get("improvement_note"),
          "remarks": item.get("remarks"),
      }
      for item in low_chats[:25]
  ]
  top_matrix = matrix[:6]

  prompt = (
      "You are a Chat QA analyst for GoZayaan.\n"
      "Analyze ONLY the provided QA evidence for '"
      f"{entity}' during '{period_label}'. Do not invent facts not in the data.\n"
      "Return STRICT JSON with keys:\n"
      '  "headline": string (1 short sentence),\n'
      '  "mistake_themes": list of up to 4 short strings,\n'
      '  "action_items": list of up to 3 concrete coaching/fix steps.\n\n'
      f"Improvement Matrix (top items): {json.dumps(top_matrix)}\n"
      f"Low-score chats & notes: {json.dumps(evidence, default=str)}"
  )

  url = (
      "https://generativelanguage.googleapis.com/v1beta/models/"
      f"{model}:generateContent?key={key}"
  )
  body = json.dumps({
      "contents": [{"parts": [{"text": prompt}]}],
      "generationConfig": {"responseMimeType": "application/json"},
  }).encode("utf-8")

  req = urllib.request.Request(
      url,
      data=body,
      headers={"Content-Type": "application/json"},
      method="POST",
  )

  try:
    with urllib.request.urlopen(req, timeout=25) as resp:
      raw = json.loads(resp.read().decode("utf-8"))
      text_out = (
          raw["candidates"][0]["content"]["parts"][0]["text"].strip()
      )
      parsed = json.loads(text_out)
      result = {
          "entity": entity,
          "source": f"gemini:{model}",
          "headline": parsed.get("headline", ""),
          "mistake_themes": parsed.get("mistake_themes", []),
          "action_items": parsed.get("action_items", []),
      }
  except (urllib.error.URLError, KeyError, ValueError, json.JSONDecodeError):
    result = _fallback_summary(entity, low_chats, matrix)

  cache[key] = result
  return result


if __name__ == "__main__":
  from metrics import build_improvement_matrix, summarize_scores
  from parser import load_chat_qa

  rows, crit_cols = load_chat_qa(
      "GoZayaan_Chat_QA_Proper_Chat_Scorecard (2).xlsx"
  )
  summaries = summarize_scores(rows, low_threshold=7.0)
  ai_rows = [r for r in rows if r["Actor"] == "AI"]
  ai_matrix = build_improvement_matrix(ai_rows, crit_cols)

  ai_summary = summarize_mistakes_with_llm(
      entity="AI",
      period_label="All Loaded Data",
      low_chats=summaries["AI"]["low_chats"],
      matrix=ai_matrix,
  )
  print(json.dumps(ai_summary, indent=2))