// Every figure here is copied from a real run of LedgerProof on sample_data/november_close
// (out/demo_video: monthly_close.xlsx, accounting_import.csv, drafts/, eval output).
import agentTrace from "./agent-trace.json";

export const FILES = {
  bank: { name: "bank_statement_nov2026.csv", note: "cp1251 · ; separated · 2 450 000,00" },
  invoices: [
    "INV-101.pdf",
    "INV-102.pdf",
    "INV-104.pdf",
    "INV-201.pdf",
    "INV-202.pdf",
    "INV-203.pdf",
    "INV-204.pdf",
    "aws_invoice_EUINKZ26-1187.pdf",
    "figma_receipt_FG-8812.pdf",
    "google_workspace_GW-20261120.pdf",
    "komus_KM-3391.pdf",
    "technodom_TD-55120.pdf",
  ],
  broken: "corrupted_scan.pdf",
  emails: ["acme_payment.eml", "aws_billing.eml", "karimov_payment.eml", "newsletter.eml", "printhub_invoices.eml", "serikov_discount.eml"],
  badRow: "2026-13-45;СБОЙ ЭКСПОРТА БАНКА;-5 000,00;KZT;;",
};

export const RUN_LINES: { t: "cmd" | "info" | "ok" | "bad" | "sum"; s: string }[] = [
  { t: "cmd", s: "python -m ledgerproof run sample_data/november_close" },
  { t: "info", s: "Прочитано: 15 операций, 12 документов, 6 писем, в карантине 2" },
  { t: "bad", s: "Карантин: bank_statement_nov2026.csv line 10 — invalid date '2026-13-45'" },
  { t: "bad", s: "Карантин: invoices/corrupted_scan.pdf — empty file (0 bytes)" },
  { t: "info", s: "Корректировка из письма: INV-104 400000.00 -> 350000 KZT (emails/serikov_discount.eml)" },
  { t: "ok", s: "TX001 ↔ INV-201 (exact): 450000.00 KZT vs paid 450000.00 KZT" },
  { t: "ok", s: "TX002 ↔ FG-8812 (fx): bank shows 45.00 USD, documents total 45.00 USD" },
  { t: "ok", s: "TX005 ↔ EUINKZ26-1187 (fx): bank shows 60.00 USD, documents total 60.00 USD" },
  { t: "bad", s: "TX003 — двойное списание (повтор TX002)" },
  { t: "ok", s: "TX004 ↔ INV-101 + INV-102 (split): 1450000.00 KZT vs paid 1450000.00 KZT" },
  { t: "info", s: "[OFFLINE / CACHED TRACE] Воспроизводим проверенную трассу Claude." },
  { t: "ok", s: "[verifier] Принято TX011 ↔ INV-202" },
  { t: "ok", s: "[verifier] Принято TX015 ↔ INV-204" },
];

export type EngineMatch = {
  tx: string;
  bank: string;
  amount: string;
  doc: string;
  kind: string;
  math: string;
  note?: string;
  flag?: boolean;
};

export const ENGINE: EngineMatch[] = [
  { tx: "TX001", bank: "ТОО \"Alma Retail\" оплата по счету INV-201", amount: "+450 000.00", doc: "INV-201", kind: "exact", math: "450 000.00 = 450 000.00 KZT" },
  { tx: "TX005", bank: "AWS EMEA aws.amazon.com", amount: "−30 722.40", doc: "EUINKZ26-1187", kind: "fx", math: "60.00 USD × 512.04 = 30 722.40 KZT" },
  { tx: "TX004", bank: "ТОО \"PrintHub\" оплата по счетам", amount: "−1 450 000.00", doc: "INV-101 + INV-102", kind: "split", math: "1 450 000.00 = 900 000.00 + 550 000.00" },
  { tx: "TX006", bank: "ИП Сериков А. оплата дизайн-работ", amount: "−350 000.00", doc: "INV-104", kind: "adjusted", math: "400 000.00 → 350 000.00", note: "serikov_discount.eml: «сумма по счету INV-104 снижена до 350 000 KZT»" },
  { tx: "TX003", bank: "FIGMA INC SAN FRANCISCO", amount: "−22 950.00", doc: "= TX002", kind: "duplicate", math: "same day · same merchant · same amount", flag: true },
];

export const TRAP = { doc: "KM-3391 · Komus Office · 118 500.00", tx: "TX013 · ТОО \"Office Mag\" · −120 000.00" };

export type AgentStep = {
  tx: string;
  bank: string;
  doc: string;
  docLabel: string;
  reasoning: string;
  verdict: "accept" | "reject";
  reason: string;
};
export const REFUSAL = {
  removed: "emails/karimov_payment.eml",
  line: "[OFFLINE] Нет ключа API и нет сохранённой трассы для этих данных — остаток оставлен на ручную проверку",
};

export const AGENT: { mode: string; steps: AgentStep[] } = agentTrace as any;

export const INVARIANT = {
  opening: "2 450 000.00",
  sum: "−1 150 488.00",
  closing: "1 294 512.00",
  diff: "5 000.00",
  explained: "= quarantined line 10 · 2026-13-45;СБОЙ ЭКСПОРТА БАНКА;-5 000,00",
};

export const EVAL_ROWS: { k: string; v: string; pass: boolean }[] = [
  { k: "balance_invariant", v: "PASS (explained, diff 5000.00)", pass: true },
  { k: "tx_status_accuracy", v: "15/15", pass: true },
  { k: "match_precision", v: "100%", pass: true },
  { k: "match_recall", v: "100% (10/10)", pass: true },
  { k: "duplicate_charge_caught", v: "PASS", pass: true },
  { k: "trap_KM-3391_not_matched", v: "PASS", pass: true },
  { k: "dirty_input_quarantined", v: "PASS", pass: true },
  { k: "dirty_input_edge_cases", v: "PASS (5 files, 0 crashes)", pass: true },
];

export const CSV_LINES = [
  "date;tx_id;document;counterparty;description;debit;credit;currency;status",
  "2026-11-02;TX001;INV-201;Studio Nomad;ТОО \"Alma Retail\" оплата по счету INV-201;450000.00;;KZT;matched",
  "2026-11-03;TX002;FG-8812;Figma, Inc.;FIGMA INC SAN FRANCISCO;;22950.00;KZT;matched",
  "2026-11-05;TX004;INV-101,INV-102;TOO PrintHub;ТОО \"PrintHub\" оплата по счетам;;1450000.00;KZT;matched",
  "2026-11-10;TX006;INV-104;IP Serikov A.;ИП Сериков А. оплата дизайн-работ;;350000.00;KZT;matched",
  "2026-11-12;TX007;TD-55120;Technodom;KASPI* TECHNODOM;;120000.00;KZT;matched",
  "2026-11-20;TX010;GW-20261120;Google Workspace;GOOGLE *WORKSPACE;;3090.60;KZT;matched",
];
