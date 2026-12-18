"""Streamlit dashboard; start using python -m streamlit run dashboard.py."""
import html
import json
import os
from urllib.parse import quote
import httpx
import pandas as pd
import plotly.express as px
import streamlit as st
from styles import PALETTE, inject_styles, style_plotly_figure

BASE = os.getenv("SENTINEL_API_URL", "http://127.0.0.1:8000").rstrip("/")
DEMO = os.getenv("SENTINEL_DEMO_ORIGIN", "http://127.0.0.1:8000")

st.set_page_config(page_title="API Sentinel", layout="wide")
inject_styles()


def api(method, path, **kwargs):
    response = httpx.request(method, BASE + path, timeout=120.0, trust_env=False, **kwargs)
    if response.is_error:
        try:
            detail = response.json().get("detail", response.reason_phrase)
        except ValueError:
            detail = response.reason_phrase
        raise ValueError(f"HTTP {response.status_code}: {detail}")
    return response


def get(path, **kwargs):
    return api("GET", path, **kwargs).json()


def action(method, path, **kwargs):
    try:
        response = api(method, path, **kwargs)
        return response.json() if response.content else True
    except (httpx.HTTPError, ValueError) as exc:
        st.error(str(exc))
        return None


def _style_result(val):
    if val == "PASS":
        return f"color: {PALETTE['success']}; font-weight: 600; background-color: {PALETTE['success_bg']};"
    if val == "FAIL":
        return f"color: {PALETTE['failure']}; font-weight: 600; background-color: {PALETTE['failure_bg']};"
    return ""


def show_runs(records, height=None):
    if not records:
        st.info("No test executions yet. Load the demo suite or create a test and run it.")
        return
    df = pd.DataFrame(records)
    df["result"] = df["passed"].map({True: "PASS", False: "FAIL"})
    display = df[["id", "created_at", "suite", "name", "method", "result", "status_code", "latency_ms"]].rename(
        columns={
            "id": "Run ID",
            "created_at": "Executed (UTC)",
            "suite": "Suite",
            "name": "Test",
            "method": "Method",
            "result": "Result",
            "status_code": "HTTP",
            "latency_ms": "Latency (ms)",
        }
    )
    styled = display.style.map(_style_result, subset=["Result"])
    kwargs = {"hide_index": True, "width": "stretch", "column_config": {"Latency (ms)": st.column_config.NumberColumn(format="%.2f")}}
    if height:
        kwargs["height"] = height
    st.dataframe(styled, **kwargs)


def inspect_run(records):
    if not records:
        return
    ids = {r["id"]: r for r in records}
    selected = st.selectbox("Inspect execution", list(ids), format_func=lambda key: f"#{key} — {ids[key]['name']}")
    run = ids[selected]
    if run["error"]:
        st.error(run["error"])
    for assertion in run["assertions"]:
        ok = assertion["passed"]
        row_cls = "assertion-pass" if ok else "assertion-fail"
        badge_cls = "badge-pass" if ok else "badge-fail"
        badge_txt = "PASS" if ok else "FAIL"
        name_esc = html.escape(str(assertion["name"]))
        detail_esc = html.escape(str(assertion["detail"]))
        st.markdown(
            f'<div class="assertion-row {row_cls}">'
            f'<span class="{badge_cls}">{badge_txt}</span>'
            f'<span class="assertion-name">{name_esc}</span>'
            f'<span class="assertion-detail">{detail_esc}</span>'
            f"</div>",
            unsafe_allow_html=True,
        )


with st.sidebar:
    st.markdown(
        '<div class="sb-brand">'
        '<div class="sb-title">API Sentinel</div>'
        '<div class="sb-subtitle">REST API QA &amp; Monitoring</div>'
        "</div>",
        unsafe_allow_html=True,
    )
    page = st.radio(
        "Workspace",
        ["Overview", "Test library", "Suite runner", "Run history & reports"],
        label_visibility="collapsed",
    )
    st.divider()
    if st.button("Load demo suite", width="stretch"):
        result = action("POST", "/seed")
        if result is not None:
            st.success(f"{result['created']} demo cases added.")
    st.markdown(
        f'<div class="sb-footer">'
        f'<div class="sb-footer-label">Backend</div>'
        f'<div class="sb-footer-url">{html.escape(BASE)}</div>'
        f"</div>",
        unsafe_allow_html=True,
    )

try:
    cases = get("/cases")
    records = get("/runs", params={"limit": 500})
except (httpx.HTTPError, ValueError) as exc:
    st.error(f"Backend unavailable: {exc}")
    st.code("python -m uvicorn sentinel.api:app --host 127.0.0.1 --port 8000")
    st.stop()

if "notice" in st.session_state:
    st.success(st.session_state.pop("notice"))

if page == "Overview":
    head_left, head_right = st.columns([5, 1])
    with head_left:
        st.title("Overview")
        st.caption("Live metrics from the most recent 500 executions.")
    with head_right:
        if st.button("Refresh results", width="stretch"):
            st.rerun()

    total = len(records)
    passed = sum(r["passed"] for r in records)
    avg = sum(r["latency_ms"] for r in records) / total if total else 0

    st.markdown('<div class="kpi-strip-marker"></div>', unsafe_allow_html=True)
    for col, label, value in zip(
        st.columns(4),
        ["Executions", "Pass rate", "Failed", "Mean latency"],
        [total, f"{passed / total:.1%}" if total else "—", total - passed, f"{avg:.1f} ms" if total else "—"],
    ):
        col.metric(label, value)

    if records:
        df = pd.DataFrame(records).sort_values("id")
        df["result"] = df["passed"].map({True: "Passed", False: "Failed"})
        df["time"] = pd.to_datetime(df["created_at"])

        left, right = st.columns([1.85, 1])
        with left:
            st.subheader("Latency trend")
            fig = px.line(
                df,
                x="time",
                y="latency_ms",
                markers=True,
                hover_data=["name", "result"],
                labels={"time": "Time (UTC)", "latency_ms": "Latency (ms)"},
                color_discrete_sequence=[PALETTE["primary"]],
            )
            fig.update_traces(line=dict(width=2), marker=dict(size=5))
            style_plotly_figure(fig, height=260)
            st.plotly_chart(fig, width="stretch")
        with right:
            st.subheader("Execution outcomes")
            counts = pd.DataFrame(
                {
                    "Outcome": ["Passed", "Failed"],
                    "Count": [passed, total - passed],
                }
            )
            bar = px.bar(
                counts,
                x="Count",
                y="Outcome",
                orientation="h",
                color="Outcome",
                text="Count",
                color_discrete_map={"Passed": PALETTE["success"], "Failed": PALETTE["failure"]},
                labels={"Count": "Executions", "Outcome": ""},
            )
            bar.update_traces(textposition="outside", cliponaxis=False, width=0.45)
            style_plotly_figure(bar, height=260)
            bar.update_yaxes(showgrid=False, categoryorder="array", categoryarray=["Failed", "Passed"])
            bar.update_xaxes(rangemode="tozero")
            st.plotly_chart(bar, width="stretch")

    st.subheader("Recent executions")
    show_runs(records[:25], height=360 if records else None)

elif page == "Test library":
    st.title("Test library")
    st.caption("Create, edit, and run individual API test definitions.")
    by_id = {c["id"]: c for c in cases}

    selector_col, editor_col = st.columns([1, 2.3], gap="medium")

    with selector_col:
        st.markdown('<div class="section-label">Definitions</div>', unsafe_allow_html=True)
        selected = st.selectbox(
            "Test definition",
            [0] + list(by_id),
            format_func=lambda v: "+ New test" if v == 0 else f"{by_id[v]['suite']} / {by_id[v]['name']}",
            label_visibility="collapsed",
        )
        if cases:
            summary_df = pd.DataFrame(cases)[["id", "suite", "method", "name"]].rename(
                columns={"id": "ID", "suite": "Suite", "method": "Method", "name": "Test"}
            )
            st.dataframe(summary_df, hide_index=True, width="stretch", height=320)
        else:
            st.info("No saved tests. Create one or load the demo suite.")

        if selected:
            st.markdown('<div class="section-label" style="margin-top:8px;">Actions</div>', unsafe_allow_html=True)
            if st.button("Run selected test", type="primary", width="stretch"):
                result = action("POST", f"/cases/{selected}/run")
                if result:
                    st.session_state.notice = f"Execution #{result['id']}: {'PASS' if result['passed'] else 'FAIL'}"
                    st.rerun()
            confirm = st.checkbox("Confirm deletion")
            if st.button("Delete test", disabled=not confirm, width="stretch"):
                if action("DELETE", f"/cases/{selected}") is not None:
                    st.session_state.notice = "Test removed. Historical runs retained."
                    st.rerun()

    with editor_col:
        current = by_id.get(selected, {})
        methods = ["GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"]
        with st.form(f"editor_{selected}"):
            a, b = st.columns(2)
            name = a.text_input("Test name", current.get("name", ""))
            suite = b.text_input("Suite", current.get("suite", "Default"))

            a, b = st.columns([1, 3.5])
            method = a.selectbox("Method", methods, index=methods.index(current.get("method", "GET")))
            with b:
                st.markdown('<div class="mono-input">', unsafe_allow_html=True)
                url = st.text_input("Endpoint URL", current.get("url", DEMO + "/demo/health"))
                st.markdown("</div>", unsafe_allow_html=True)

            a, b = st.columns(2)
            expected = a.number_input("Expected HTTP status", 100, 599, current.get("expected_status", 200))
            max_ms = b.number_input("Latency limit (ms)", 1, 30000, current.get("max_ms", 1500))

            st.markdown('<div class="section-label" style="margin-top:6px;">Request headers (JSON)</div>', unsafe_allow_html=True)
            headers = st.text_area(
                "Request headers (JSON object)",
                json.dumps(current.get("headers", {}), indent=2),
                height=85,
                label_visibility="collapsed",
                help="Use environment variable placeholders for secrets, e.g. Bearer ${API_TOKEN}. Never paste actual credentials.",
            )

            st.markdown('<div class="section-label">Request body (JSON)</div>', unsafe_allow_html=True)
            body = st.text_area(
                "JSON request body (null = none)",
                json.dumps(current.get("body"), indent=2),
                height=95,
                label_visibility="collapsed",
            )

            st.markdown('<div class="section-label">Response assertions (JSON)</div>', unsafe_allow_html=True)
            checks = st.text_area(
                "JSON assertions (array)",
                json.dumps(current.get("checks", []), indent=2),
                height=110,
                label_visibility="collapsed",
                help='Example: [{"path":"status","operator":"equals","value":"healthy"}]. Operators: exists, equals, contains.',
            )

            save = st.form_submit_button("Save test", type="primary")
        if save:
            try:
                spec = dict(
                    name=name,
                    suite=suite,
                    method=method,
                    url=url,
                    expected_status=expected,
                    max_ms=max_ms,
                    headers=json.loads(headers),
                    body=json.loads(body),
                    checks=json.loads(checks),
                )
                result = action("PUT" if selected else "POST", f"/cases/{selected}" if selected else "/cases", json=spec)
                if result:
                    st.session_state.notice = "Test saved."
                    st.rerun()
            except ValueError as exc:
                st.error(f"Invalid JSON: {exc}")

elif page == "Suite runner":
    st.title("Suite runner")
    st.caption("Execute a saved group of tests sequentially.")
    suites = sorted({c["suite"] for c in cases})
    if suites:
        ctrl_left, ctrl_right = st.columns([3, 1], vertical_alignment="bottom")
        with ctrl_left:
            suite = st.selectbox("Test suite", suites)
        members = [c for c in cases if c["suite"] == suite]
        with ctrl_right:
            run_clicked = st.button(f"Run {len(members)} tests", type="primary", width="stretch")

        suite_df = pd.DataFrame(members)[["name", "method", "url", "expected_status", "max_ms"]].rename(
            columns={
                "name": "Test",
                "method": "Method",
                "url": "Endpoint URL",
                "expected_status": "Expected HTTP",
                "max_ms": "Max latency (ms)",
            }
        )
        st.dataframe(suite_df, hide_index=True, width="stretch")

        if run_clicked:
            with st.spinner("Executing suite..."):
                result = action("POST", f"/suites/{quote(suite, safe='')}/run")
            if result is not None:
                st.session_state["last_suite"] = result
        if st.session_state.get("last_suite") and st.session_state["last_suite"][0]["suite"] == suite:
            batch = st.session_state["last_suite"]
            st.subheader(f"Latest result: {sum(r['passed'] for r in batch)}/{len(batch)} passed")
            show_runs(batch)
            inspect_run(batch)
    else:
        st.info("Add a test case or load the demo suite in the sidebar.")

else:
    st.title("Run history & reports")
    st.caption("Filter recent execution records and export up to 10,000 matching runs.")
    suites = sorted({r["suite"] for r in records})

    flt_col, prep_col = st.columns([3, 1.3], vertical_alignment="bottom")
    with flt_col:
        chosen = st.selectbox("Filter by suite", ["All suites"] + suites)
    with prep_col:
        prepare_clicked = st.button("Prepare CSV and JSON exports", width="stretch")

    filtered = [r for r in records if chosen == "All suites" or r["suite"] == chosen]

    if prepare_clicked:
        params = {} if chosen == "All suites" else {"suite": chosen}
        try:
            csv_res = api("GET", "/reports/csv", params=params).content
            json_res = api("GET", "/reports/json", params=params).content
            st.session_state.exports = (chosen, csv_res, json_res)
        except (httpx.HTTPError, ValueError) as exc:
            st.error(str(exc))

    if st.session_state.get("exports") and st.session_state.exports[0] == chosen:
        dl_a, dl_b, _ = st.columns([1, 1, 3])
        dl_a.download_button("Download CSV", st.session_state.exports[1], "sentinel-results.csv", "text/csv", width="stretch")
        dl_b.download_button("Download JSON", st.session_state.exports[2], "sentinel-results.json", "application/json", width="stretch")

    show_runs(filtered, height=380 if filtered else None)
    inspect_run(filtered)
