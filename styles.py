"""Centralized UI palette, CSS, and Plotly styling for API Sentinel."""

import streamlit as st

PALETTE = {
    "bg": "#F5F6F8",
    "surface": "#FFFFFF",
    "sidebar": "#243142",
    "sidebar_active": "#36465A",
    "sidebar_text": "#E6ECF2",
    "sidebar_muted": "#9AA8BA",
    "primary": "#365D96",
    "primary_hover": "#2B4C7E",
    "text": "#202830",
    "text_muted": "#667085",
    "border": "#DDE2E7",
    "grid": "#EEF1F4",
    "success": "#28764B",
    "success_bg": "#F2F8F4",
    "failure": "#B23D3D",
    "failure_bg": "#FCF4F4",
    "warning": "#B7791F",
    "warning_bg": "#FDF8EE",
}

FONT_SANS = 'Inter, "Segoe UI", -apple-system, BlinkMacSystemFont, "Helvetica Neue", sans-serif'
FONT_MONO = '"JetBrains Mono", "Cascadia Code", "Fira Code", Consolas, "Courier New", monospace'


def inject_styles() -> None:
    """Inject enterprise CSS rules matching the API Sentinel design system."""
    p = PALETTE
    st.markdown(
        f"""<style>
        html, body, [class*="css"], .stApp {{
            font-family: {FONT_SANS};
            font-size: 14px;
            color: {p['text']};
            background-color: {p['bg']};
        }}

        /* Main container layout */
        .stMainBlockContainer, .block-container {{
            max-width: 1360px;
            padding-top: 3.25rem !important;
            padding-bottom: 2rem;
            padding-left: 2rem;
            padding-right: 2rem;
        }}

        /* Typography hierarchy */
        h1 {{
            font-size: 24px !important;
            font-weight: 600 !important;
            letter-spacing: -0.015em !important;
            color: {p['text']} !important;
            margin-bottom: 0.25rem !important;
            padding-top: 0 !important;
        }}
        h2, h3, [data-testid="stSubheader"] {{
            font-size: 16px !important;
            font-weight: 600 !important;
            color: {p['text']} !important;
            margin-top: 0.75rem !important;
            margin-bottom: 0.4rem !important;
        }}
        .stCaption, [data-testid="stCaptionContainer"] {{
            font-size: 13px !important;
            color: {p['text_muted']} !important;
            margin-bottom: 0.75rem !important;
        }}

        /* Header & sidebar toggle visibility */
        header[data-testid="stHeader"] {{
            background-color: transparent !important;
            color: {p['text']} !important;
            pointer-events: none;
        }}
        header[data-testid="stHeader"] button,
        header[data-testid="stHeader"] [data-testid="stToolbar"],
        header[data-testid="stHeader"] [data-testid="stSidebarCollapsedControl"] {{
            pointer-events: auto;
        }}
        [data-testid="stSidebarCollapsedControl"] button,
        [data-testid="stSidebarCollapseButton"] button {{
            color: {p['text']} !important;
        }}

        /* Sidebar */
        [data-testid="stSidebar"] {{
            background-color: {p['sidebar']} !important;
            border-right: 1px solid #1C2736 !important;
        }}
        [data-testid="stSidebar"] [data-testid="stSidebarCollapseButton"] button {{
            color: {p['sidebar_text']} !important;
        }}
        [data-testid="stSidebar"] * {{
            color: {p['sidebar_text']};
        }}
        [data-testid="stSidebar"] [data-testid="stSidebarContent"] {{
            padding-top: 2rem;
            padding-bottom: 1rem;
        }}
        .sb-brand {{
            padding: 0 0.25rem 0.9rem 0.25rem;
            border-bottom: 1px solid rgba(255, 255, 255, 0.10);
            margin-bottom: 0.85rem;
        }}
        .sb-title {{
            font-size: 17px;
            font-weight: 600;
            color: #FFFFFF;
            letter-spacing: -0.01em;
            line-height: 1.25;
        }}
        .sb-subtitle {{
            font-size: 12px;
            color: {p['sidebar_muted']};
            margin-top: 2px;
        }}

        /* Sidebar navigation radio */
        [data-testid="stSidebar"] [role="radiogroup"] {{
            display: flex;
            flex-direction: column;
            gap: 4px !important;
            width: 100%;
        }}
        [data-testid="stSidebar"] [role="radiogroup"] label {{
            width: 100%;
            padding: 7px 10px !important;
            border-radius: 4px !important;
            margin: 0 !important;
            cursor: pointer;
            transition: background-color 0.12s ease;
            border: 1px solid transparent;
            display: flex;
            align-items: center;
        }}
        [data-testid="stSidebar"] [role="radiogroup"] label:hover {{
            background-color: rgba(255, 255, 255, 0.08);
        }}
        [data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) {{
            background-color: {p['sidebar_active']} !important;
            border-color: rgba(255, 255, 255, 0.12);
        }}
        [data-testid="stSidebar"] [role="radiogroup"] label p,
        [data-testid="stSidebar"] [role="radiogroup"] label span,
        [data-testid="stSidebar"] [role="radiogroup"] label div {{
            font-size: 13.5px !important;
            font-weight: 500 !important;
            color: {p['sidebar_text']} !important;
            margin: 0 !important;
        }}
        [data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) p {{
            color: #FFFFFF !important;
            font-weight: 600 !important;
        }}

        /* Sidebar buttons & divider */
        [data-testid="stSidebar"] hr {{
            border-color: rgba(255, 255, 255, 0.10) !important;
            margin: 0.85rem 0 !important;
        }}
        [data-testid="stSidebar"] button {{
            background-color: rgba(255, 255, 255, 0.08) !important;
            border: 1px solid rgba(255, 255, 255, 0.18) !important;
            color: #FFFFFF !important;
            border-radius: 4px !important;
            font-size: 13px !important;
            font-weight: 500 !important;
            padding: 0.35rem 0.75rem !important;
        }}
        [data-testid="stSidebar"] button:hover {{
            background-color: rgba(255, 255, 255, 0.14) !important;
            border-color: rgba(255, 255, 255, 0.28) !important;
        }}
        .sb-footer {{
            margin-top: 1.5rem;
            padding-top: 0.75rem;
            border-top: 1px solid rgba(255, 255, 255, 0.10);
            font-size: 11.5px;
            color: {p['sidebar_muted']};
        }}
        .sb-footer-label {{
            text-transform: uppercase;
            letter-spacing: 0.05em;
            font-size: 10.5px;
            color: {p['sidebar_muted']};
            margin-bottom: 3px;
        }}
        .sb-footer-url {{
            font-family: {FONT_MONO};
            font-size: 11.5px;
            color: {p['sidebar_text']};
            word-break: break-all;
        }}

        /* Compact horizontal summary strip for Overview KPIs */
        .kpi-strip-marker + div[data-testid="stHorizontalBlock"] {{
            background-color: {p['surface']};
            border: 1px solid {p['border']};
            border-radius: 4px;
            padding: 10px 4px;
            gap: 0 !important;
            margin-bottom: 0.85rem;
        }}
        .kpi-strip-marker + div[data-testid="stHorizontalBlock"] > div[data-testid="stColumn"] {{
            padding: 2px 16px !important;
            border-right: 1px solid {p['border']};
        }}
        .kpi-strip-marker + div[data-testid="stHorizontalBlock"] > div[data-testid="stColumn"]:last-child {{
            border-right: none;
        }}
        [data-testid="stMetric"] {{
            background-color: transparent !important;
            border: none !important;
            padding: 2px 0 !important;
            box-shadow: none !important;
        }}
        [data-testid="stMetricLabel"] {{
            font-size: 12px !important;
            font-weight: 500 !important;
            color: {p['text_muted']} !important;
            margin-bottom: 2px !important;
        }}
        [data-testid="stMetricValue"] {{
            font-size: 20px !important;
            font-weight: 600 !important;
            font-family: {FONT_MONO};
            color: {p['text']} !important;
            line-height: 1.25 !important;
        }}

        /* Surface cards / panels */
        .panel-card {{
            background-color: {p['surface']};
            border: 1px solid {p['border']};
            border-radius: 4px;
            padding: 12px 14px;
            margin-bottom: 0.75rem;
        }}
        .section-label {{
            font-size: 12px;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.04em;
            color: {p['text_muted']};
            margin-bottom: 6px;
        }}

        /* Buttons */
        .stButton > button, .stDownloadButton > button, [data-testid="stFormSubmitButton"] > button {{
            border-radius: 4px !important;
            font-size: 13.5px !important;
            font-weight: 500 !important;
            padding: 0.4rem 0.9rem !important;
            min-height: 34px !important;
            box-shadow: none !important;
        }}
        button[kind="primary"], [data-testid="stFormSubmitButton"] button[kind="primary"] {{
            background-color: {p['primary']} !important;
            border: 1px solid {p['primary']} !important;
            color: #FFFFFF !important;
        }}
        button[kind="primary"]:hover, [data-testid="stFormSubmitButton"] button[kind="primary"]:hover {{
            background-color: {p['primary_hover']} !important;
            border-color: {p['primary_hover']} !important;
        }}
        button[kind="secondary"] {{
            background-color: {p['surface']} !important;
            border: 1px solid {p['border']} !important;
            color: {p['text']} !important;
        }}
        button[kind="secondary"]:hover {{
            background-color: {p['bg']} !important;
            border-color: #C4CCD4 !important;
        }}

        /* Inputs, selects, textareas, forms */
        [data-testid="stForm"] {{
            background-color: {p['surface']};
            border: 1px solid {p['border']} !important;
            border-radius: 4px !important;
            padding: 1rem 1.1rem !important;
        }}
        input, textarea, [data-baseweb="select"] > div {{
            border-radius: 4px !important;
            border-color: {p['border']} !important;
            background-color: {p['surface']} !important;
            color: {p['text']} !important;
            font-size: 13.5px !important;
        }}
        textarea {{
            font-family: {FONT_MONO} !important;
            font-size: 12.5px !important;
            line-height: 1.45 !important;
        }}
        .mono-input input {{
            font-family: {FONT_MONO} !important;
            font-size: 13px !important;
        }}

        /* Tables / DataFrames */
        [data-testid="stDataFrame"] {{
            border: 1px solid {p['border']};
            border-radius: 4px;
            background-color: {p['surface']};
        }}

        /* Subtle alerts */
        [data-testid="stAlert"] {{
            border-radius: 4px !important;
            border: 1px solid {p['border']} !important;
            padding: 0.55rem 0.85rem !important;
            font-size: 13px !important;
            box-shadow: none !important;
        }}

        /* Inline assertion rows */
        .assertion-row {{
            display: flex;
            align-items: baseline;
            gap: 10px;
            padding: 6px 10px;
            border: 1px solid {p['border']};
            border-left-width: 3px;
            border-radius: 4px;
            background-color: {p['surface']};
            margin-bottom: 5px;
            font-size: 13px;
        }}
        .assertion-pass {{
            border-left-color: {p['success']};
        }}
        .assertion-fail {{
            border-left-color: {p['failure']};
        }}
        .badge-pass {{
            font-family: {FONT_MONO};
            font-size: 11px;
            font-weight: 600;
            color: {p['success']};
            background-color: {p['success_bg']};
            padding: 1px 6px;
            border-radius: 3px;
            border: 1px solid rgba(40, 118, 75, 0.25);
        }}
        .badge-fail {{
            font-family: {FONT_MONO};
            font-size: 11px;
            font-weight: 600;
            color: {p['failure']};
            background-color: {p['failure_bg']};
            padding: 1px 6px;
            border-radius: 3px;
            border: 1px solid rgba(178, 61, 61, 0.25);
        }}
        .assertion-name {{
            font-weight: 600;
            color: {p['text']};
        }}
        .assertion-detail {{
            color: {p['text_muted']};
            font-family: {FONT_MONO};
            font-size: 12px;
        }}
        </style>""",
        unsafe_allow_html=True,
    )


def style_plotly_figure(fig, height: int = 280):
    """Apply enterprise light styling to a Plotly figure."""
    p = PALETTE
    fig.update_layout(
        height=height,
        margin=dict(l=12, r=12, t=12, b=12),
        paper_bgcolor=p["surface"],
        plot_bgcolor=p["surface"],
        font=dict(family=FONT_SANS, size=12, color=p["text"]),
        showlegend=False,
        xaxis=dict(
            showgrid=True,
            gridcolor=p["grid"],
            linecolor=p["border"],
            tickfont=dict(size=11, color=p["text_muted"]),
            title_font=dict(size=12, color=p["text_muted"]),
        ),
        yaxis=dict(
            showgrid=True,
            gridcolor=p["grid"],
            linecolor=p["border"],
            tickfont=dict(size=11, color=p["text_muted"]),
            title_font=dict(size=12, color=p["text_muted"]),
        ),
    )
    return fig
