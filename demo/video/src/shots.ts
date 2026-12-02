// Screen slots. Each entry is a file under public/shots/ (re-shot by demo/capture.ps1)
// or null → the scene shows a labelled placeholder of the same size.
// The product UI is still changing, so scenes only reference these keys.
export const SHOTS: Record<string, string | null> = {
  terminalRun: null, // terminal: python -m ledgerproof run (png or first frame of a recording)
  reportTop: "shots/report.png", // out/<run>/report.html, full-page, 1440 wide
  agentTrace: null, // report.html → "Agent & verifier" section, or a terminal crop of proposer/verifier lines
  xlsxSummary: null, // monthly_close.xlsx → Summary sheet with =SUM formula selected
  xlsxAudit: null, // monthly_close.xlsx → Evidence Audit Trail sheet
  emlDispute: null, // drafts/dispute_duplicate_TX002.eml opened in a mail client / viewer
  csvImport: null, // accounting_import.csv in an editor
  evalRun: null, // terminal: python -m ledgerproof eval
  claudeCode: null, // Claude Code session building LedgerProof (subagents / verifier / eval-first)
};
