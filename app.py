import csv
import io
import os
import openpyxl
import streamlit as st
from groq import Groq

st.set_page_config(
    page_title="Excel Report Generator",
    page_icon="📊",
    layout="centered",
)

st.title("Excel Report Generator")
st.caption("Upload an `.xlsx` file to generate a report using Groq (`llama-3.1-8b-instant`).")

MODEL_NAME = "llama-3.1-8b-instant"

SYSTEM_PROMPT = (
    "You are a clear, accurate data analyst. Given sheet details and sample rows "
    "from an Excel spreadsheet, write a structured report with: "
    "1) Key Takeaways, 2) Notable Metrics/Trends, and 3) Anomalies or Next Steps. "
    "Only state numbers or facts that appear in the provided rows."
)


def get_groq_api_key() -> str | None:
    if "GROQ_API_KEY" in st.secrets:
        return st.secrets["GROQ_API_KEY"]
    return os.environ.get("GROQ_API_KEY")


def rows_to_csv_preview(rows: list[list], max_rows: int = 40) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf)
    for row in rows[:max_rows]:
        writer.writerow(["" if v is None else v for v in row])
    return buf.getvalue()


api_key = get_groq_api_key()
if not api_key:
    st.error("Missing `GROQ_API_KEY`. Add it in Streamlit Cloud Secrets when deploying.")
    st.stop()

client = Groq(api_key=api_key)

uploaded_file = st.file_uploader("Upload `.xlsx` file", type=["xlsx"])

if uploaded_file is not None:
    wb = openpyxl.load_workbook(uploaded_file, data_only=True, read_only=True)
    sheet_name = st.selectbox("Select worksheet", wb.sheetnames)
    ws = wb[sheet_name]

    rows = [list(r) for r in ws.iter_rows(values_only=True)]
    wb.close()

    if not rows:
        st.warning("This worksheet is empty.")
        st.stop()

    headers = [str(h) if h is not None else f"Col_{i+1}" for i, h in enumerate(rows[0])]
    data_rows = rows[1:]

    st.write(f"**Rows:** {len(data_rows)} | **Columns:** {len(headers)}")
    preview_records = [
        {headers[i]: (r[i] if i < len(r) else None) for i in range(len(headers))}
        for r in data_rows[:20]
    ]
    st.dataframe(preview_records, use_container_width=True)

    if st.button("Generate Report", type="primary"):
        csv_sample = rows_to_csv_preview([headers] + data_rows, max_rows=40)
        prompt_payload = (
            f"Worksheet: {sheet_name}\n"
            f"Total data rows: {len(data_rows)} | Columns ({len(headers)}): {', '.join(headers)}\n\n"
            f"Sample rows (CSV, up to 40 rows):\n{csv_sample}"
        )

        with st.spinner("Generating report..."):
            try:
                response = client.chat.completions.create(
                    model=MODEL_NAME,
                    messages=[
                        {"role": "system", "content": SYSTEM_PROMPT},
                        {"role": "user", "content": prompt_payload},
                    ],
                    temperature=0.2,
                )
                report = response.choices[0].message.content or ""
            except Exception as exc:
                st.error(f"Failed to generate report: {exc}")
                st.stop()

        st.subheader("Generated Report")
        st.markdown(report)
        st.download_button(
            label="Download Report (.md)",
            data=report,
            file_name=f"{uploaded_file.name.rsplit('.', 1)[0]}_report.md",
            mime="text/markdown",
        )