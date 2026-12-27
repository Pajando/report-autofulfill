#!/usr/bin/env python3
"""Auto-fulfillment robot for the AI Visibility Audit.

Every run: read unhandled lead emails from Gmail (IMAP), build the
personalized report PDF from the embedded report_json, email it to the lead
from the same Gmail account (SMTP), and label the lead email.

Leads arrive two ways:
  - Google Form "Ojeda Works - Website check leads" -> its Apps Script emails this inbox, from this inbox,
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
# same names and order as ENGINE_BOTS in the site's scanner.js
ALL_ENGINES = ["ChatGPT / OpenAI", "Claude / Anthropic", "Gemini (apps & training)",
               "Perplexity", "Meta AI", "Apple Intelligence / Siri", "Amazon Alexa+",
               "DuckDuckGo AI", "Model training (Common Crawl)", "ByteDance / Doubao"]
ROBOTS_CHECK = "All major AI engines allowed to read your site"

# Points and score caps, copied from scanner.js add(...) and capScore(...). If the scanner changes and
# these drift, the recomputed score stops matching and the report leaves out points and projections.
WEIGHTS = {
    "JSON-LD structured data present": 7, "Organization / LocalBusiness identity schema": 6,
    "FAQPage schema (answers in a format machines can read)": 5, ROBOTS_CHECK: 6,
    "llms.txt present": 3, "sitemap.xml present (feeds Google AND Bing→ChatGPT)": 3,
    "Indexable — no noindex tag": 6, "Snippet-eligible (AI Overviews kill switch off)": 4,
    "Copilot-eligible (Microsoft's AI kill switch off)": 4, "Content readable without JavaScript": 6,
    "Title & meta description": 4, "Clear H1 headline": 3, "Images described for machines (alt text)": 2,
    "Open Graph tags (link previews & social signals)": 2, "Question-style headings (answer-ready structure)": 5,
    "Freshness signals (dates, current year)": 4, "Pricing transparency": 5,
    "Linked profiles (socials, review sites)": 5, "Machine-readable contact info": 4,
    "Online booking / purchase path": 6, "Secure connection (https)": 3,
}
CAPS = {"Indexable — no noindex tag": 20, "Content readable without JavaScript": 39,
        "Snippet-eligible (AI Overviews kill switch off)": 60,
        "Copilot-eligible (Microsoft's AI kill switch off)": 60}


def rescore(findings, fixed=()):
    """The score the scanner would give if the checks in `fixed` passed. None if a check is unknown."""
    counted = [(label, status == "pass" or label in fixed) for label, status, _ in findings
               if status in ("pass", "fail")]
    if not counted or any(label not in WEIGHTS for label, _ in counted):
        return None
    total = sum(WEIGHTS[label] for label, _ in counted)
    got = sum(WEIGHTS[label] for label, ok in counted if ok)
    cap = min([CAPS[label] for label, ok in counted if not ok and label in CAPS] or [100])
    return min(int(got / total * 100 + 0.5), cap)


def engine_access(data):
    """open / training (only future training is blocked) / blocked / unknown, for each AI tool."""
    status = {f[0]: f[1] for f in data.get("findings", [])}.get(ROBOTS_CHECK)
    out = {}
    for engine in ALL_ENGINES:
        hit = next((b for b in data.get("blocked", []) if b.startswith(engine)), None)
        out[engine] = ("unknown" if status not in ("pass", "fail") else "open" if not hit
                       else "training" if "(training-only" in hit else "blocked")
    return out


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
    raw = data.get("findings", [])
    found = {f[0]: f[2] for f in raw}
    esc = lambda t: html.escape(str(t or ""), quote=False)  # their page titles can hold < or &, which break the PDF
    known = rescore(raw) == score
    total = sum(WEIGHTS[l] for l, s, _ in raw if s in ("pass", "fail")) if known else 0
    top = data.get("fixes", [])[:5]
    titles = [fx["t"] for fx in top]
    fixes = [{"title": esc(fx["t"]), "found": esc(found.get(fx["t"], "")), "how": esc(fx["f"]),
              "points": max(1, round(WEIGHTS[fx["t"]] / total * 100)) if known and fx["t"] in WEIGHTS else None,
              "caps": known and fx["t"] in CAPS} for fx in top]
    findings = []
    for label, status, detail in raw:
        if status == "pass":
            findings.append((esc(label), True, esc(detail), ""))
        elif status == "fail":
            ref = f"Fix #{titles.index(label) + 1}" if label in titles else "Playbook"
            findings.append((esc(label), False, esc(detail), ref))
        else:
            findings.append((esc(label), None, "We couldn't read this when we scanned your site. That was a hiccup "
                             "on our side, so it didn't count against your score.", ""))
    return {
        "site": data["site"],
        "business": data.get("business") or data["site"],
        "contact": data.get("name") or "you",
        "date": date.today().strftime("%B %-d, %Y"),
        "score": score,
        "grade": grade,
        "verdict": VERDICTS.get(grade, VERDICTS["Half-readable"]) if top else
                   "Every check we could run passed. Re-check every few months, because this changes fast.",
        "pillars": data["pillars"],
        "engines": engine_access(data),
        "findings": findings,
        "self_reported": [[esc(c) for c in row] for row in data.get("self_reported", [])],
        "fixes": fixes,
        "projected": rescore(raw, titles) if known and top else None,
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
    first = "there" if client["contact"] == "you" else client["contact"].split()[0]
    biz = client["business"]
    msg = EmailMessage()
    msg["From"] = f"Alejandro Ojeda at Ojeda Works <{user}>"
    msg["To"] = lead_email
    msg["Subject"] = f"Your AO Report — {biz} ({client['score']}/100)"
    msg["Bcc"] = user  # silent copy to Alejandro — identical email + PDF land in his inbox for every report sent
    msg.set_content(f"""Hi {first},

Your full AO Report for {biz} is attached. It has your AO Score, every check we ran on
your site, and {"what to fix first" if client["fixes"] else "what to do next"}.

Two ways to get it all done:

1) DO IT YOURSELF — "Be the Answer: The AI-Search Authority Playbook" ($39)
   walks you through every fix step by step, with copy-paste templates.
   Get it here: https://aoaudit.gumroad.com/l/playbook

2) DONE FOR YOU — The Answer ($497): I implement everything in your report
   — schema, profiles, FAQ page, prices — done right, or it's free.
   Typical turnaround: about two weeks. Reply "ANSWER" to claim a spot.

Questions about anything in the report? Just hit reply — a human reads this.

Alejandro
Ojeda Works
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
    return sender == user.strip().lower() and subject.startswith(("Ojeda Works lead", "AO Audit lead")) and LEAD_TAG in subject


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
            client["reputation"] = {"rating": rep["rating"], "count": rep["count"]}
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
                client["reputation"] = {"rating": rep["rating"], "count": rep["count"]}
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
