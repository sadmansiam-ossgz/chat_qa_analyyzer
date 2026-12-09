import json
from pathlib import Path
import tempfile
import streamlit as st
import streamlit.components.v1 as components

from build_site import build_html_report
from report_builder import generate_report_bundle
from summarizer import get_groq_api_key

st.set_page_config(
    page_title="GoZayaan Chat QA Report Generator",
    page_icon="📊",
    layout="wide",
)

st.title("GoZayaan Chat QA Report Generator")
st.caption(
    "Upload a scorecard `.xlsx` export to generate the interactive QA report."
)

has_groq = bool(get_groq_api_key())
uploaded_file = st.file_uploader("Upload `.xlsx` file", type=["xlsx"])
use_llm = st.checkbox(
    "Use Groq AI mistake summaries",
    value=has_groq,
    disabled=not has_groq,
    help=(
        "Uses GROQ_API_KEY from Streamlit Secrets / environment; falls back"
        " to rule-based summaries if disabled."
    ),
)

if uploaded_file is not None:
  with tempfile.TemporaryDirectory() as tmpdir:
    tmp_path = Path(tmpdir)
    xlsx_path = tmp_path / uploaded_file.name
    json_path = tmp_path / "report_data.json"
    html_path = tmp_path / "index.html"

    xlsx_path.write_bytes(uploaded_file.getvalue())

    with st.spinner("Processing Chat QA data..."):
      try:
        bundle = generate_report_bundle(
            source_path=str(xlsx_path),
            use_llm=use_llm,
        )
        json_path.write_text(
            json.dumps(bundle, indent=2, default=str), encoding="utf-8"
        )
        build_html_report(
            json_path=str(json_path),
            out_html=str(html_path),
        )
        html_content = html_path.read_text(encoding="utf-8")
      except Exception as exc:
        st.error(f"Could not generate report: {exc}")
        st.stop()

    st.success("Report generated.")
    st.download_button(
        label="Download Interactive Report (.html)",
        data=html_content,
        file_name=f"{uploaded_file.name.rsplit('.', 1)[0]}_report.html",
        mime="text/html",
    )
    components.html(html_content, height=1100, scrolling=True)