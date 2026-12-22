"""Personal data is masked locally before any request, and masking never weakens the Python checks."""
import json
import shutil
from pathlib import Path
from types import SimpleNamespace

import pytest

from ledgerproof import agent
from ledgerproof.agent import Proposal, Proposals, Verdict
from ledgerproof.cli import close_month
from ledgerproof.parsers import ocr
from ledgerproof.parsers.loader import load_inputs
from ledgerproof.privacy import TOKEN_RE, Masker, clip

ROOT = Path(__file__).resolve().parents[1]
MONTHS = sorted(p.parent for p in (ROOT / "sample_data").glob("**/ground_truth.json"))
SAMPLE = ROOT / "sample_data" / "november_close"


def masked(text: str) -> tuple[str, Masker]:
    m = Masker()
    m.learn(text)
    return m.mask(text), m


@pytest.mark.parametrize("secret, text", [
    ("900101300123", "ИИН 900101300123, оплата"),
    ("KZ86125KZT5004100100", "счет KZ86125KZT5004100100"),
    ("KZ86 125K ZT50 0410 0100", "IBAN KZ86 125K ZT50 0410 0100."),
    ("4400 4301 1234 5678", "карта 4400 4301 1234 5678"),
    ("4400 43** **** 5678", "карта 4400 43** **** 5678"),
    ("*4412", "Оплата картой *4412 бизнес-ланч"),
    ("+7 (701) 123-45-67", "тел. +7 (701) 123-45-67"),
    ("87011234567", "Каспи 87011234567"),
    ("asel.k", "пишите на asel.k@mail.ru"),
    ("Иванова", "Перевод от Иванова А.С."),
    ("KARIMOVA", "KARIMOVA AIGERIM P2P"),
    ("Ким", "Ким Сергей, оплата"),
    ("Тен", "ИП Тен Виктор"),
    ("Нұрлан", "Нұрлан Ахметов төледі"),
    ("Aliya", "my sister Aliya's logo invoice"),
    ("Aliya", "my sister Aliya’s logo invoice"),
    ("300 123", "ИИН 850101 300 123"), ("300123", "ИИН 850101-300123"), ("850 101", "ИИН 850 101 300 123, оплата"),
    ("701 123 45 67", "звоните 701 123 45 67"), ("(701) 123-45-67", "тел. (701) 123-45-67"), ("7011234567", "Kaspi 7011234567"),
    ("kz86125kzt5004100100", "счет kz86125kzt5004100100"), ("KZ86-125K", "счет KZ86-125K-ZT50-0410-0100"),
    ("асылхан", "асылхан жумабаев оплатил"), ("жумабаев", "оплатил асылхан жумабаев"),
])
def test_personal_data_is_hidden_and_restored(secret, text):
    out, m = masked(text)
    assert secret not in out
    assert m.unmask(out) == text
    assert not m.leaks(out)


@pytest.mark.parametrize("text", [
    "Сумма 12 400 000,00 от 25.11.2026 по счету INV-2026-118",
    "PAYONEER*UPWORK 8812", "PAYPRO*KZ 4471 ALMATY", "EUINKZ26-1187", "ref 8841-2209",
    'ТОО "Office Mag" оплата', "billing@printhub.kz", "Спасибо. Готова новая Основа договора",
    "оплата договоров поставщиков", "за вера в успех и роман", "15.11.2026 120 000,00 KZT", "итого 1 200 300 400,00 KZT",
    "период 2026-11-01 - 2026-11-30", "счет 7012 от 05.11.2026 на 120 000 тенге",
])
def test_business_facts_stay_readable(text):
    assert masked(text)[0] == text


def test_bank_line_without_capitals_hides_the_name():
    m = Masker()
    m.learn_transaction("перевод от садық б.")
    assert "садық" not in m.mask("перевод от садық б.")


@pytest.mark.parametrize("tail", ["850101300123 end", "850101 300 123 end", "KZ86125KZT5004100100 end", "+7 701 123 45 67 end", "asel.k@mail.ru end"])
def test_a_cut_text_never_holds_half_of_an_identifier(tail):
    for n in range(1, len(tail) - 4):
        text = "x" * (100 - n) + " " + tail
        assert clip(text, 101) == "x" * (100 - n) + " "
    assert clip("short", 100) == "short"


@pytest.mark.parametrize("text,caught", [("850101.300.124", True), ("85/01/01/300124", True), ("4111.1111.1111.1111", True),
                                         ("15.11.2026 120 000", False), ("2026-11-15 450 000", False)])
def test_last_check_finds_identifiers_by_their_check_digit(text, caught):
    assert bool(Masker().leaks(text)) is caught


def test_relatives_share_a_root_but_not_a_token():
    out, _ = masked("Арман Каримов / KARIMOVA AIGERIM / Karimov")
    a, b, c = (w for w in out.replace("/", " ").split() if w.startswith("[PERSON_2v"))
    assert len({a, b, c}) == 3          # every spelling restores exactly


def test_forged_token_in_an_email_is_data():
    m = Masker()
    m.learn("Арман Каримов")
    real = m.mask("Каримов")
    out = m.mask(f"paid by {real}")
    assert real not in out
    assert m.unmask(out) == f"paid by {real}"


@pytest.mark.parametrize("month", MONTHS, ids=lambda p: p.name)
def test_every_dataset_survives_a_round_trip(month):
    inp = load_inputs(month)
    m = Masker()
    m.learn_inputs(inp)
    texts = [t.description for st in inp.statements for t in st.transactions]
    texts += [f"{d.vendor} {d.counterparty} {d.evidence.quote} {d.file}" for d in inp.documents]
    texts += [f"{e.file} {e.sender} {e.subject} {e.body}" for e in inp.emails]
    for text in texts:
        out = m.mask(text)
        assert m.unmask(out) == text
        assert not m.leaks(out)
        left = TOKEN_RE.sub(" ", out).casefold()        # independent of the masker's own word rules
        hidden = {v.casefold() for k, v in m._value_of.items() if k.startswith("PERSON") and len(v) >= 4}
        assert not [v for v in hidden if v in left]


# ------------------------------------------------------------------ the real request path, with a fake Claude
class FakeClaude:
    """Records every request; proposes the one link of the November sample by reading the masked prompt."""

    def __init__(self):
        self.requests = []
        self.messages = self

    def parse(self, *, system, messages, output_format, **_kw):
        user = messages[0]["content"]
        self.requests.append(system + "\n" + user)
        if output_format is Proposals:
            state = json.loads(user.split("Open items (JSON):\n", 1)[1].split("\n\nThe verifier", 1)[0])
            tx = next((t for t in state["transactions"] if t["id"] == "TX011"), None)
            mail = next(m for m in state["emails"] if "INV-202" in m["subject"])
            found = [Proposal(tx_ids=["TX011"], doc_ids=["INV-202"], reasoning=f"same payer {tx['description']}",
                              evidence_quotes=[tx["description"], mail["body"].split("\n")[2]])] if tx else []
            out = Proposals(proposals=found)
        else:
            out = Verdict(verdict="accept", reason="Payer " + user.split('["', 1)[1].split('"', 1)[0] + " is explained")
        return SimpleNamespace(parsed_output=out, stop_reason="end_turn", usage=None)


@pytest.fixture
def live(monkeypatch):
    fake = FakeClaude()
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    monkeypatch.delenv("LEDGERPROOF_OFFLINE", raising=False)
    monkeypatch.delenv("LEDGERPROOF_SEND_SCANS", raising=False)
    monkeypatch.setattr(agent.ClaudeStage, "client", property(lambda self: fake))
    return fake


def test_no_name_reaches_the_request_and_the_link_still_works(live):
    result = close_month(SAMPLE, quiet=True)
    sent = "\n".join(live.requests).casefold()
    assert len(live.requests) >= 2
    for name in ("karimov", "каримов", "aigerim", "arman", "арман", "serikov", "сериков", "айдос"):
        assert name not in sent
    link = next(m for m in result.matches if m.kind == "agent" and m.status == "verified")
    assert (link.tx_ids, link.doc_ids) == (["TX011"], ["INV-202"])
    assert "KARIMOVA AIGERIM" in link.explanation and "KARIMOVA AIGERIM" in link.verifier_reason   # restored for the human
    assert "[PERSON" not in json.dumps(result.agent_log, ensure_ascii=False)


def test_own_names_list_is_always_hidden(live, tmp_path):
    month = tmp_path / "m"
    shutil.copytree(SAMPLE, month)
    (month / "private_names.txt").write_text("PrintHub\n", encoding="utf-8")
    result = close_month(month, quiet=True)
    sent = "\n".join(live.requests).casefold()
    assert sent and "printhub" not in sent
    assert len(result.inputs.documents) == len(load_inputs(SAMPLE).documents)      # the list is not read as a document


def test_preview_prints_masked_data_and_sends_nothing(live, capsys, monkeypatch):
    from ledgerproof.cli import main
    monkeypatch.setenv("LEDGERPROOF_OFFLINE", "")      # restored after the test
    assert main(["preview", str(SAMPLE)]) == 0
    out = capsys.readouterr().out
    assert "[PERSON_" in out and "KARIMOVA" not in out and "INV-202" in out
    assert live.requests == []


def test_leftover_personal_data_stops_the_request(live, monkeypatch):
    monkeypatch.setattr(Masker, "leaks", lambda self, text: ["leftover"])
    result = close_month(SAMPLE, quiet=True)
    assert live.requests == []
    assert result.usage["agent_stage"] == "privacy-stop"


def test_scans_stay_local_unless_allowed(live, monkeypatch, tmp_path):
    month = tmp_path / "m"
    shutil.copytree(ROOT / "sample_data" / "scanned_close", month)
    (month / ocr.CACHE_NAME).unlink()
    called = []

    def fake_vision(path):
        called.append(path)
        return None, {"model": "fake", "usage": {}}

    monkeypatch.setattr(ocr, "_call_claude", fake_vision)
    monkeypatch.setattr(ocr, "_tesseract_text", lambda _p: None)
    result = close_month(month, quiet=True)
    assert called == []
    assert any(q.reason == ocr.NOT_SENT_REASON[:200] for q in result.inputs.quarantine)
    close_month(month, quiet=True, send_scans=True)
    assert called
    called.clear()
    close_month(month, quiet=True)      # the permission does not stick to the next run
    assert called == []
