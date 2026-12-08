"""
Utility functions and styling for the dashboard.
"""

DASHBOARD_CSS = """
.gradio-container {
    max-width: 1400px !important;
    margin: auto;
}
.portfolio-header {
    text-align: center;
    padding: 10px;
}
.metric-card {
    border-radius: 8px;
    padding: 15px;
    text-align: center;
}
"""

DARK_MODE_JS = """
() => {
    document.body.classList.add('dark');
    document.querySelector('gradio-app').style.backgroundColor = '#1a1a2e';
}
"""


def format_currency(value: float) -> str:
    """Format a number as currency."""
    if value >= 0:
        return f"${value:,.2f}"
    return f"-${abs(value):,.2f}"


def format_pnl(value: float) -> str:
    """Format P&L with color indicator."""
    if value > 0:
        return f"+${value:,.2f}"
    elif value < 0:
        return f"-${abs(value):,.2f}"
    return "$0.00"


def format_pct(value: float) -> str:
    """Format a percentage."""
    return f"{value:+.2f}%"


def truncate(text: str, length: int = 100) -> str:
    """Truncate text to a maximum length."""
    if len(text) <= length:
        return text
    return text[:length - 3] + "..."
