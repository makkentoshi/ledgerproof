"""Shared data model. Amounts are Decimal; outflows are negative, inflows positive."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Literal

DocKind = Literal["invoice", "receipt", "credit_note"]
MatchKind = Literal["exact", "split", "fx", "adjusted", "fuzzy", "agent"]
MatchStatus = Literal["proposed", "verified", "rejected"]
TxStatus = Literal["matched", "duplicate", "missing_document", "unmatched_income", "internal"]


@dataclass
class Evidence:
    file: str            # file name relative to the input folder
    locator: str         # "line 7", "page 1", "header Subject"
    quote: str           # short verbatim text from the source


@dataclass
class Transaction:
    id: str                      # "TX001" (stable, in statement order)
    date: date
    description: str             # merchant / counterparty text as in the statement
    amount: Decimal              # account currency; negative = money out
    currency: str                # account currency, e.g. "KZT"
    evidence: Evidence
    original_amount: Decimal | None = None   # if the bank shows the foreign amount
    original_currency: str | None = None
    status: TxStatus | None = None
    note: str = ""
    account: str = ""            # statement file this row came from (several statements per run)
    counterparty_bin: str = ""   # 12-digit BIN/IIN of the other side, when the statement names it


@dataclass
class Document:
    id: str                      # "INV-101" or file stem
    kind: DocKind
    vendor: str
    number: str
    date: date | None
    amount: Decimal              # total due as printed on the document (positive)
    currency: str
    evidence: Evidence
    file: str = ""
    direction: Literal["out", "in"] = "out"   # out = we pay (purchase), in = we get paid (sales invoice)
    counterparty: str = ""                     # for sales invoices: the customer ("Bill to")


@dataclass
class ClosingDoc:
    """An electronic invoice (ESF) or an act of completed work (AVR). Unlike an invoice for payment it proves the
    deal is closed, so it is compared with payments separately from `Document`."""
    id: str                      # "ESF ..." / "AVR ..." + registration number, unique in a run
    kind: Literal["esf", "avr"]
    amount: Decimal              # total including VAT
    currency: str
    evidence: Evidence
    number: str = ""
    reg_number: str = ""
    issued: date | None = None
    day: date | None = None      # turnover date / date the work was done
    seller: str = ""
    buyer: str = ""
    seller_bins: tuple[str, ...] = ()     # own BIN and the branch BIN
    buyer_bins: tuple[str, ...] = ()
    side_unknown: bool = False   # a register with one "counterparty" column: it is stored as both seller and buyer
    status: str = ""             # as printed in the source
    state: Literal["valid", "not_stated", "unsigned", "invalid"] = "not_stated"
    doc_type: str = ""           # ORDINARY_INVOICE | FIXED_INVOICE | ADDITIONAL_INVOICE
    related: tuple[str, str] = ("", "")   # (registration number, number) of the invoice this one corrects
    direction: Literal["out", "in"] = "out"   # set when linked: out = we bought, in = we sold

    @property
    def vendor(self) -> str:
        return self.seller

    @property
    def counterparty(self) -> str:
        return self.buyer if self.direction == "in" else self.seller


@dataclass
class Coverage:
    """Payments to (or from) one counterparty against the closing documents of that counterparty."""
    counterparty: str
    bin: str
    direction: Literal["out", "in"]
    tx_ids: list[str]
    doc_ids: list[str]
    state: Literal["closed", "covered", "partial", "missing", "unsigned", "receipt", "foreign", "unpaid"]
    paid: Decimal
    documented: Decimal
    currency: str
    note: str = ""


@dataclass
class Adjustment:
    """An amount change agreed in email, e.g. a discount on an invoice."""
    doc_number: str
    new_amount: Decimal
    currency: str
    reason: str
    evidence: Evidence
    doubt: str = ""                 # why the wording is not a clear agreement; then a human decides


@dataclass
class EmailMessage:
    file: str
    sender: str
    subject: str
    date: date | None
    body: str
    attachments: list[str] = field(default_factory=list)


@dataclass
class QuarantineItem:
    file: str
    locator: str
    reason: str
    raw: str = ""
    amount: Decimal | None = None   # signed amount of an unreadable statement row, when the parser could read it


@dataclass
class Match:
    tx_ids: list[str]
    doc_ids: list[str]
    kind: MatchKind
    explanation: str
    evidence: list[Evidence]
    status: MatchStatus = "proposed"
    verifier_reason: str = ""
    fx_rate: Decimal | None = None
    difference: Decimal = Decimal("0")   # account-currency difference explained by fees/spread


@dataclass
class Issue:
    kind: Literal["duplicate_charge", "missing_document", "unmatched_income", "unpaid_document", "verifier_rejected",
                  "quarantine", "amount_mismatch", "duplicate_document", "partial_payment", "no_closing_document"]
    tx_ids: list[str]
    doc_ids: list[str]
    message: str
    evidence: list[Evidence] = field(default_factory=list)
    amount: Decimal = Decimal("0")


@dataclass
class Statement:
    file: str
    account_currency: str
    opening_balance: Decimal | None
    closing_balance: Decimal | None
    transactions: list[Transaction]
    bank: str = ""                          # "Kaspi", "Halyk", ... inferred from the file name/header
    balance_diff: Decimal | None = None     # per-account invariant, set by the engine
    balance_state: str = ""                 # verified | explained | not_checkable | fail (per account)
    owner_bin: str = ""                     # BIN/IIN of the account owner, when the file names it


@dataclass
class Inputs:
    # One statement: that statement. Several statements (multi-account run): a merged read-only view
    # holding every transaction (balances summed only when all accounts share a currency, else None).
    statement: Statement | None
    documents: list[Document]
    emails: list[EmailMessage]
    adjustments: list[Adjustment]
    fx_rates: dict[tuple[date, str], Decimal]    # (date, "USD") -> KZT per 1 unit
    quarantine: list[QuarantineItem]
    statements: list[Statement] = field(default_factory=list)   # every bank statement, per account
    closing_docs: list[ClosingDoc] = field(default_factory=list)   # ESF and AVR; empty = this check is off


@dataclass
class CloseResult:
    inputs: Inputs
    matches: list[Match]
    issues: list[Issue]
    balance_diff: Decimal
    invariant_ok: bool
    mode: Literal["live", "offline"]
    agent_log: list[dict] = field(default_factory=list)   # tool-call style trace for the UI/demo
    balance_state: str = "verified"   # verified | explained (gap = quarantined rows) | not_checkable | fail
    # token economics + oversight counters: total_txs, deterministic_txs, agent_txs, deterministic_pct,
    # llm_calls, tokens_in, tokens_out, verifier_accepts, verifier_rejects, python_vetoes
    usage: dict = field(default_factory=dict)
    coverage: list[Coverage] = field(default_factory=list)   # payments vs ESF / AVR, only when the folder has them
