"""Smoke tests for the Streamlit UI (offline, no network)."""

from pathlib import Path

import pytest

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest  # noqa: E402

APP = str(Path(__file__).resolve().parents[1] / "app.py")


def _texts(at):
    return " ".join(str(m.value) for m in at.markdown)


def _fresh():
    at = AppTest.from_file(APP, default_timeout=90)
    at.run()
    assert not at.exception
    return at


def test_sample_offline_run_shows_balance_card():
    at = _fresh()
    at.checkbox(key="force_offline").check().run()
    at.button(key="btn_sample").click().run()
    assert at.text_input(key="folder").value.endswith("november_close")
    at.button(key="btn_run").click().run()
    assert not at.exception
    assert not at.error
    text = _texts(at)
    assert "explained by quarantined lines" in text or "Balance reconciles" in text
    assert "OFFLINE" in text
    assert "Agent Verification Trace" in text and "Raw evidence" in text
    assert "Quarantined input" in text  # quarantine is surfaced at the top, not hidden
    assert "Deterministic vs LLM split" in text and "routed to human review" in text
    assert "Needs attention" in " ".join(t.label for t in at.tabs)


def test_missing_csv_gives_friendly_error():
    at = _fresh()
    at.text_input(key="folder").set_value(str(Path(APP).parent / "tests")).run()
    at.button(key="btn_run").click().run()
    assert not at.exception
    assert at.error and "statement" in at.error[0].value


def test_kazakh_language_switch():
    at = _fresh()
    at.radio(key="lang").set_value("kk").run()
    assert not at.exception
    assert at.button(key="btn_run").label == "Айды жабу"


def test_english_is_default_and_russian_switch():
    at = _fresh()
    assert at.radio(key="lang").value == "en"
    assert at.button(key="btn_run").label == "Close the month"
    at.radio(key="lang").set_value("ru").run()
    assert not at.exception
    assert at.button(key="btn_run").label == "Закрыть месяц"
