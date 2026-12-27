#!/usr/bin/env python3
"""Auto-fulfillment robot for the AI Visibility Audit.

Every run: read unhandled lead emails from Gmail (IMAP), build the
personalized report PDF from the embedded report_json, email it to the lead
from the same Gmail account (SMTP), and label the lead email.

Leads arrive two ways:
  - Google Form "AO Audit leads" -> its Apps Script emails this inbox, from this inbox,
    with [AOLEAD] in the subject (since 2026-12-27).
  - FormSubmit emails (the old way; still read so a late one isn't lost).

This repo and its run logs are PUBLIC: never print a lead's name, email or site.

Runs on a GitHub Actions cron. Exits cleanly (0) when GMAIL_USER /
GMAIL_APP_PASSWORD secrets are not configured, so the schedule is harmless
until they're added.

Local test (no email involved):  python3 fulfill.py --test sample_lead.json
"""
import os, re, sys, json, html, imaplib, smtplib, subprocess, tempfile, email
from email.message import EmailMessage
from email.header import decode_header, make_header
from email.utils import parseaddr
from datetime import date

IMAP_HOST, SMTP_HOST = "imap.gmail.com", "smtp.gmail.com"
LEAD_TAG = "[AOLEAD]"
SKIP_DOMAINS = ("example.com", "example.org", "test.com")
DONE_LABEL = "AO-Processed"   # applied after a report is sent (or a lead is intentionally skipped)
HOLD_LABEL = "AO-Manual"      # applied to leads that need a human (relay outage, old-format)

def mark(box, num, label):
    """Apply a Gmail label so this lead is never reprocessed — dedup that survives the human
    reading the notification email (the old UNSEEN approach lost leads that were read first)."""
    box.store(num, "+X-GM-LABELS", f'"{label}"')

VERDICTS = {
    "Agent-ready": "You're in good shape. Machines can read your site well. Re-check every few months; this changes fast.",
    "Visible, with gaps": "Machines can read most of your site. The fixes in this report close the gaps.",
    "Half-readable": "Machines can read parts of your site, but key details are hard for them to find. The fixes in this report show what's in the way.",
    "Hard for machines to read": "Google and AI have trouble reading your site right now. The fixes in this report are what's in the way.",
}
# old grade names from scans before 2026-10-20 map to the new honest wording
VERDICTS["Half-invisible"] = VERDICTS["Half-readable"]
VERDICTS["Invisible to AI"] = VERDICTS["Hard for machines to read"]
ALL_ENGINES = ["ChatGPT / OpenAI", "Claude / Anthropic", "Gemini / Google AI",
               "Perplexity", "Meta AI", "Apple Intelligence / Siri", "Amazon Alexa+",
               "DuckDuckGo AI", "Model training (Common Crawl)", "ByteDance / Doubao"]


def _name_matches(business, returned):
    """Guard against Places fuzzy-matching a different business (e.g. 'Vinos Unidos Napa'
    once returned a 'Vino\'s' in Arkansas). Require real word overlap before trusting."""
    if not business or not returned:
        return False
    import re
    stop = {"the","and","of","a","inc","llc","co","company","winery","vineyards","vineyard","wines","wine","restaurant","cafe","bar"}
    def words(x): return {w for w in re.findall(r"[a-z0-9]+", x.lower()) if len(w) > 2 and w not in stop}
    b, r = words(business), words(returned)
    if not b: return False
    return len(b & r) >= max(1, len(b) // 2)  # at least half the distinctive words must match


def fetch_reputation(business, site, locality=""):
    """Lead-triggered Google rating pull via our worker's /places endpoint.
    Sends a PRECISE query (business + locality) and verifies the returned name
    actually matches before trusting it — Places fuzzy-matches, so a loose query
    can return a stranger. Any error, mismatch, or non-JSON = silently skipped."""
    try:
        import urllib.request, urllib.parse, json as _json
        query = f"{business} {locality}".strip() if business else site
        q = urllib.parse.quote(query)
        req = urllib.request.Request(
            f"https://ao-relay.aojedamedia.workers.dev/places?q={q}",
            headers={"Origin": "https://aoaudit.com",
                     "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126 Safari/537.36"})
        with urllib.request.urlopen(req, timeout=10) as r:
            j = _json.loads(r.read().decode())
        if j.get("rating") and _name_matches(business, j.get("name", "")):
            return j
    except Exception:
        pass
    return None


def build_client(data):
    """Transform the site's report_json into the template's CLIENT dict."""
    score = int(data["score"])
    grade = data.get("grade", "Half-readable")
    fixes = []
    for fx in data.get("fixes", [])[:5]:
        text = fx["f"]
        parts = text.split(". ", 1)
        why = parts[0].rstrip(".") + "."
        how = parts[1] if len(parts) > 1 else text
        impact = 5 if fx.get("w", 5) >= 6 else 4
        fixes.append((fx["t"], why, how, impact, 2))
    fix_titles = [f[0] for f in fixes]
    findings = []
    for label, status, detail in data.get("findings", []):
        passed = status == "pass"
        det = detail if passed or status == "fail" else "Needs a manual check: " + detail
        ref = ""
        if not passed and label in fix_titles:
            ref = f"Fix #{fix_titles.index(label)+1}"
        elif not passed:
            ref = "Playbook"
        findings.append((label, passed, det, ref))
    blocked = set(data.get("blocked", []))
    return {
        "site": data["site"],
        "business": data.get("business") or data["site"],
        "contact": data.get("name") or "there",
        "date": date.today().strftime("%B %-d, %Y"),
        "score": score,
        "grade": grade,
        "verdict": VERDICTS.get(grade, VERDICTS["Half-readable"]),
        "pillars": data["pillars"],
        "engines": {e: (e not in blocked) for e in ALL_ENGINES},
        "findings": findings,
        "self_reported": data.get("self_reported", []),
        "_reputation": None,
        "fixes": fixes,
        "projected": max(86, min(95, score + 30)) if score < 86 else min(97, score + 4),
    }


def generate_pdf(client):
    here = os.path.dirname(os.path.abspath(__file__))
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(client, f)
        cfg = f.name
    out = os.path.join(tempfile.mkdtemp(prefix="fulfill-"),
                       f"AO-Report-{client['site'].replace('/','')}.pdf")
    subprocess.run([sys.executable, os.path.join(here, "report_template.py"), cfg, out],
                   check=True, stdout=subprocess.DEVNULL)
    if not os.path.exists(out):
        raise RuntimeError(f"report not produced at {out}")
    return out


def send_report(user, pw, lead_email, client, pdf_path):
    first = (client["contact"] or "there").split()[0]
    biz = client["business"]
    msg = EmailMessage()
    msg["From"] = f"Alejandro Ojeda — Be the Answer <{user}>"
    msg["To"] = lead_email
    msg["Subject"] = f"Your AO Report — {biz} ({client['score']}/100)"
    msg["Bcc"] = user  # silent copy to Alejandro — identical email + PDF land in his inbox for every report sent
    msg.set_content(f"""Hi {first},

Your full AO Report for {biz} is attached — your AO Score breakdown — every finding from
your scan explained, and your prioritized fix list.

Two ways to get it all done:

1) DO IT YOURSELF — "Be the Answer: The AI-Search Authority Playbook" ($39)
   walks you through every fix step by step, with copy-paste templates.
   Get it here: https://aoaudit.gumroad.com/l/playbook

2) DONE FOR YOU — The Answer ($497): I implement everything in your report
   — schema, profiles, FAQ page, prices — done right, or it's free.
   Typical turnaround: about two weeks. Reply "ANSWER" to claim a spot.

Questions about anything in the report? Just hit reply — a human reads this.

Alejandro
Be the Answer — aoaudit.com
https://aoaudit.com/""")
    with open(pdf_path, "rb") as f:
        msg.add_attachment(f.read(), maintype="application", subtype="pdf",
                           filename=f"AO-Report-{biz.replace(' ','-')}.pdf")
    with smtplib.SMTP_SSL(SMTP_HOST, 465) as s:
        s.login(user, pw)
        s.send_message(msg)


def is_lead(raw_email, user):
    """Only real lead notifications count, never a reply or forward that quotes one."""
    m = email.message_from_bytes(raw_email)
    sender = parseaddr(m.get("From", ""))[1].lower()
    subject = str(make_header(decode_header(m.get("Subject", ""))))
    if sender.endswith("@formsubmit.co"):
        return True
    return sender == user.strip().lower() and subject.startswith("AO Audit lead") and LEAD_TAG in subject


def extract_report_json(raw_email):
    m = email.message_from_bytes(raw_email)
    bodies = []
    for part in m.walk():
        if part.get_content_type() in ("text/html", "text/plain"):
            try:
                bodies.append(part.get_payload(decode=True).decode(
                    part.get_content_charset() or "utf-8", "replace"))
            except Exception:
                pass
    for body in bodies:
        hit = re.search(r"report_json.*?(\{.*)", body, re.S)
        if not hit:
            continue
        # try the text as it is, then with HTML entities undone (HTML bodies)
        # mail servers wrap long lines, which puts raw line breaks inside the JSON text; undo that first
        text = re.sub(r"\s*\r?\n\s*", " ", hit.group(1))
        for blob in (text, html.unescape(text)):
            try:
                data = json.JSONDecoder().raw_decode(blob)[0]
            except json.JSONDecodeError:
                continue
            if isinstance(data, dict) and "site" in data:
                return data
    return None


def main():
    if len(sys.argv) == 3 and sys.argv[1] == "--test":
        data = json.load(open(sys.argv[2]))
        client = build_client(data)
        rep = fetch_reputation(client.get("business"), client.get("site"), client.get("locality", ""))
        if rep:
            client["reputation"] = {"rating": rep["rating"], "count": rep["count"], "source": "Google"}
        pdf = generate_pdf(client)
        print("TEST OK — generated:", pdf)
        return

    user, pw = os.environ.get("GMAIL_USER"), os.environ.get("GMAIL_APP_PASSWORD")
    if not user or not pw:
        print("Secrets not configured yet — nothing to do.")
        return

    box = imaplib.IMAP4_SSL(IMAP_HOST)
    box.login(user, pw)
    box.select('"[Gmail]/All Mail"')
    # Label-based dedup (not UNSEEN): find lead emails NOT yet handled, whether or not a human
    # has opened them. Fixes the silent lead loss where reading the notification marked it Seen
    # and the robot skipped it forever.
    # no quotes inside the query: Gmail's IMAP search rejects nested quotes
    raw = f'{{from:formsubmit.co subject:AOLEAD}} -label:{DONE_LABEL} -label:{HOLD_LABEL}'
    ok, ids = box.search(None, 'X-GM-RAW', f'"{raw}"')
    ids = ids[0].split() if ok == "OK" else []
    print(f"{len(ids)} new lead(s)")
    failed = 0
    for num in ids:
        # belt-and-suspenders: recheck labels per message in case the search filter drifts
        okl, lab = box.fetch(num, "(X-GM-LABELS)")
        labstr = lab[0].decode("utf-8", "replace") if okl == "OK" and lab and lab[0] else ""
        if DONE_LABEL in labstr or HOLD_LABEL in labstr:
            continue
        ok, parts = box.fetch(num, "(RFC822)")
        if ok != "OK":
            continue
        if not is_lead(parts[0][1], user):
            continue
        data = extract_report_json(parts[0][1])
        if not data:
            print(f"  lead {num.decode()}: no report_json (old-format lead) — flagged {HOLD_LABEL} for manual handling")
            mark(box, num, HOLD_LABEL)
            continue
        if not data.get("findings"):
            # nothing was checked, so any score here is false (an Aug 2026 lead got 0/100 and crashed the report)
            print(f"  lead {num.decode()}: no scan results — flagged {HOLD_LABEL} for a manual scan")
            mark(box, num, HOLD_LABEL)
            continue
        if data.get("scan_status") in ("site_unreachable", "relay_outage") or data.get("score") in (None, "", "not scored"):
            # scanner couldn't open the site: no real score exists. Never email a 0/100 report.
            print(f"  lead {num.decode()}: scanner couldn't open the site — flagged {HOLD_LABEL} for a manual scan")
            mark(box, num, HOLD_LABEL)
            continue
        if data.get("relay_outage"):
            # scan ran during a relay outage — automated findings are missing and the site
            # promised "we'll run your full scan ourselves". Flag for the human, don't auto-send.
            print(f"  lead {num.decode()}: RELAY OUTAGE during their scan — flagged {HOLD_LABEL} for a manual full scan")
            mark(box, num, HOLD_LABEL)
            continue
        lead_email = (data.get("email") or "").strip()
        if not lead_email:
            # email lives in its own field; fall back to parsing the table
            body = parts[0][1].decode("utf-8", "replace")
            m = re.search(r"email</td>\s*<td[^>]*>.*?([\w.+-]+@[\w.-]+\.\w+)", body, re.S | re.I)
            lead_email = m.group(1) if m else ""
        if not lead_email or lead_email.split("@")[-1].lower() in SKIP_DOMAINS:
            print(f"  lead {num.decode()}: no usable email — marked {DONE_LABEL}")
            mark(box, num, DONE_LABEL)
            continue
        try:
            client = build_client(data)
            rep = fetch_reputation(client.get("business"), client.get("site"), client.get("locality", ""))
            if rep:
                client["findings"].append((
                    "Google rating (live pull, report day)", True,
                    f"{rep['rating']}\u2605 \u00b7 {rep['count']} reviews on Google (official Places data, pulled the day this report was built). "
                    + ("A strong human-trust signal \u2014 now make the machines see it." if rep["count"] >= 10 else
                       "A thin review base \u2014 the review-engine fix below matters double."), ""))
            pdf = generate_pdf(client)
            send_report(user, pw, lead_email, client, pdf)
            mark(box, num, DONE_LABEL)
            box.store(num, "+FLAGS", "\\Seen")
            print(f"  lead {num.decode()}: report sent")
        except Exception as e:
            failed += 1
            print(f"  lead {num.decode()}: FAILED — {type(e).__name__} (no label — retried next run)")
    box.logout()
    if failed:
        # a red run makes GitHub email Alejandro; before this, failures looked like success
        sys.exit(f"{failed} lead(s) failed")


if __name__ == "__main__":
    main()
