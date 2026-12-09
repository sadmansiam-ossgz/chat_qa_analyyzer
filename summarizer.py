import hashlib
import json
import os
import urllib.error
import urllib.request


def get_groq_api_key(explicit_key: str | None = None) -> str:
  if explicit_key and str(explicit_key).strip():
    return str(explicit_key).strip()
  try:
    import streamlit as st

    if "GROQ_API_KEY" in st.secrets:
      val = str(st.secrets["GROQ_API_KEY"]).strip()
      if val:
        return val
  except Exception:
    pass
  return os.getenv("GROQ_API_KEY", "").strip()


def _build_cache_key(
    entity: str, period_label: str, low_chats: list[dict], matrix: list[dict]
):
  payload = json.dumps(
      {
          "entity": entity,
          "period": period_label,
          "low_chats": low_chats,
          "matrix": matrix,
      },
      sort_keys=True,
      default=str,
  )
  return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _fallback_summary(
    entity: str, low_chats: list[dict], matrix: list[dict]
) -> dict:
  """Deterministic fallback when no LLM API key is configured or API call fails."""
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
    model: str = "llama-3.1-8b-instant",
) -> dict:
  """Summarize an agent's or AI's mistakes using Groq API, with caching and fallback."""
  if cache is None:
    cache = {}
  cache_key = _build_cache_key(entity, period_label, low_chats, matrix)
  if cache_key in cache:
    return cache[cache_key]

  resolved_key = get_groq_api_key(api_key)
  if not resolved_key or not low_chats:
    res = _fallback_summary(entity, low_chats, matrix)
    cache[cache_key] = res
    return res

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

  payload = {
      "model": model,
      "temperature": 0.2,
      "response_format": {"type": "json_object"},
      "messages": [
          {
              "role": "system",
              "content": (
                  "You are a concise Chat QA analyst. Respond only with valid"
                  " JSON."
              ),
          },
          {"role": "user", "content": prompt},
      ],
  }

  req = urllib.request.Request(
      "https://api.groq.com/openai/v1/chat/completions",
      data=json.dumps(payload).encode("utf-8"),
      headers={
          "Authorization": f"Bearer {resolved_key}",
          "Content-Type": "application/json",
          "User-Agent": "GoZayaan-QA-Report/1.0",
      },
      method="POST",
  )

  try:
    with urllib.request.urlopen(req, timeout=25) as resp:
      raw = json.loads(resp.read().decode("utf-8"))
      text_out = raw["choices"][0]["message"]["content"].strip()
      parsed = json.loads(text_out)
      result = {
          "entity": entity,
          "source": f"groq:{model}",
          "headline": parsed.get("headline", ""),
          "mistake_themes": parsed.get("mistake_themes", []),
          "action_items": parsed.get("action_items", []),
      }
  except (urllib.error.URLError, KeyError, ValueError, json.JSONDecodeError):
    result = _fallback_summary(entity, low_chats, matrix)

  cache[cache_key] = result
  return result