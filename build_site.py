import json
from pathlib import Path


def build_html_report(
    json_path: str = "report_data.json", out_html: str = "index.html"
):
  data = json.loads(Path(json_path).read_text(encoding="utf-8"))
  safe_json = json.dumps(data, default=str).replace("</", "<\\/")

  html_template = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>GoZayaan Chat QA — Visual Report</title>
  <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
  <style>
    :root {{
      --bg: #f6f8fb;
      --card: #ffffff;
      --text: #162032;
      --muted: #5c6b82;
      --accent: #0f62fe;
      --accent-soft: #e8f0fe;
      --danger: #c62828;
      --danger-soft: #fdecea;
      --warn: #b26a00;
      --warn-soft: #fff4e5;
      --ok: #1b6e3b;
      --ok-soft: #e7f5ec;
      --border: #e2e8f0;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      background: var(--bg);
      color: var(--text);
      line-height: 1.45;
    }}
    header {{
      background: var(--card);
      border-bottom: 1px solid var(--border);
      padding: 18px 28px;
      display: flex;
      flex-wrap: wrap;
      gap: 16px;
      align-items: center;
      justify-content: space-between;
    }}
    h1 {{ margin: 0; font-size: 1.35rem; }}
    .sub {{ color: var(--muted); font-size: 0.88rem; margin-top: 2px; }}
    .controls {{ display: flex; flex-wrap: wrap; gap: 10px; align-items: center; }}
    .custom-dates {{ display: flex; flex-wrap: wrap; gap: 6px; align-items: center; }}
    select, input[type="date"], button {{
      padding: 8px 12px;
      border-radius: 8px;
      border: 1px solid var(--border);
      background: var(--card);
      color: var(--text);
      font-size: 0.9rem;
      cursor: pointer;
    }}
    button.active {{
      background: var(--accent);
      color: #fff;
      border-color: var(--accent);
    }}
    main {{ max-width: 1280px; margin: 22px auto; padding: 0 20px 40px; }}
    .kpi-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(190px, 1fr));
      gap: 14px;
      margin-bottom: 20px;
    }}
    .kpi {{
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 16px;
    }}
    .kpi-label {{ font-size: 0.8rem; color: var(--muted); text-transform: uppercase; letter-spacing: .04em; }}
    .kpi-val {{ font-size: 1.65rem; font-weight: 700; margin-top: 6px; }}
    .charts-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(380px, 1fr));
      gap: 18px;
      margin-bottom: 22px;
    }}
    .highlights-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(360px, 1fr));
      gap: 18px;
      margin-bottom: 20px;
    }}
    .panel {{
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 18px;
      margin-bottom: 20px;
    }}
    .panel-head {{
      display: flex;
      flex-wrap: wrap;
      gap: 10px;
      align-items: center;
      justify-content: space-between;
      margin-bottom: 12px;
    }}
    .panel-head h2 {{ margin: 0; font-size: 1.08rem; }}
    .panel h2 {{ margin: 0 0 12px; font-size: 1.08rem; }}
    .badge {{
      display: inline-block;
      padding: 2px 8px;
      border-radius: 999px;
      font-size: 0.76rem;
      font-weight: 600;
      margin-left: 6px;
    }}
    .q-Fix-First, .b-zero {{ background: var(--danger-soft); color: var(--danger); }}
    .q-Edge-Case-Coaching, .b-repeat {{ background: var(--warn-soft); color: var(--warn); }}
    .q-Polish {{ background: var(--accent-soft); color: var(--accent); }}
    .q-Maintain {{ background: var(--ok-soft); color: var(--ok); }}
    table {{ width: 100%; border-collapse: collapse; font-size: 0.88rem; }}
    th, td {{ text-align: left; padding: 9px 10px; border-bottom: 1px solid var(--border); vertical-align: top; }}
    th {{ color: var(--muted); font-weight: 600; background: #fafbfd; }}
    a {{ color: var(--accent); text-decoration: none; word-break: break-all; }}
    a:hover {{ text-decoration: underline; }}
    ul {{ margin: 6px 0 0 18px; padding: 0; }}
    li {{ margin-bottom: 6px; }}
    .muted {{ color: var(--muted); font-size: 0.85rem; }}
    .hidden {{ display: none; }}
  </style>
</head>
<body>
  <header>
    <div>
      <h1>GoZayaan Chat QA Visual Report</h1>
      <div class="sub" id="metaLine">Loading report...</div>
    </div>
    <div class="controls">
      <div id="viewButtons">
        <button data-view="overall" class="active">Overall QA (Mixed)</button>
        <button data-view="agent">Agent / AI Specific</button>
      </div>
      <div id="periodButtons">
        <button data-period="daily" class="active">Daily</button>
        <button data-period="weekly">Weekly</button>
        <button data-period="monthly">Monthly</button>
        <button data-period="all_time">All Loaded</button>
        <button data-period="custom">Custom Range</button>
      </div>
      <div id="customDateBox" class="custom-dates hidden">
        <input type="date" id="startDateInput" aria-label="Start Date" />
        <span class="muted">to</span>
        <input type="date" id="endDateInput" aria-label="End Date" />
      </div>
      <select id="entitySelect" aria-label="Select Agent or AI" class="hidden"></select>
    </div>
  </header>

  <main>
    <div class="kpi-grid" id="kpiGrid"></div>

    <!-- OVERALL QA VIEW -->
    <section id="overallView">
      <div class="highlights-grid">
        <div class="panel" style="margin-bottom:0;">
          <h2>Top Dissatisfaction Issues (Mixed AI + Human)</h2>
          <div id="dissatisfactionBox"></div>
        </div>
        <div class="panel" style="margin-bottom:0;">
          <h2>Product &amp; App CX Insights</h2>
          <div id="productInsightsBox"></div>
        </div>
      </div>

      <div class="charts-grid" style="margin-top:20px;">
        <div class="panel" style="margin-bottom:0;">
          <h2>Daily Score Trend (Overall vs. Human vs. AI)</h2>
          <canvas id="trendChart" height="190"></canvas>
        </div>
        <div class="panel" style="margin-bottom:0;">
          <h2>Overall Criteria Deficit (1.0 − Avg Score)</h2>
          <canvas id="overallCritChart" height="190"></canvas>
        </div>
      </div>

      <div class="panel">
        <h2>AI vs. Human Side-by-Side Criteria Breakdown</h2>
        <div style="overflow-x:auto;">
          <table>
            <thead>
              <tr>
                <th>Criterion</th>
                <th>Human Avg</th>
                <th>AI Avg</th>
                <th>Gap (Human − AI)</th>
              </tr>
            </thead>
            <tbody id="actorCompBody"></tbody>
          </table>
        </div>
      </div>

      <div class="panel">
        <h2>Overall Improvement Matrix (All 11 Criteria — Mixed)</h2>
        <div style="overflow-x:auto;">
          <table>
            <thead>
              <tr>
                <th>Criterion</th>
                <th>Avg Score</th>
                <th>Deficit</th>
                <th>Loss Share %</th>
                <th>Bad (0) %</th>
                <th>Priority Quadrant</th>
              </tr>
            </thead>
            <tbody id="overallMatrixBody"></tbody>
          </table>
        </div>
      </div>

      <div class="panel">
        <div class="panel-head">
          <h2 id="overallLowChatsTitle">Overall Low-Score &amp; Alert Chats</h2>
          <button id="overallCriticalBtn" type="button">Zero-Score / Critical Only</button>
        </div>
        <div style="overflow-x:auto;">
          <table>
            <thead>
              <tr>
                <th>Date</th>
                <th>Participant</th>
                <th>Score</th>
                <th>Chat Link &amp; Flags</th>
                <th>Improvement / Remarks</th>
              </tr>
            </thead>
            <tbody id="overallLowChatsBody"></tbody>
          </table>
        </div>
      </div>
    </section>

    <!-- AGENT / AI SPECIFIC VIEW -->
    <section id="agentView" class="hidden">
      <div class="charts-grid">
        <div class="panel" style="margin-bottom:0;">
          <h2>Average Score Comparison (All Agents &amp; AI)</h2>
          <canvas id="scoreBarChart" height="190"></canvas>
        </div>
        <div class="panel" style="margin-bottom:0;">
          <h2 id="agentMatrixChartTitle">Improvement Matrix (Loss Share % vs. Deficit)</h2>
          <canvas id="matrixBubbleChart" height="190"></canvas>
        </div>
      </div>

      <div class="panel" style="margin-top:20px;">
        <h2 id="summaryTitle">Mistake Summary &amp; Coaching Actions</h2>
        <div id="summaryContent"></div>
      </div>

      <div class="panel">
        <h2 id="matrixTitle">Improvement Matrix (11 QA Criteria)</h2>
        <div style="overflow-x:auto;">
          <table>
            <thead>
              <tr>
                <th>Criterion</th>
                <th>Avg Score</th>
                <th>Deficit</th>
                <th>Loss Share %</th>
                <th>Bad (0) %</th>
                <th>Priority Quadrant</th>
              </tr>
            </thead>
            <tbody id="matrixBody"></tbody>
          </table>
        </div>
      </div>

      <div class="panel">
        <div class="panel-head">
          <h2 id="lowChatsTitle">Low-Score Chats &amp; Direct Links</h2>
          <button id="agentCriticalBtn" type="button">Zero-Score / Critical Only</button>
        </div>
        <div style="overflow-x:auto;">
          <table>
            <thead>
              <tr>
                <th>Date</th>
                <th>Score</th>
                <th>Chat Link &amp; Flags</th>
                <th>Improvement / Remarks</th>
              </tr>
            </thead>
            <tbody id="lowChatsBody"></tbody>
          </table>
        </div>
      </div>
    </section>
  </main>

  <script>
    const REPORT = {safe_json};
    const ISSUE_THEMES = [
      ["Tour / Package & Link Info Missing", ["package", "tour", "saint martin", "maldives", "link", "information", "info", "detail"]],
      ["Flight, Booking, Ticket & Fare", ["flight", "booking", "ticket", "price", "fare", "pnr", "air", "return"]],
      ["Image / Attachment Handling", ["image", "photo", "picture", "screenshot", "file", "media"]],
      ["Promo / Discount / Card Offers", ["discount", "promo", "card", "offer", "voucher", "cashback", "coupon"]],
      ["Baggage, Refund & Policy", ["baggage", "luggage", "refund", "cancel", "policy", "rule"]],
      ["Spam / Irrelevant / Repetitive Loop", ["spam", "irrelevant", "repeatedly", "continually", "no reason", "useless"]],
      ["Human Handover / Escalation", ["handover", "escalat", "interven", "human agent", "transfer"]]
    ];
    const PRODUCT_CX_SIGNALS = [
      ["Content / Knowledge Base & Links Gap", ["does not know", "no information", "lack of information", "did not provide any external links", "did not provide the links", "card-related discounts"]],
      ["Multimodal / Image Input Limitation", ["image query", "image", "screenshot", "photo", "picture", "attachment"]],
      ["Booking / Self-Service / Flow Friction", ["booking id", "return ticket", "least price", "process", "spam", "interven"]]
    ];
    const CRIT_RE = /\\b(spam|useless|escalat\\w*|critical|wrong|incorrect|failed|no information|lack of information|continually)\\b/i;

    let currentView = "overall";
    let currentPeriod = "daily";
    let selectedEntity = null;
    let criticalOnlyOverall = false;
    let criticalOnlyAgent = false;
    let trendChart = null;
    let overallCritChart = null;
    let barChart = null;
    let matrixChart = null;

    function esc(s) {{
      return String(s ?? "").replace(/[&<>"']/g, m => ({{
        "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
      }}[m]));
    }}

    function avg(arr) {{
      if (!arr.length) return null;
      return Math.round((arr.reduce((a, b) => a + b, 0) / arr.length) * 100) / 100;
    }}

    function median(arr) {{
      if (!arr.length) return null;
      const s = [...arr].sort((a, b) => a - b);
      const mid = Math.floor(s.length / 2);
      return s.length % 2 ? Math.round(s[mid] * 100) / 100 : Math.round(((s[mid - 1] + s[mid]) / 2) * 100) / 100;
    }}

    function isCriticalItem(c) {{
      const note = `${{c.improvement_note || ""}} ${{c.remarks || ""}}`.trim();
      return Boolean(c.is_critical) || c.score === 0 || CRIT_RE.test(note);
    }}

    function formatChatCell(c) {{
      const url = c.chat_id && String(c.chat_id).startsWith("http") ? c.chat_id : "";
      const linkHtml = url
        ? `<a href="${{esc(url)}}" target="_blank" rel="noopener noreferrer">${{esc(url)}}</a>`
        : esc(c.chat_id || "—");
      const badges = [];
      if (c.score === 0 || c.is_zero) badges.push(`<span class="badge b-zero">Zero (0)</span>`);
      else if (isCriticalItem(c)) badges.push(`<span class="badge b-zero">Critical</span>`);
      if ((c.repeat_count || 1) > 1 || c.is_repeat) badges.push(`<span class="badge b-repeat">Repeat (${{esc(c.repeat_count || 2)}}x)</span>`);
      return `${{linkHtml}}${{badges.join("")}}`;
    }}

    function buildMatrixFromRows(rows, critCols) {{
      const raw = [];
      let totalLost = 0;
      for (const c of critCols) {{
        const vals = rows.map(r => r.criteria && r.criteria[c]).filter(v => typeof v === "number" && !Number.isNaN(v));
        if (!vals.length) continue;
        const meanVal = vals.reduce((a, b) => a + b, 0) / vals.length;
        const deficit = 1.0 - meanVal;
        const lostPts = vals.reduce((a, b) => a + (1.0 - b), 0);
        const badRate = (vals.filter(v => v === 0.0).length / vals.length) * 100;
        totalLost += lostPts;
        raw.push({{ criterion: c, avg_score: Math.round(meanVal * 1000) / 1000, deficit: Math.round(deficit * 1000) / 1000, lostPts, bad_rate_pct: Math.round(badRate * 10) / 10 }});
      }}
      if (!raw.length) return [];
      const items = raw.map(x => ({{
        ...x,
        loss_share_pct: totalLost > 0 ? Math.round((x.lostPts / totalLost) * 1000) / 10 : 0
      }}));
      const medShare = median(items.map(i => i.loss_share_pct)) ?? 0;
      const medDef = median(items.map(i => i.deficit)) ?? 0;
      for (const it of items) {{
        const highF = it.loss_share_pct >= medShare;
        const highD = it.deficit >= medDef;
        it.quadrant = highF && highD ? "Fix First" : (!highF && highD ? "Edge-Case Coaching" : (highF && !highD ? "Polish" : "Maintain"));
      }}
      return items.sort((a, b) => b.loss_share_pct - a.loss_share_pct || b.deficit - a.deficit);
    }}

    function buildCustomWindow(startStr, endStr) {{
      const allRecs = REPORT.records || [];
      const lowThr = REPORT.low_threshold ?? 7.0;
      const critCols = REPORT.criteria || [];
      const sub = allRecs.filter(r => {{
        if (!r.date) return false;
        if (startStr && r.date < startStr) return false;
        if (endStr && r.date > endStr) return false;
        return true;
      }});

      const scored = sub.map(r => r.score).filter(v => typeof v === "number" && !Number.isNaN(v));
      const hScores = sub.filter(r => r.actor === "Human").map(r => r.score).filter(v => typeof v === "number" && !Number.isNaN(v));
      const aScores = sub.filter(r => r.actor === "AI").map(r => r.score).filter(v => typeof v === "number" && !Number.isNaN(v));

      const byChat = {{}};
      for (const r of sub) {{
        if (r.chat_id && typeof r.score === "number") {{
          byChat[r.chat_id] = byChat[r.chat_id] || [];
          byChat[r.chat_id].push(r.score);
        }}
      }}
      const chatAvgs = Object.values(byChat).map(arr => arr.reduce((a, b) => a + b, 0) / arr.length);

      const lowRows = sub.filter(r => typeof r.score === "number" && (r.score < lowThr || isCriticalItem(r)));
      const corpus = lowRows.filter(r => typeof r.score === "number" && r.score < lowThr);
      const themePool = corpus.length ? corpus : sub;

      const issues = [];
      for (const [label, kws] of ISSUE_THEMES) {{
        const hits = themePool.filter(r => {{
          const blob = `${{r.improvement_note || ""}} ${{r.remarks || ""}}`.toLowerCase();
          return kws.some(k => blob.includes(k));
        }});
        if (hits.length) {{
          issues.push({{
            issue: label,
            mentions: hits.length,
            share_of_low_pct: Math.round((hits.length / themePool.length) * 1000) / 10,
            sample_links: hits.map(h => h.chat_id).filter(u => String(u || "").startsWith("http")).slice(0, 3)
          }});
        }}
      }}
      issues.sort((a, b) => b.mentions - a.mentions);

      const prod = [];
      const explicitHits = sub.filter(r => r.product_note);
      if (explicitHits.length) {{
        prod.push({{
          area: "Dedicated Sheet Column (Product / App CX)",
          mentions: explicitHits.length,
          example_note: explicitHits[0].product_note,
          sample_links: explicitHits.map(m => m.chat_id).filter(u => String(u || "").startsWith("http")).slice(0, 3)
        }});
      }}
      for (const [label, phrases] of PRODUCT_CX_SIGNALS) {{
        const matched = sub.filter(r => {{
          if (r.product_note) return false;
          const blob = `${{r.improvement_note || ""}} ${{r.remarks || ""}}`.toLowerCase();
          return phrases.some(p => blob.includes(p));
        }});
        if (matched.length) {{
          const firstNote = matched.map(m => (m.improvement_note || m.remarks || "").trim()).find(Boolean) || "";
          prod.push({{
            area: label,
            mentions: matched.length,
            example_note: firstNote,
            sample_links: matched.map(m => m.chat_id).filter(u => String(u || "").startsWith("http")).slice(0, 3)
          }});
        }}
      }}
      prod.sort((a, b) => b.mentions - a.mentions);

      const byDate = {{}};
      for (const r of sub) {{
        if (!r.date || typeof r.score !== "number") continue;
        byDate[r.date] = byDate[r.date] || {{ all: [], human: [], ai: [] }};
        byDate[r.date].all.push(r.score);
        if (r.actor === "Human") byDate[r.date].human.push(r.score);
        if (r.actor === "AI") byDate[r.date].ai.push(r.score);
      }}
      const trendline = Object.keys(byDate).sort().map(d => ({{
        date: d,
        overall_avg: avg(byDate[d].all),
        human_avg: avg(byDate[d].human),
        ai_avg: avg(byDate[d].ai)
      }}));

      const actor_comparison = critCols.map(c => {{
        const hv = sub.filter(r => r.actor === "Human" && typeof r.criteria?.[c] === "number").map(r => r.criteria[c]);
        const av = sub.filter(r => r.actor === "AI" && typeof r.criteria?.[c] === "number").map(r => r.criteria[c]);
        const ha = hv.length ? Math.round((hv.reduce((a, b) => a + b, 0) / hv.length) * 1000) / 1000 : null;
        const aa = av.length ? Math.round((av.reduce((a, b) => a + b, 0) / av.length) * 1000) / 1000 : null;
        return {{ criterion: c, human_avg: ha, ai_avg: aa, human_minus_ai: (ha !== null && aa !== null) ? Math.round((ha - aa) * 1000) / 1000 : null }};
      }});

      const entities = {{}};
      const byEnt = {{}};
      for (const r of sub) {{
        byEnt[r.agent] = byEnt[r.agent] || [];
        byEnt[r.agent].push(r);
      }}
      for (const [entName, items] of Object.entries(byEnt)) {{
        const eScores = items.map(i => i.score).filter(v => typeof v === "number" && !Number.isNaN(v));
        const eLow = items.filter(i => typeof i.score === "number" && (i.score < lowThr || isCriticalItem(i)));
        const eMat = buildMatrixFromRows(items, critCols);
        const topCrit = eMat.filter(m => m.quadrant === "Fix First" || m.quadrant === "Polish").slice(0, 3).map(m => m.criterion);
        entities[entName] = {{
          count: items.length,
          avg_score: avg(eScores),
          median_score: median(eScores),
          low_score_count: eLow.length,
          low_chats: eLow,
          improvement_matrix: eMat,
          mistake_summary: {{
            headline: `${{eLow.length}} low/alert chat(s) in custom range` + (topCrit.length ? `; focus: ${{topCrit.join(", ")}}` : ""),
            source: "custom_range_calc",
            mistake_themes: topCrit.length ? topCrit : ["Review low-score remarks"],
            action_items: topCrit.slice(0, 2).map(c => `Audit low-score chats on '${{c}}' and verify SOP/link accuracy.`)
          }}
        }};
      }}

      return {{
        period: `Custom (${{startStr || "start"}} to ${{endStr || "end"}})`,
        total_records: sub.length,
        paired_cx: REPORT.all_time?.paired_cx || {{}},
        overall_summary: {{
          evaluated_rows: scored.length,
          unique_chats: Object.keys(byChat).length,
          mixed_avg_score: avg(scored),
          mixed_median_score: median(scored),
          chat_level_avg_score: avg(chatAvgs),
          human_avg_score: avg(hScores),
          ai_avg_score: avg(aScores),
          zero_score_count: sub.filter(r => r.score === 0).length,
          critical_alert_count: sub.filter(r => isCriticalItem(r)).length,
          low_score_rows_count: lowRows.length,
          low_chats: lowRows
        }},
        overall_matrix: buildMatrixFromRows(sub, critCols),
        actor_comparison,
        trendline,
        overall_highlights: {{
          top_dissatisfaction_issues: issues.slice(0, 5),
          product_cx_insights: prod.slice(0, 5)
        }},
        entities
      }};
    }}

    function initCustomDateDefaults() {{
      const dates = (REPORT.records || []).map(r => r.date).filter(Boolean).sort();
      if (dates.length) {{
        document.getElementById("startDateInput").value = dates[0];
        document.getElementById("endDateInput").value = dates[dates.length - 1];
      }}
    }}

    function renderMatrixRows(matrix) {{
      return (matrix || []).map(m => {{
        const qSlug = String(m.quadrant || "").replace(/\\s+/g, "-");
        return `
          <tr>
            <td><strong>${{esc(m.criterion)}}</strong></td>
            <td>${{esc(m.avg_score)}}</td>
            <td>${{esc(m.deficit)}}</td>
            <td>${{esc(m.loss_share_pct)}}%</td>
            <td>${{esc(m.bad_rate_pct)}}%</td>
            <td><span class="badge q-${{esc(qSlug)}}">${{esc(m.quadrant)}}</span></td>
          </tr>
        `;
      }}).join("") || `<tr><td colspan="6" class="muted">No criteria data for this window.</td></tr>`;
    }}

    function render() {{
      const customBox = document.getElementById("customDateBox");
      customBox.classList.toggle("hidden", currentPeriod !== "custom");
      document.getElementById("overallCriticalBtn").classList.toggle("active", criticalOnlyOverall);
      document.getElementById("agentCriticalBtn").classList.toggle("active", criticalOnlyAgent);

      const win = currentPeriod === "custom"
        ? buildCustomWindow(
            document.getElementById("startDateInput").value,
            document.getElementById("endDateInput").value
          )
        : REPORT[currentPeriod];

      const entities = Object.keys(win.entities || {{}});
      if (!selectedEntity || !win.entities[selectedEntity]) {{
        selectedEntity = entities.includes("AI") ? "AI" : (entities[0] || "");
      }}

      const sel = document.getElementById("entitySelect");
      sel.classList.toggle("hidden", currentView !== "agent");
      sel.innerHTML = entities.map(e =>
        `<option value="${{esc(e)}}" ${{e === selectedEntity ? "selected" : ""}}>${{esc(e)}} (${{win.entities[e].count}})</option>`
      ).join("");

      document.getElementById("overallView").classList.toggle("hidden", currentView !== "overall");
      document.getElementById("agentView").classList.toggle("hidden", currentView !== "agent");

      const ov = win.overall_summary || {{}};
      const oh = win.overall_highlights || {{}};
      const cx = win.paired_cx || {{}};
      const ent = win.entities[selectedEntity] || {{}};

      document.getElementById("metaLine").textContent =
        `Period: ${{win.period}} · View: ${{currentView === "overall" ? "Overall QA (Mixed)" : selectedEntity}} · Zero-Score: ${{ov.zero_score_count ?? 0}} · Critical Alerts: ${{ov.critical_alert_count ?? 0}}`;

      if (currentView === "overall") {{
        document.getElementById("kpiGrid").innerHTML = `
          <div class="kpi"><div class="kpi-label">Overall Mixed Avg</div><div class="kpi-val">${{ov.mixed_avg_score ?? "—"}}</div><div class="muted">${{ov.evaluated_rows ?? 0}} rows across ${{ov.unique_chats ?? 0}} chats</div></div>
          <div class="kpi"><div class="kpi-label">Human Avg / AI Avg</div><div class="kpi-val">${{ov.human_avg_score ?? "—"}} / ${{ov.ai_avg_score ?? "—"}}</div><div class="muted">Chat-level avg: ${{ov.chat_level_avg_score ?? "—"}}</div></div>
          <div class="kpi"><div class="kpi-label">Zero-Score / Critical</div><div class="kpi-val">${{ov.zero_score_count ?? 0}} / ${{ov.critical_alert_count ?? 0}}</div><div class="muted">Score = 0 / severe remarks</div></div>
          <div class="kpi"><div class="kpi-label">AI Rescue Rate</div><div class="kpi-val">${{cx.ai_rescue_rate_pct != null ? cx.ai_rescue_rate_pct + "%" : "—"}}</div><div class="muted">Human − AI gap: ${{cx.avg_human_minus_ai ?? "—"}}</div></div>
        `;

        const issues = oh.top_dissatisfaction_issues || [];
        document.getElementById("dissatisfactionBox").innerHTML = issues.length
          ? `<ul>${{issues.map(i => {{
              const links = (i.sample_links || []).map((u, idx) => `<a href="${{esc(u)}}" target="_blank" rel="noopener">Chat ${{idx + 1}}</a>`).join(" · ");
              return `<li><strong>${{esc(i.issue)}}</strong> — ${{i.mentions}} mention(s) (${{i.share_of_low_pct}}%) ${{links ? `<span class="muted">[${{links}}]</span>` : ""}}</li>`;
            }}).join("")}}</ul>`
          : `<p class="muted">No dissatisfaction themes found in this window.</p>`;

        const prod = oh.product_cx_insights || [];
        document.getElementById("productInsightsBox").innerHTML = prod.length
          ? `<ul>${{prod.map(p => {{
              const links = (p.sample_links || []).map((u, idx) => `<a href="${{esc(u)}}" target="_blank" rel="noopener">Chat ${{idx + 1}}</a>`).join(" · ");
              return `<li><strong>${{esc(p.area)}}</strong> (${{p.mentions}})<div class="muted">${{esc(p.example_note)}} ${{links ? `· ${{links}}` : ""}}</div></li>`;
            }}).join("")}}</ul>`
          : `<p class="muted">No product/app CX signals flagged in this window.</p>`;

        const tl = win.trendline || [];
        if (trendChart) trendChart.destroy();
        trendChart = new Chart(document.getElementById("trendChart"), {{
          type: "line",
          data: {{
            labels: tl.map(t => t.date),
            datasets: [
              {{ label: "Overall Mixed", data: tl.map(t => t.overall_avg), borderColor: "#0f62fe", tension: 0.25 }},
              {{ label: "Human", data: tl.map(t => t.human_avg), borderColor: "#1b6e3b", tension: 0.25 }},
              {{ label: "AI", data: tl.map(t => t.ai_avg), borderColor: "#b26a00", tension: 0.25 }}
            ]
          }},
          options: {{ responsive: true, scales: {{ y: {{ min: 0, max: 10 }} }} }}
        }});

        const ovMatrix = win.overall_matrix || [];
        if (overallCritChart) overallCritChart.destroy();
        overallCritChart = new Chart(document.getElementById("overallCritChart"), {{
          type: "bar",
          data: {{
            labels: ovMatrix.map(m => m.criterion),
            datasets: [{{
              label: "Score Deficit (1.0 − Avg)",
              data: ovMatrix.map(m => m.deficit),
              backgroundColor: "#0f62fe",
              borderRadius: 6
            }}]
          }},
          options: {{
            indexAxis: "y",
            responsive: true,
            plugins: {{ legend: {{ display: false }} }},
            scales: {{ x: {{ beginAtZero: true }} }}
          }}
        }});

        const comp = win.actor_comparison || [];
        document.getElementById("actorCompBody").innerHTML = comp.map(row => {{
          const gapStr = row.human_minus_ai == null ? "—" : (row.human_minus_ai > 0 ? `+${{row.human_minus_ai}}` : `${{row.human_minus_ai}}`);
          return `
            <tr>
              <td><strong>${{esc(row.criterion)}}</strong></td>
              <td>${{esc(row.human_avg ?? "—")}}</td>
              <td>${{esc(row.ai_avg ?? "—")}}</td>
              <td><strong>${{esc(gapStr)}}</strong></td>
            </tr>
          `;
        }}).join("") || `<tr><td colspan="4" class="muted">No criteria comparison data.</td></tr>`;

        document.getElementById("overallMatrixBody").innerHTML = renderMatrixRows(ovMatrix);

        const rawLow = ov.low_chats || [];
        const shownLow = criticalOnlyOverall ? rawLow.filter(isCriticalItem) : rawLow;
        document.getElementById("overallLowChatsTitle").textContent =
          `Overall Low-Score & Alert Chats (${{shownLow.length}}${{criticalOnlyOverall ? " critical" : ""}})`;
        document.getElementById("overallLowChatsBody").innerHTML = shownLow.map(c => {{
          const note = c.improvement_note || c.remarks || "—";
          return `
            <tr>
              <td>${{esc(c.date || "—")}}</td>
              <td>${{esc(c.agent || c.actor || "—")}}</td>
              <td><strong>${{esc(c.score)}}</strong></td>
              <td>${{formatChatCell(c)}}</td>
              <td>${{esc(note)}}</td>
            </tr>
          `;
        }}).join("") || `<tr><td colspan="5" class="muted">No matching chats in this period.</td></tr>`;
      }} else {{
        document.getElementById("kpiGrid").innerHTML = `
          <div class="kpi"><div class="kpi-label">${{esc(selectedEntity)}} Avg Score</div><div class="kpi-val">${{ent.avg_score ?? "—"}}</div><div class="muted">Median: ${{ent.median_score ?? "—"}} · ${{ent.count ?? 0}} chats</div></div>
          <div class="kpi"><div class="kpi-label">Low-Score Chats</div><div class="kpi-val">${{ent.low_score_count ?? 0}}</div><div class="muted">Threshold &lt; ${{REPORT.low_threshold}}</div></div>
          <div class="kpi"><div class="kpi-label">Overall Mixed Avg</div><div class="kpi-val">${{ov.mixed_avg_score ?? "—"}}</div><div class="muted">${{ov.evaluated_rows ?? 0}} total rows</div></div>
          <div class="kpi"><div class="kpi-label">AI Rescue Rate</div><div class="kpi-val">${{cx.ai_rescue_rate_pct != null ? cx.ai_rescue_rate_pct + "%" : "—"}}</div><div class="muted">Human − AI gap: ${{cx.avg_human_minus_ai ?? "—"}}</div></div>
        `;

        const scores = entities.map(e => win.entities[e].avg_score ?? 0);
        if (barChart) barChart.destroy();
        barChart = new Chart(document.getElementById("scoreBarChart"), {{
          type: "bar",
          data: {{
            labels: entities,
            datasets: [{{
              label: "Average Score",
              data: scores,
              backgroundColor: entities.map(l => l === selectedEntity ? "#0f62fe" : "#93c5fd"),
              borderRadius: 6
            }}]
          }},
          options: {{
            responsive: true,
            plugins: {{ legend: {{ display: false }} }},
            scales: {{ y: {{ beginAtZero: true }} }}
          }}
        }});

        const matrix = ent.improvement_matrix || [];
        document.getElementById("agentMatrixChartTitle").textContent = `Improvement Matrix — ${{selectedEntity}}`;
        if (matrixChart) matrixChart.destroy();
        matrixChart = new Chart(document.getElementById("matrixBubbleChart"), {{
          type: "scatter",
          data: {{
            datasets: [{{
              label: selectedEntity,
              data: matrix.map(m => ({{
                x: m.loss_share_pct,
                y: m.deficit,
                r: Math.max(6, Math.min(18, (m.bad_rate_pct || 5) * 0.35 + 5)),
                label: m.criterion
              }})),
              backgroundColor: "rgba(15, 98, 254, 0.65)"
            }}]
          }},
          options: {{
            responsive: true,
            plugins: {{
              legend: {{ display: false }},
              tooltip: {{
                callbacks: {{
                  label: ctx => `${{ctx.raw.label}}: Loss ${{ctx.raw.x}}%, Deficit ${{ctx.raw.y}}`
                }}
              }}
            }},
            scales: {{
              x: {{ title: {{ display: true, text: "Point-Loss Share (%)" }} }},
              y: {{ title: {{ display: true, text: "Score Deficit (1.0 − Avg)" }} }}
            }}
          }}
        }});

        const ms = ent.mistake_summary || {{}};
        document.getElementById("summaryTitle").textContent = `Mistake Summary — ${{selectedEntity}}`;
        document.getElementById("summaryContent").innerHTML = `
          <p><strong>${{esc(ms.headline || "No low-score summary available.")}}</strong> <span class="muted">(${{esc(ms.source || "")}})</span></p>
          <div><strong>Top Mistake Themes:</strong><ul>${{(ms.mistake_themes || []).map(t => `<li>${{esc(t)}}</li>`).join("") || "<li>None</li>"}}</ul></div>
          <div style="margin-top:10px;"><strong>Suggested Next Actions:</strong><ul>${{(ms.action_items || []).map(a => `<li>${{esc(a)}}</li>`).join("") || "<li>None</li>"}}</ul></div>
        `;

        document.getElementById("matrixTitle").textContent = `Improvement Matrix — ${{selectedEntity}}`;
        document.getElementById("matrixBody").innerHTML = renderMatrixRows(matrix);

        const rawEntLow = ent.low_chats || [];
        const shownEntLow = criticalOnlyAgent ? rawEntLow.filter(isCriticalItem) : rawEntLow;
        document.getElementById("lowChatsTitle").textContent =
          `Low-Score Chats (${{shownEntLow.length}}${{criticalOnlyAgent ? " critical" : ""}}) — ${{selectedEntity}}`;
        document.getElementById("lowChatsBody").innerHTML = shownEntLow.map(c => {{
          const note = c.improvement_note || c.remarks || "—";
          return `
            <tr>
              <td>${{esc(c.date || "—")}}</td>
              <td><strong>${{esc(c.score)}}</strong></td>
              <td>${{formatChatCell(c)}}</td>
              <td>${{esc(note)}}</td>
            </tr>
          `;
        }}).join("") || `<tr><td colspan="4" class="muted">No matching chats in this period.</td></tr>`;
      }}
    }}

    document.querySelectorAll("#viewButtons button").forEach(btn => {{
      btn.addEventListener("click", () => {{
        document.querySelectorAll("#viewButtons button").forEach(b => b.classList.remove("active"));
        btn.classList.add("active");
        currentView = btn.dataset.view;
        render();
      }});
    }});

    document.querySelectorAll("#periodButtons button").forEach(btn => {{
      btn.addEventListener("click", () => {{
        document.querySelectorAll("#periodButtons button").forEach(b => b.classList.remove("active"));
        btn.classList.add("active");
        currentPeriod = btn.dataset.period;
        render();
      }});
    }});

    document.getElementById("overallCriticalBtn").addEventListener("click", () => {{
      criticalOnlyOverall = !criticalOnlyOverall;
      render();
    }});
    document.getElementById("agentCriticalBtn").addEventListener("click", () => {{
      criticalOnlyAgent = !criticalOnlyAgent;
      render();
    }});
    document.getElementById("startDateInput").addEventListener("change", () => {{
      if (currentPeriod === "custom") render();
    }});
    document.getElementById("endDateInput").addEventListener("change", () => {{
      if (currentPeriod === "custom") render();
    }});
    document.getElementById("entitySelect").addEventListener("change", e => {{
      selectedEntity = e.target.value;
      render();
    }});

    initCustomDateDefaults();
    render();
  </script>
</body>
</html>
"""
  Path(out_html).write_text(html_template, encoding="utf-8")
  print(f"Generated {out_html} from {json_path}")


if __name__ == "__main__":
  build_html_report()