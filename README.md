# Report Auto-Fulfillment

Robot for the [AI Visibility Audit](https://pajando.github.io/ai-visibility-audit/).
Every 20 minutes a GitHub Action reads new lead emails (Google Form → Apps Script → Gmail),
builds the personalized AI Visibility Report PDF, and emails it to the lead
automatically.

## One-time setup (2 minutes)

1. Enable 2-Step Verification on the Gmail account (if not already on).
2. Create an **App Password**: https://myaccount.google.com/apppasswords
   → app: "Mail", name: "report robot" → copy the 16-character password.
3. In this repo: **Settings → Secrets and variables → Actions → New repository secret**
   - `GMAIL_USER` = the Gmail address
   - `GMAIL_APP_PASSWORD` = the 16-character app password

Until the secrets exist, the schedule runs and exits harmlessly.

## How it works

- The scanner posts each lead to the "Ojeda Works - Website check leads" Google Form. `apps-script/lead-mailer.gs`
  (lives inside that form) emails it to the inbox with `[AOLEAD]` in the subject.
- `fulfill.py` — reads those emails, parses `report_json`, renders the PDF via
  `report_template.py`, emails it, and labels the lead `AO-Processed`.
- Leads with no scan results get `AO-Manual` and no email: a person has to run the scan.
- A failed lead turns the run red and is retried next time.
- Run logs are public: never print a lead's name, email or site.
- Leads with test addresses (example.com etc.) are skipped.
- Old-format leads without `report_json` are left for manual handling.
- Every sent report appears in the Gmail **Sent** folder for auditing.

## Local test (no email)

    pip install reportlab
    python3 fulfill.py --test sample_lead.json
