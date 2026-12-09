import csv
from pathlib import Path
import numpy as np
import openpyxl

CRITERIA_MAP = {
    "1 (Good)": 1.0,
    "0.5 (Average)": 0.5,
    "0 (Bad)": 0.0,
}


def parse_criterion(val):
  if val is None:
    return np.nan
  s = str(val).strip()
  if s == "" or s.lower() == "nan":
    return np.nan
  if s in CRITERIA_MAP:
    return CRITERIA_MAP[s]
  if s.startswith("1 "):
    return 1.0
  if s.startswith("0.5"):
    return 0.5
  if s.startswith("0 "):
    return 0.0
  try:
    return float(s)
  except ValueError:
    return np.nan


def _normalize_records(headers: list[str], raw_records: list[dict]):
  crit_raw_cols = headers[4:15]
  crit_short_names = [col.split("\n")[0].strip() for col in crit_raw_cols]

  last_date = None
  last_chat_id = None
  normalized = []

  for r in raw_records:
    date_val = r.get("Date")
    if date_val not in (None, ""):
      last_date = date_val
    else:
      date_val = last_date

    chat_val = r.get("Chat ID")
    if chat_val not in (None, ""):
      last_chat_id = chat_val
    else:
      chat_val = last_chat_id

    agent_raw = r.get("Agent")
    agent_clean = (
        str(agent_raw).strip() if agent_raw not in (None, "") else ""
    )
    if agent_clean == "" or agent_clean.lower() == "nan":
      continue  # or set actor = None / "Unknown" instead of "Human"
    actor = "AI" if agent_clean.upper() == "AI" else "Human"

    parsed_scores = {
        short_col: parse_criterion(r.get(raw_col))
        for raw_col, short_col in zip(crit_raw_cols, crit_short_names)
    }
    valid_scores = [v for v in parsed_scores.values() if not np.isnan(v)]
    criteria_sum = float(np.sum(valid_scores)) if valid_scores else 0.0

    total_raw = r.get("Total Score")
    try:
      total_score_num = (
          float(total_raw) if total_raw not in (None, "") else np.nan
      )
    except ValueError:
      total_score_num = np.nan

    row_out = {
        "Date": date_val,
        "Chat ID": chat_val,
        "Agent_Clean": agent_clean,
        "Actor": actor,
        "Criteria_Sum": criteria_sum,
        "Total_Score_Num": total_score_num,
        "Remarks": r.get("Remarks"),
        "Areas Of Improvements": r.get("Areas Of Improvements"),
    }
    row_out.update(parsed_scores)
    normalized.append(row_out)

  return normalized, crit_short_names


def load_chat_qa(file_path: str, sheet_name: str = "Chat QA"):
  path = Path(file_path)
  ext = path.suffix.lower()

  if ext == ".xlsx":
    wb = openpyxl.load_workbook(path, data_only=True)
    if sheet_name not in wb.sheetnames:
      raise ValueError(f"Sheet '{sheet_name}' not found.")
    ws = wb[sheet_name]

    merged_lookup = {}
    for rng in ws.merged_cells.ranges:
      top_left = ws.cell(rng.min_row, rng.min_col).value
      for r in range(rng.min_row, rng.max_row + 1):
        for c in range(rng.min_col, rng.max_col + 1):
          merged_lookup[(r, c)] = top_left

    headers = [
        str(ws.cell(1, c).value).strip() for c in range(1, ws.max_column + 1)
    ]
    raw_records = []
    for r in range(2, ws.max_row + 1):
      row_dict = {}
      has_value = False
      for c in range(1, ws.max_column + 1):
        val = ws.cell(r, c).value
        if val is None and (r, c) in merged_lookup:
          val = merged_lookup[(r, c)]
        if val is not None:
          has_value = True
        row_dict[headers[c - 1]] = val
      if has_value:
        raw_records.append(row_dict)

    return _normalize_records(headers, raw_records)

  elif ext == ".csv":
    with open(path, mode="r", encoding="utf-8-sig", newline="") as f:
      reader = csv.reader(f)
      headers = [h.strip() for h in next(reader)]
      raw_records = []
      for row in reader:
        if any(cell.strip() != "" for cell in row):
          padded = row + [""] * (len(headers) - len(row))
          raw_records.append(dict(zip(headers, padded)))
    return _normalize_records(headers, raw_records)

  else:
    raise ValueError(f"Unsupported file extension '{ext}'. Use .xlsx or .csv.")


if __name__ == "__main__":
  sample_file = "GoZayaan_Chat_QA_Proper_Chat_Scorecard (2).xlsx"
  rows, crit_cols = load_chat_qa(sample_file)
  human_cnt = sum(1 for r in rows if r["Actor"] == "Human")
  ai_cnt = sum(1 for r in rows if r["Actor"] == "AI")
  print("Rows parsed:", len(rows))
  print(f"Actor counts: Human={human_cnt}, AI={ai_cnt}")
  print("\nFirst 4 rows:")
  for r in rows[:4]:
    print({
        k: r[k]
        for k in [
            "Date",
            "Chat ID",
            "Agent_Clean",
            "Actor",
            "Total_Score_Num",
            "Remarks",
        ]
    })