"""Supplier email (.eml) parser with amount-adjustment detection."""

from __future__ import annotations

import re
from datetime import date
from email import policy
from email.parser import BytesParser
from email.utils import parsedate_to_datetime
from pathlib import Path

from ..models import Adjustment, EmailMessage, Evidence, QuarantineItem
from .common import parse_amount

INV_RE = re.compile(r"\bINV-\d+\b", re.I)
ADJ_RE = re.compile(
    r"(?<!\w)(?:reduced\s+to|lowered\s+to|снижа\w*\s+до|снижен\w*\s+до|уменьш\w*\s+до|до|to)(?!\w)\s*"
    r"(\d[\d\s ]*(?:[.,]\d{1,2})?)\s*(KZT|USD|EUR|RUB|GBP|CNY)\b", re.I)

# The sentence must state a finished change. A refusal, a condition, a request or a maximum is left to a human.
_CHANGE_RE = re.compile(r"reduc|lower|decreas|discount|adjust|revis|chang|correct|сниж|сниз|уменьш|скид|скорректир|пересчит|"
                        r"измен|төмендет|азайт|жеңілдік", re.I)
_DOUBT_RE = re.compile(
    r"(?<!\w)(?:not|never|cannot|\w+n['’]t|if|unless|may(?!\s+\d)|might|could|would|should|propos\w+|requesting|ask(?:ing)?|"
    r"up\s+to|maximum|possib\w+|не|нет|нельзя|если|возможн\w*|может|можем|можно|могли|мог|могут|предлага\w+|просим|просит|"
    r"просьба|прошу|хот(?:им|ел\w*)|максимум|при\s+условии|скидк\w*\s+до|discounts?\s+to|егер|мүмкін|емес)(?!\w)|\?\s*$", re.I)


def doubt_about(sentence: str) -> str:
    """Why this sentence is not a clear agreement on a new amount; '' when it is."""
    m = _DOUBT_RE.search(sentence)
    if m:
        return f"the wording is not a firm agreement ({m.group(0).strip()!r})"
    return "" if _CHANGE_RE.search(sentence) else "the email does not say that the amount was changed"


def _sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+|\n+", text)
    return [re.sub(r"\s+", " ", s).strip() for s in parts if s.strip()]


def parse_emails(folder: Path, known_numbers: set[str] | None = None) -> tuple[list[EmailMessage], list[Adjustment], list[QuarantineItem]]:
    folder = Path(folder)
    known_re = None
    nums = sorted({n for n in (known_numbers or set()) if len(re.sub(r'\W', '', n)) >= 4}, key=len, reverse=True)
    if nums:
        known_re = re.compile(r'(?<![\w-])(?:' + '|'.join(re.escape(n) for n in nums) + r')(?![\w-])', re.I)
    msgs: list[EmailMessage] = []
    adjs: list[Adjustment] = []
    q: list[QuarantineItem] = []
    if not folder.is_dir():
        return msgs, adjs, q
    for p in sorted(x for x in folder.iterdir() if x.is_file() and x.suffix.lower() == ".eml"):
        rel = f"emails/{p.name}" if folder.name == "emails" else p.name
        try:
            if p.stat().st_size == 0:
                q.append(QuarantineItem(rel, "file", "empty file (0 bytes)"))
                continue
            with p.open("rb") as fh:
                m = BytesParser(policy=policy.default).parse(fh)
            body_part = m.get_body(preferencelist=("plain", "html"))
            body = body_part.get_content() if body_part is not None else ""
            sender = str(m.get("From", "") or "")
            subject = str(m.get("Subject", "") or "")
            if not sender and not subject and not body.strip():
                q.append(QuarantineItem(rel, "file", "not a parseable email (no headers or body)"))
                continue
            day: date | None = None
            try:
                if m.get("Date"):
                    day = parsedate_to_datetime(str(m["Date"])).date()
            except (TypeError, ValueError):
                day = None
            atts = [a.get_filename() or "" for a in m.iter_attachments()]
        except Exception as exc:  # noqa: BLE001
            q.append(QuarantineItem(rel, "file", f"unreadable email: {type(exc).__name__}: {exc}"[:200]))
            continue
        msgs.append(EmailMessage(rel, sender, subject, day, body, atts))

        for sent in _sentences(subject + "\n" + body):
            invs = {i.upper() for i in INV_RE.findall(sent)}
            if known_re:
                invs |= {i.upper() for i in known_re.findall(sent)}
            am = ADJ_RE.search(sent)
            if len(invs) != 1 or not am:
                continue
            try:
                new_amount = parse_amount(am.group(1))
            except ValueError:
                continue
            adjs.append(Adjustment(
                doc_number=invs.pop(), new_amount=new_amount, currency=am.group(2).upper(),
                reason=f"Amount changed by email from {sender}: {subject}",
                evidence=Evidence(rel, "body", sent), doubt=doubt_about(sent)))
    return msgs, adjs, q
