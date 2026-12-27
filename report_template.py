#!/usr/bin/env python3
"""Personalized AI Visibility Report generator (Be the Answer).

Edit the CLIENT dict below for each lead, then run:  python3 report_generator.py
Output lands on the Desktop as "AO-Report-<site>.pdf".
"""
import os
from reportlab.lib.pagesizes import letter
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_LEFT, TA_CENTER
from reportlab.platypus import (BaseDocTemplate, PageTemplate, Frame, Paragraph,
                                Spacer, Table, TableStyle, PageBreak, HRFlowable,
                                KeepTogether, NextPageTemplate)
from reportlab.graphics.shapes import Drawing, Rect, String, Line, Circle, Wedge

# ================== CLIENT LOADED FROM JSON ==================
import json, sys
CLIENT = json.load(open(sys.argv[1]))
from xml.sax.saxutils import escape
SITE = escape(CLIENT["site"])
FIXES = CLIENT["fixes"]; N = len(FIXES); GOAL = 85  # 85 is where the "Agent-ready" grade starts
FIX_WORD = "fix" if N == 1 else "fixes"
PROJECTED = CLIENT.get("projected")
# ===================================================

W, H = letter
OUT = sys.argv[2] if len(sys.argv) > 2 else os.path.expanduser(
    f"~/Desktop/AO-Report-{CLIENT['site'].replace('/','')}.pdf")

NAVY = colors.HexColor("#211D18"); INK = colors.HexColor("#191919")
SLATE = colors.HexColor("#5A554B"); TEAL = colors.HexColor("#176350")
TEAL_BRIGHT = colors.HexColor("#1E8468")
AMBER = colors.HexColor("#D97757"); RED = colors.HexColor("#C0392B")
PALE = colors.HexColor("#FFFFFF"); LINE = colors.HexColor("#DDD6CA")
CREAM = colors.HexColor("#F4F1EC")
LIGHT_TEAL = colors.HexColor("#E8F2EE"); LIGHT_AMBER = colors.HexColor("#FBF1E9")

def band(score):
    return TEAL_BRIGHT if score >= 65 else (AMBER if score >= 40 else RED)

def st(name, **kw):
    base = dict(fontName="Helvetica", fontSize=10.5, leading=15.5, textColor=INK,
                alignment=TA_LEFT, spaceAfter=8)
    base.update(kw); return ParagraphStyle(name, **base)

S = {
    "body": st("body"),
    "small": st("small", fontSize=9, leading=13, textColor=SLATE),
    "h1": st("h1", fontName="Helvetica-Bold", fontSize=21, leading=25, textColor=NAVY, spaceAfter=6),
    "h2": st("h2", fontName="Helvetica-Bold", fontSize=13, leading=16.5, textColor=NAVY,
             spaceBefore=13, spaceAfter=6, keepWithNext=1),
    "kicker": st("kicker", fontName="Helvetica-Bold", fontSize=9.5, textColor=TEAL, spaceAfter=4),
    "cellh": st("cellh", fontName="Helvetica-Bold", fontSize=9.5, leading=12,
                textColor=colors.white, spaceAfter=0),
    "cell": st("cell", fontSize=9.5, leading=13, spaceAfter=0),
    "celld": st("celld", fontSize=9.5, leading=13, textColor=SLATE, spaceAfter=0),
}

def cover_page(cv, doc):
    cv.saveState()
    cv.setFillColor(CREAM); cv.rect(0, 0, W, H, fill=1, stroke=0)
    cv.setFillColor(TEAL_BRIGHT); cv.rect(0, H-0.5*inch, W, 0.5*inch, fill=1, stroke=0)
    cv.setFillColor(AMBER); cv.rect(0, H-0.57*inch, W, 0.07*inch, fill=1, stroke=0)
    cv.setFillColor(TEAL_BRIGHT); cv.setFont("Helvetica-Bold", 12)
    cv.drawString(1*inch, H-2.2*inch, "CONFIDENTIAL AO REPORT · ANSWER OPTIMIZATION")
    biz = CLIENT.get("business") or CLIENT["site"]
    size = 38
    while size > 16 and cv.stringWidth(biz, "Helvetica-Bold", size) > W - 2*inch: size -= 1
    while cv.stringWidth(biz, "Helvetica-Bold", size) > W - 2*inch: biz = biz.rstrip("…")[:-1] + "…"
    cv.setFillColor(INK); cv.setFont("Helvetica-Bold", size)
    cv.drawString(1*inch, H-2.95*inch, biz)
    cv.setFillColor(TEAL_BRIGHT); cv.rect(1*inch, H-3.22*inch, 1.6*inch, 0.08*inch, fill=1, stroke=0)
    cv.setFillColor(AMBER); cv.setFont("Helvetica-Bold", 15)
    cv.drawString(1*inch, H-3.55*inch, CLIENT["site"])
    cv.setFillColor(SLATE); cv.setFont("Helvetica", 13)
    cv.drawString(1*inch, H-3.95*inch, f"Prepared for {CLIENT['contact']} · {CLIENT['date']}")
    # score panel
    c = band(CLIENT["score"])
    cv.setFillColor(PALE); cv.roundRect(0.85*inch, H-7.0*inch, 5.6*inch, 2.55*inch, 14, fill=1, stroke=0)
    cv.setFillColor(TEAL_BRIGHT); cv.rect(0.85*inch, H-7.0*inch, 0.09*inch, 2.55*inch, fill=1, stroke=0)
    cv.setFillColor(AMBER); cv.setFont("Helvetica-Bold", 120)
    cv.drawString(1.15*inch, H-6.05*inch, str(CLIENT["score"]))
    sw = cv.stringWidth(str(CLIENT["score"]), "Helvetica-Bold", 120)
    cv.setFillColor(colors.HexColor("#8A857B")); cv.setFont("Helvetica-Bold", 26)
    cv.drawString(1.15*inch + sw + 10, H-6.05*inch, "/ 100")
    gtxt = CLIENT["grade"].upper()
    gw = cv.stringWidth(gtxt, "Helvetica-Bold", 16) + 0.5*inch
    cv.setFillColor(AMBER); cv.roundRect(1.15*inch, H-6.75*inch, gw, 0.46*inch, 10, fill=1, stroke=0)
    cv.setFillColor(colors.white); cv.setFont("Helvetica-Bold", 16)
    cv.drawString(1.4*inch, H-6.62*inch, gtxt)
    cv.setFillColor(SLATE); cv.setFont("Helvetica", 12.5)
    cv.drawString(1*inch, H-7.55*inch, "How visible your business is to ChatGPT, Gemini, Claude, Perplexity,")
    cv.drawString(1*inch, H-7.8*inch, "Google AI Mode, and the AI agents that now book and buy for customers.")
    cv.setFillColor(colors.HexColor("#8A857B")); cv.setFont("Helvetica", 9.5)
    cv.drawString(1*inch, 0.85*inch, "Prepared by The AO Audit · Be the Answer · aoaudit.com")
    cv.restoreState()

def content_page(cv, doc):
    cv.saveState()
    cv.setFillColor(CREAM); cv.rect(0, 0, W, H, fill=1, stroke=0)
    cv.setFillColor(TEAL_BRIGHT); cv.rect(0, H-0.26*inch, W, 0.26*inch, fill=1, stroke=0)
    cv.setStrokeColor(LINE); cv.setLineWidth(0.6)
    cv.line(0.9*inch, 0.62*inch, W-0.9*inch, 0.62*inch)
    cv.setFillColor(SLATE); cv.setFont("Helvetica", 8)
    biz = CLIENT.get("business") or ""
    left = f"AO REPORT — {biz.upper()} · {CLIENT['site'].upper()}" if biz \
           else f"AO REPORT — {CLIENT['site'].upper()}"
    while cv.stringWidth(left, "Helvetica", 8) > 4.4*inch: left = left.rstrip("…")[:-1] + "…"
    cv.drawString(0.9*inch, 0.44*inch, left)
    cv.drawRightString(W-0.9*inch, 0.44*inch, f"BE THE ANSWER · AOAUDIT.COM   ·   {doc.page}")
    cv.restoreState()

# ---------- charts ----------
def gauge(score, size=150):
    d = Drawing(size, size)
    cx = cy = size/2; r = size/2 - 4
    d.add(Circle(cx, cy, r, fillColor=colors.HexColor("#E3DED2"), strokeColor=None))
    sweep = score * 3.6
    d.add(Wedge(cx, cy, r, 90 - sweep, 90, fillColor=band(score), strokeColor=None))
    d.add(Circle(cx, cy, r-16, fillColor=colors.white, strokeColor=None))
    d.add(String(cx, cy-8, str(score), fontName="Helvetica-Bold", fontSize=34,
                 fillColor=AMBER, textAnchor="middle"))
    d.add(String(cx, cy-24, "of 100", fontName="Helvetica", fontSize=9,
                 fillColor=SLATE, textAnchor="middle"))
    return d

def pillar_bars(pillars, width=430, rowh=34):
    n = len(pillars); h = n*rowh + 18
    d = Drawing(width, h)
    bar_x, bar_w = 92, width - 92 - 46
    y = h - rowh
    thr_x = bar_x + bar_w * 0.65
    for name, pct in pillars.items():
        d.add(String(0, y+8, name, fontName="Helvetica-Bold", fontSize=10.5, fillColor=NAVY))
        d.add(Rect(bar_x, y+4, bar_w, 13, fillColor=PALE, strokeColor=None, rx=6, ry=6))
        d.add(Rect(bar_x, y+4, bar_w*pct/100, 13, fillColor=band(pct), strokeColor=None, rx=6, ry=6))
        d.add(String(bar_x+bar_w+8, y+6, f"{pct}%", fontName="Helvetica-Bold", fontSize=10.5,
                     fillColor=SLATE))
        y -= rowh
    d.add(Line(thr_x, 6, thr_x, h-8, strokeColor=SLATE, strokeWidth=0.8, strokeDashArray=[3,2]))
    d.add(String(thr_x+4, 0, "healthy: 65%+", fontName="Helvetica", fontSize=7.5, fillColor=SLATE))
    return d

def columns(pairs, width=430, height=170, highlight=0):
    d = Drawing(width, height)
    n = len(pairs); colw = 64; gap = (width - n*colw) / (n+1)
    maxv = 100; base = 26
    for i, (label, val) in enumerate(pairs):
        x = gap + i*(colw+gap)
        bh = (height - base - 26) * val / maxv
        col = band(val) if i == highlight else colors.HexColor("#C9C4BA")
        d.add(Rect(x, base, colw, bh, fillColor=col, strokeColor=None, rx=5, ry=5))
        d.add(String(x+colw/2, base+bh+7, str(val), fontName="Helvetica-Bold", fontSize=13,
                     fillColor=NAVY, textAnchor="middle"))
        d.add(String(x+colw/2, base-14, label, fontName="Helvetica", fontSize=8.5,
                     fillColor=SLATE, textAnchor="middle"))
    d.add(Line(gap/2, base-1.5, width-gap/2, base-1.5, strokeColor=LINE, strokeWidth=1))
    return d

# ---------- document ----------
doc = BaseDocTemplate(OUT, pagesize=letter, leftMargin=0.9*inch, rightMargin=0.9*inch,
                      topMargin=0.72*inch, bottomMargin=0.85*inch,
                      title=f"AO Report — {CLIENT['site']}", author="Be the Answer")
frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="main")
doc.addPageTemplates([PageTemplate(id="cover", frames=[frame], onPage=cover_page),
                      PageTemplate(id="content", frames=[frame], onPage=content_page)])

E = [NextPageTemplate("content"), Spacer(1,1), PageBreak()]
def P(t, s="body"): E.append(Paragraph(t, S[s]))
def SP(h=8): E.append(Spacer(1,h))
def PB(): E.append(PageBreak())
def RULE(): E.append(HRFlowable(width="100%", thickness=2, color=TEAL_BRIGHT, spaceBefore=2, spaceAfter=12))

def callout(title, body, bg=LIGHT_TEAL, color=TEAL):
    t = Table([[Paragraph(f"<b>{title}</b>", st("ct", fontName="Helvetica-Bold", fontSize=9.5,
                    textColor=color, spaceAfter=2))],
               [Paragraph(body, st("cb", fontSize=9.5, leading=13.5, spaceAfter=0))]],
              colWidths=[6.7*inch])
    t.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,-1),bg),
        ("LEFTPADDING",(0,0),(-1,-1),12),("RIGHTPADDING",(0,0),(-1,-1),12),
        ("TOPPADDING",(0,0),(0,0),9),("BOTTOMPADDING",(0,-1),(-1,-1),9),
        ("TOPPADDING",(0,1),(0,1),0),("LINEBEFORE",(0,0),(0,-1),3,color)]))
    return KeepTogether([t])

# ===== EXECUTIVE SUMMARY =====
P("EXECUTIVE SUMMARY", "kicker")
P("Where You Stand Today", "h1")
RULE()
summary = Table([[gauge(CLIENT["score"]),
                  Paragraph(f"<b>{CLIENT['grade']}.</b> {CLIENT['verdict']}",
                            st("v", fontSize=10.5, leading=16, spaceAfter=0))]],
                colWidths=[2.3*inch, 4.4*inch])
summary.setStyle(TableStyle([("VALIGN",(0,0),(-1,-1),"MIDDLE"),
                             ("LEFTPADDING",(1,0),(1,0),14)]))
E.append(summary)
SP(10)
P("Your four pillars", "h2")
P("AI companies don't publish a scoring rubric — these four pillars are how we organize the factors "
  "of Answer Optimization (AO — the practice the industry also calls AEO and GEO) "
  "that research shows actually drive AI visibility: <b>Entity</b> (can machines identify and trust "
  "you?), <b>Content</b> (do your pages hand them quotable answers?), <b>Code</b> (is your site "
  "machine-readable?), <b>Agents</b> (could an AI complete a booking?). Every check rolls up into one.", "small")
SP(4)
E.append(pillar_bars(CLIENT["pillars"]))
SP(10)
P("Where you want to be", "h2")
E.append(columns([("You today", CLIENT["score"]),
                  ("Agent-ready starts at", GOAL)], highlight=0))
SP(10)
if CLIENT.get("reputation") and CLIENT["reputation"].get("rating"):
    _rep = CLIENT["reputation"]
    E.append(callout("WHAT CUSTOMERS SAY ON GOOGLE",
      f"<b>{_rep['rating']} stars from {_rep['count']} Google reviews</b>, checked the day this report was built. "
      + ("Link your Google profile from your website, so machines can connect those reviews to you."
         if _rep["count"] >= 10 else
         "That's a small number of reviews. Ask happy customers for one, and reply to each one you get.")))
    SP(6)
E.append(callout("WHAT THIS REPORT COVERS",
  "Your score counts only what our scan could read on your website. "
  + ("We also asked AI tools about your business. Their answers are in this report."
     if CLIENT.get("ai_mention") else
     "We did not ask ChatGPT or other AI tools about you for this report. Near the end, we show you how to "
     "do that yourself for free.")))
SP(6)
_s = CLIENT["score"]
if not N:
    _head = f"You scored {_s} and nothing we checked failed. Keep it that way with the steps in this report."
elif _s >= GOAL:
    _head = (f"You scored {_s}. Agent-ready starts at {GOAL}, so you're already there. "
             f"The {FIX_WORD} in this report {'is' if N == 1 else 'are'} what's left to clean up.")
elif PROJECTED is None:
    _head = (f"You scored {_s}. Agent-ready starts at {GOAL}. "
             f"The {FIX_WORD} in this report {'is' if N == 1 else 'are'} the place to start.")
elif PROJECTED >= GOAL:
    _head = (f"You scored {_s}. Agent-ready starts at {GOAL}. Finish the {FIX_WORD} in this report and "
             f"our scan would score you about {PROJECTED}.")
else:
    _head = (f"You scored {_s}. Agent-ready starts at {GOAL}. The {FIX_WORD} in this report would bring you to about "
             f"{PROJECTED}. After that, work through the other items marked FIX in the full list.")
E.append(callout("THE HEADLINE", _head))
PB()

# ===== ENGINE ACCESS =====
P("COVERAGE CHECK", "kicker")
P("Which AI Ecosystems Can Read You", "h1")
RULE()
P("AI tools send readers, called crawlers, to look at websites. A file on your site called robots.txt can "
  "tell them to stay out. Here is what yours says to the ten we check:")
SP(4)
eng_rows = [[Paragraph("<b>AI ecosystem</b>", S["cellh"]),
             Paragraph("<b>Access</b>", S["cellh"]),
             Paragraph("<b>What it powers</b>", S["cellh"])]]
POWERS = {
    "ChatGPT / OpenAI": "ChatGPT answers, search citations, shopping recommendations",
    "Claude / Anthropic": "Claude answers and research citations",
    "Gemini (apps & training)": "Gemini app answers and training. Google Search's own AI answers use the normal Googlebot instead.",
    "Perplexity": "Perplexity answers — the most citation-hungry engine",
    "Meta AI": "Meta AI across WhatsApp, Instagram, Facebook",
    "Apple Intelligence / Siri": "Siri and Apple Intelligence answers",
    "Amazon Alexa+": "Alexa+ voice recommendations",
    "DuckDuckGo AI": "DuckAssist answers",
    "Model training (Common Crawl)": "Training data feeding most future models",
    "ByteDance / Doubao": "TikTok ecosystem AI answers",
}
ACCESS = {"open": ("#176350", "OPEN"), "blocked": ("#C0392B", "BLOCKED"),
          "training": ("#B4552D", "NO TRAINING"), "unknown": ("#5A554B", "NOT CHECKED")}
engines = {k: v if isinstance(v, str) else ("open" if v else "blocked") for k, v in CLIENT["engines"].items()}
for eng, acc in engines.items():
    eng_rows.append([Paragraph(f"<b>{escape(eng)}</b>", S["cell"]),
                     Paragraph(f'<font color="{ACCESS[acc][0]}"><b>{ACCESS[acc][1]}</b></font>', S["cell"]),
                     Paragraph(POWERS.get(eng, ""), S["celld"])])
t = Table(eng_rows, colWidths=[2.0*inch, 1.2*inch, 3.5*inch], repeatRows=1)
style = [("BACKGROUND",(0,0),(-1,0),NAVY),("VALIGN",(0,0),(-1,-1),"TOP"),
         ("LEFTPADDING",(0,0),(-1,-1),8),("RIGHTPADDING",(0,0),(-1,-1),8),
         ("TOPPADDING",(0,0),(-1,-1),5.5),("BOTTOMPADDING",(0,0),(-1,-1),5.5),
         ("LINEBELOW",(0,0),(-1,-2),0.5,LINE)]
for r in range(1, len(eng_rows)):
    if r % 2 == 0: style.append(("BACKGROUND",(0,r),(-1,r),PALE))
t.setStyle(TableStyle(style))
E.append(t)
SP(10)
live = [e for e, a in engines.items() if a == "blocked"]
train = [e for e, a in engines.items() if a == "training"]
if "unknown" in engines.values():
    _acc = ("We couldn't read your robots.txt file when we scanned your site. That was a hiccup on our side, so we "
            "don't know who can get in, and it didn't count against your score. Run the free scan again to check.")
elif not live and not train:
    _acc = f"All {len(engines)} can read your site. Your robots.txt isn't keeping any of them out."
else:
    _acc = " ".join(filter(None, [
        f"<b>Blocked today:</b> {escape(', '.join(live))}. These tools can't read your pages when a customer asks about you."
        if live else "",
        f"<b>Blocked for training only:</b> {escape(', '.join(train))}. This affects what future AI models learn about "
        "you, not today's answers." if train else "",
        "If you didn't choose this, ask whoever runs your website to remove those lines from robots.txt."]))
E.append(callout("YOUR RESULT", _acc))
SP(6)
E.append(callout("WHY ACCESS ALONE ISN'T ENOUGH",
  "Getting in is only the first of four steps. <b>1) Read:</b> AI tools can open your pages. "
  "<b>2) Understand:</b> your pages say clearly what you offer (Code and Content). <b>3) Trust:</b> your "
  "profiles and contact details show you're real (Entity). <b>4) Act:</b> a customer, or an AI tool helping "
  "them, can book or buy (Agents). The next pages show how you did on each check.", LIGHT_AMBER, AMBER))
PB()

# ===== FULL FINDINGS =====
P("THE DETAIL", "kicker")
P(f"All {len(CLIENT['findings'])} Checks, One by One", "h1")
RULE()
P("Items marked FIX with a number are explained in your fix list. Items marked Playbook are covered in the "
  "playbook described on the last page. NOT CHECKED means we couldn't read it, so it didn't count.", "small")
SP(4)
f_rows = [[Paragraph("<b>Check</b>", S["cellh"]), Paragraph("<b>Result</b>", S["cellh"]),
           Paragraph("<b>What we found</b>", S["cellh"]),
           Paragraph("<b>Solved in</b>", S["cellh"])]]
for label, ok, detail, fixref in CLIENT["findings"]:
    f_rows.append([Paragraph(label, S["cell"]),
                   Paragraph(f'<font color="{"#5A554B" if ok is None else "#176350" if ok else "#C0392B"}"><b>{"NOT CHECKED" if ok is None else "PASS" if ok else "FIX"}</b></font>', S["cell"]),
                   Paragraph(detail, S["celld"]),
                   Paragraph(f'<font color="#D97757"><b>{fixref}</b></font>' if fixref else "—", S["celld"])])
t = Table(f_rows, colWidths=[1.95*inch, 0.95*inch, 2.9*inch, 0.9*inch], repeatRows=1)
style = [("BACKGROUND",(0,0),(-1,0),NAVY),("VALIGN",(0,0),(-1,-1),"TOP"),
         ("LEFTPADDING",(0,0),(-1,-1),8),("RIGHTPADDING",(0,0),(-1,-1),8),
         ("TOPPADDING",(0,0),(-1,-1),5),("BOTTOMPADDING",(0,0),(-1,-1),5),
         ("LINEBELOW",(0,0),(-1,-2),0.5,LINE)]
for r in range(1, len(f_rows)):
    if r % 2 == 0: style.append(("BACKGROUND",(0,r),(-1,r),PALE))
t.setStyle(TableStyle(style))
E.append(t)
PB()

# ===== SELF-ASSESSMENT — auto reports only (self-reported, not verified) =====
if CLIENT.get("self_reported"):
    P("YOU TOLD US", "kicker")
    P("Your Self-Assessment — Not Yet Verified", "h1")
    RULE()
    P("These are the account-level signals a scan can't confirm from the outside \u2014 your Google Business "
      "Profile, your reviews, your listings on other platforms, and whether AI actually names you. These are your own "
      "answers from the free scan. Any question you skipped shows as Not sure. None of this moved your AO Score, "
      "up or down.", "body")
    SP(4)
    _sa = [[Paragraph("<b>Question</b>", S["cellh"]), Paragraph("<b>You said</b>", S["cellh"]),
            Paragraph("<b>Why it matters</b>", S["cellh"])]]
    _amap = {"yes": ("#176350", "YES"), "no": ("#C0392B", "NO"), "unsure": ("#8A7E63", "NOT SURE")}
    for _row in CLIENT["self_reported"]:
        _q = _row[0][:1].upper() + _row[0][1:]; _ans = (_row[1] or "unsure"); _why = _row[2] if len(_row) > 2 else ""
        _col, _lab = _amap.get(_ans, ("#8A7E63", "NOT SURE"))
        _sa.append([Paragraph(_q, S["cell"]),
                    Paragraph(f'<font color="{_col}"><b>{_lab}</b></font>', S["cell"]),
                    Paragraph(_why, S["celld"])])
    _sat = Table(_sa, colWidths=[3.1*inch, 0.85*inch, 2.75*inch], repeatRows=1)
    _sst = [("BACKGROUND",(0,0),(-1,0),NAVY),("VALIGN",(0,0),(-1,-1),"TOP"),
            ("LEFTPADDING",(0,0),(-1,-1),8),("RIGHTPADDING",(0,0),(-1,-1),8),
            ("TOPPADDING",(0,0),(-1,-1),5),("BOTTOMPADDING",(0,0),(-1,-1),5),
            ("LINEBELOW",(0,0),(-1,-2),0.5,LINE)]
    for _r in range(1, len(_sa)):
        if _r % 2 == 0: _sst.append(("BACKGROUND",(0,_r),(-1,_r),PALE))
    _sat.setStyle(TableStyle(_sst))
    E.append(_sat)
    SP(6)
    E.append(callout("WHY WE SEPARATE THESE",
      "Anyone can hand you a score built partly on answers you gave yourself \u2014 that's a mirror, not an "
      "audit. Your verified AO Score is the number you can defend to a skeptic. When you're ready, The Answer "
      "confirms every self-reported item above and fixes what's missing \u2014 every fix implemented and "
      "verified, or it's free.", LIGHT_AMBER, colors.HexColor("#B4552D")))
    PB()

# ===== WHAT AI ACTUALLY SAID (optional) =====
if CLIENT.get("ai_mention"):
    am = CLIENT["ai_mention"]
    P("THE REAL TEST", "kicker")
    P("What AI Actually Said About You", "h1")
    RULE()
    P("We didn't just read your website — we asked the AI engines directly, the same way your customers "
      "do. Here is the verbatim answer, and whether your business was named.", "body")
    E.append(callout(am.get("summary","AI mention check"),
        am.get("headline","Below is exactly what AI said when asked about your business and your category."),
        LIGHT_AMBER, colors.HexColor("#B4552D")))
    SP(4)
    for chk in am.get("checks", []):
        eng, prompt, answer, mentioned = chk
        badge = "✓ You were named" if mentioned else "✗ You were NOT named"
        bcol = TEAL if mentioned else RED
        block = [
            Paragraph(f'<b>{eng}</b> &nbsp; <font color="#5A554B" size="8">asked:</font> '
                      f'<font color="#5A554B"><i>“{prompt}”</i></font>',
                      st(f"amq{eng}{prompt[:6]}", fontSize=10.5, spaceBefore=8, spaceAfter=2)),
            Paragraph(answer, st(f"ama{eng}{prompt[:6]}", fontSize=9.5, leading=13.5, leftIndent=12,
                      textColor=SLATE, spaceAfter=3, backColor=PALE, borderPadding=6)),
            Paragraph(f'<b>{badge}</b>',
                      st(f"amb{eng}{prompt[:6]}", fontName="Helvetica-Bold", fontSize=10,
                         textColor=bcol, spaceAfter=4)),
        ]
        E.append(KeepTogether(block))
    if am.get("competitors"):
        SP(6)
        P("Who's taking your answers", "h2")
        P("These are the businesses AI actually named in your market on this check — not a guess, "
          "a transcript. They are winning the recommendation moment your fixes are designed to take back.", "small")
        comp_rows = [[Paragraph(f'<font color="#B4552D"><b>{i+1}</b></font>', S["cell"]),
                      Paragraph(f"<b>{c}</b>", S["cell"])] for i, c in enumerate(am["competitors"])]
        ct = Table(comp_rows, colWidths=[0.45*inch, 6.25*inch])
        ct.setStyle(TableStyle([("VALIGN",(0,0),(-1,-1),"TOP"),
            ("LEFTPADDING",(0,0),(-1,-1),8),("RIGHTPADDING",(0,0),(-1,-1),8),
            ("TOPPADDING",(0,0),(-1,-1),5),("BOTTOMPADDING",(0,0),(-1,-1),5),
            ("LINEBELOW",(0,0),(-1,-2),0.5,LINE)]))
        E.append(ct)
    SP(4)
    E.append(callout("WHY THIS IS THE WHOLE BALLGAME",
        "This is not a guess about your website — it's what the machines say to a real customer, right "
        "now. Every fix in this report exists to change that answer, so the next time someone asks, your "
        "name is the one that comes up."))
    PB()

# ===== FIX ROADMAP =====
P("THE PLAN", "kicker")
P(f"Your {N} Priority Fixes" if N > 1 else "Your Priority Fix" if N else "Nothing Failed", "h1")
RULE()
_open = sum(1 for f in CLIENT["findings"] if f[1] is False)
if not N: _intro = "Every check we could run passed, so there is nothing to repair. Here is how to stay ahead."
elif N == 1: _intro = "This is the one thing our scan found to fix."
elif _open > N: _intro = (f"Start with number 1. The full list shows {_open - N} more "
                          f"{'item' if _open - N == 1 else 'items'} marked FIX.")
else: _intro = "Start with number 1."
P(_intro, "small")
SP(4)
for i, f in enumerate(FIXES, 1):
    if isinstance(f, dict):
        worth = ("This one holds your whole score down." if f.get("caps") else
                 f"Worth about {f['points']} of 100 points" if f.get("points") else "")
        lines = [("What we found:", f.get("found")), ("Do this:", f["how"])]
        title = f["title"]
    else:  # hand-made reports: [title, why, how, impact, effort]
        title, worth = f[0], ""
        lines = [("Why:", f[1]), ("Do this:", f[2])]
    block = [Paragraph(f'<font color="#176350"><b>{i}. {title}</b></font>', st(f"fx{i}", fontName="Helvetica-Bold",
                       fontSize=11.5, leading=15, spaceBefore=8, spaceAfter=2))]
    if worth: block.append(Paragraph(worth, st(f"fp{i}", fontSize=8.5, leading=12, leftIndent=16, spaceAfter=2, textColor=SLATE)))
    block += [Paragraph(f"<b>{a}</b> {b}", st(f"fl{i}{a}", fontSize=9.5, leading=13.5, leftIndent=16, spaceAfter=4))
              for a, b in lines if b]
    E.append(KeepTogether(block))
SP(8)
E.append(callout("BONUS MOVE — PUBLISH ONE THING ONLY YOU CAN PUBLISH",
  "AI can already write generic content itself, so it never needs to cite the business that posts "
  "\u201c5 tips.\u201d What it can't generate is your "
  "numbers, your story, what actually happened in your business. One page with real counts, real dates, "
  "one photo, and one thing that went wrong (\u201cWe served 300 tastings this summer \u2014 here's what "
  "people actually chose\u201d) beats ten generic posts. The test: if a competitor could paste your "
  "article on their site and nothing would feel stolen, it's generic. If it would obviously be a lie on "
  "their site \u2014 that's the page worth quoting. Google's own guide calls this "
  "non-commodity, people-first content with a unique point of view.", LIGHT_AMBER, colors.HexColor("#B4552D")))
SP(8)
# ---- Google Profile Scorecard ----
gbp_items = [
    ("Claimed &amp; verified", "The profile is claimed and verified by you"),
    ("100% complete", "Every field filled: categories, services, hours, description, photos"),
    ("Active in last 30 days", "A post or update in the last month (quiet profiles lose visibility)"),
    ("Reviews + responses", "Recent reviews, and you reply to them"),
    ("Products / services listed", "Your offerings and prices are on the profile"),
    ("Q&amp;A seeded", "You've posted and answered common questions"),
]
gbp_rows = [[Paragraph("<b>Google Business Profile — your #1 local asset</b>", S["cellh"]),
             Paragraph("<b>Check yours</b>", S["cellh"])]]
for name, desc in gbp_items:
    gbp_rows.append([Paragraph(f"<b>{name}</b><br/><font size='8' color='#5A554B'>{desc}</font>",
                     st(f"gbp{name}", fontSize=9.5, leading=12, spaceAfter=0)),
                     Paragraph("(  ) Yes     (  ) No", st(f"gc{name}", fontSize=9.5, spaceAfter=0))])
gt = Table(gbp_rows, colWidths=[5.1*inch, 1.6*inch])
gstyle = [("BACKGROUND",(0,0),(-1,0),NAVY),("VALIGN",(0,0),(-1,-1),"MIDDLE"),
          ("LEFTPADDING",(0,0),(-1,-1),8),("RIGHTPADDING",(0,0),(-1,-1),8),
          ("TOPPADDING",(0,0),(-1,-1),5),("BOTTOMPADDING",(0,0),(-1,-1),5),
          ("LINEBELOW",(0,0),(-1,-2),0.5,LINE)]
for r in range(1,len(gbp_rows)):
    if r%2==0: gstyle.append(("BACKGROUND",(0,r),(-1,r),PALE))
gt.setStyle(TableStyle(gstyle))
E.append(KeepTogether([Paragraph("Your Google Profile scorecard", S["h2"]), Spacer(1,4), gt]))
SP(6)
E.append(Paragraph(
  "<i>* NEW — Search generative AI control (inside Google Search Console): Google is rolling out an "
  "Include/Exclude switch (Settings → AI controls) governing AI Overviews and AI Mode, country by country "
  "(UK first, June 2026). It must say INCLUDE — and only someone with Console access can see it. We check "
  "this WITH you during The Answer; if your country's rollout hasn't reached you yet (the default is "
  "Include), we re-check it for you monthly under AO Care as Google expands it.</i>",
  st("gscai", fontSize=8.5, leading=12, textColor=SLATE, spaceAfter=4)))
SP(4)
E.append(callout("WHY THIS GETS ITS OWN SCORECARD",
  "Google Business Profile is the single biggest local ranking factor there is — it feeds Google Maps "
  "AND Gemini's answers directly. Count your Yes answers above: 5–6 is strong, 3–4 has real upside, "
  "0–2 means it needs work first. You can do all of it yourself for free. If you'd rather not, "
  "monthly upkeep is part of AO Care on the last page."))
SP(6)
_listings = "claim your free listings (next page)"
_google = "turn every No on the Google scorecard into a Yes, and ask happy customers for reviews"
if N > 2:
    _plan = [f"fixes 1 and 2", f"fix 3" if N == 3 else f"fixes 3 to {N}", f"{_google}. Then {_listings}"]
elif N:
    _plan = ["your fix" if N == 1 else "fixes 1 and 2", _google, _listings]
else:
    _plan = [_google, _listings, "publish the one page only you could write (the bonus move above)"]
_plan.append("run the free scan again at aoaudit.com and ask a few AI tools about your business")
E.append(callout("YOUR NEXT 30 DAYS", " ".join(f"<b>Week {i}:</b> {w}." for i, w in enumerate(_plan, 1))))
PB()

# ===== PLATFORM PLAYBOOK =====
P("BEYOND YOUR WEBSITE", "kicker")
P("The Platform Playbook: Claim Every AI Surface", "h1")
RULE()
P("Your website is only half the battle. Each AI assistant pulls business data from specific "
  "sources — and most businesses have never claimed them. Every claim below is free. "
  "<b>Don't try to memorize this table</b> — it's a reference. The 90-minute sprint at the end is "
  "the only to-do.")
SP(4)
plat_rows = [[Paragraph("<b>AI surface</b>", S["cellh"]),
              Paragraph("<b>What actually feeds it</b>", S["cellh"]),
              Paragraph("<b>Your move</b>", S["cellh"])]]
PLATFORMS = [
    ("ChatGPT & ChatGPT Search",
     "Bing's index, plus OpenAI's own crawler. A Seer Interactive study (February 2025) found about 87% of ChatGPT's search citations matched Bing's top results.",
     "Register at <b>bing.com/webmasters</b> (one-click import from Google Search Console), submit your sitemap, and enable <b>IndexNow</b> so new pages index in minutes. Bing rewards exact-match keywords in titles more than Google does."),
    ("Microsoft Copilot",
     "The Bing index + Bing Places business listings.",
     "Claim <b>Bing Places at bing.com/forbusiness</b> — free, and it can sync automatically from your Google Business Profile."),
    ("Google AI Mode / Gemini / AI Overviews",
     "Google's index, your Google Business Profile, and your schema.",
     "Complete your GBP and post 1–2× weekly; verify your site in Search Console; keep schema valid."),
    ("Claude (Anthropic)",
     "Web-wide brand presence (what the model learned) plus live web search via ClaudeBot / Claude-SearchBot.",
     "Keep ClaudeBot allowed, keep your facts in clean HTML and schema, and get discussed on the open web — Claude favors widely-documented businesses. If you have an llms.txt file, some AI tools read that too."),
    ("Siri / Apple Intelligence",
     "Apple Maps — the source Siri checks for local businesses. (Siri hands harder questions to a general AI model that reads the open web, so your website matters there too.)",
     "Storefront? Claim <b>Apple Business</b> at business.apple.com (Business Connect merged into it, April 2026): full profile, photos, action links. Service-area with no public address? Apple's location flow still expects a visitable address — claim the free brand identity anyway (logo in Mail, Caller ID), and surface in Siri indirectly via a strong Yelp listing (a top Apple Maps data source) + your Google service-area profile."),
    ("Amazon Alexa+",
     "Primarily Yelp, plus Bing Places and data aggregators.",
     "Claim your free listing at <b>biz.yelp.com</b> and keep hours/services current; leave Amazonbot allowed in robots.txt."),
    ("Meta AI (WhatsApp · Instagram · Facebook)",
     "Your public Facebook and Instagram business pages.",
     "Complete both business profiles — category, hours, services, link — and keep them active."),
    ("Perplexity",
     "Its own live crawler, plus Yelp/TripAdvisor data for local answers.",
     "Keep PerplexityBot allowed, publish fresh dated content, and maintain your review-site listings."),
    ("Grok (X)",
     "The X firehose plus live web search.",
     "Keep an active X business account — on X, being talked about is being known to Grok."),
    ("LinkedIn",
     "Your company page — crawled by every AI engine, ranked highly in Bing (Microsoft owns LinkedIn), and heavily cited in B2B answers.",
     "Complete your company page with the exact same name and description as everywhere else, post monthly, and link it in your schema sameAs. For B2B businesses this is a primary AI citation source."),
    ("Voice assistants & aggregators",
     "Foursquare, Data Axle and similar aggregators quietly feed many assistants and maps.",
     "Keep your name/address/phone <b>identical everywhere</b>; claim the big aggregators once (free) or use a listings service when revenue justifies it."),
    ("Tomorrow's agent rails",
     "Agentic Commerce Protocol (the open OpenAI/Stripe spec), Google's commerce protocol, MCP. OpenAI pulled back in-chat checkout (March 2026): AI now discovers products, then routes buyers to YOUR site to buy.",
     "If you sell products, keep Product schema and your Merchant Center feed clean — under the discover-in-AI, buy-on-your-site model, your own site closes the sale. Re-check this list quarterly — it will grow."),
]
for name, feeds, move in PLATFORMS:
    plat_rows.append([Paragraph(f"<b>{name}</b>", S["cell"]),
                      Paragraph(feeds, S["celld"]),
                      Paragraph(move, S["celld"])])
t = Table(plat_rows, colWidths=[1.45*inch, 2.15*inch, 3.1*inch], repeatRows=1)
style = [("BACKGROUND",(0,0),(-1,0),NAVY),("VALIGN",(0,0),(-1,-1),"TOP"),
         ("LEFTPADDING",(0,0),(-1,-1),8),("RIGHTPADDING",(0,0),(-1,-1),8),
         ("TOPPADDING",(0,0),(-1,-1),5.5),("BOTTOMPADDING",(0,0),(-1,-1),5.5),
         ("LINEBELOW",(0,0),(-1,-2),0.5,LINE)]
for r in range(1, len(plat_rows)):
    if r % 2 == 0: style.append(("BACKGROUND",(0,r),(-1,r),PALE))
t.setStyle(TableStyle(style))
E.append(t)
SP(8)
E.append(callout("WHAT ABOUT DEEPSEEK, MANUS, MISTRAL, BRAVE LEO, AND WHATEVER LAUNCHES NEXT?",
  "Honest answer: no separate work needed. Smaller and newer AI tools either lean on the big indexes "
  "(Bing, Google, Brave) or browse your site live the way an agent does. If you've done the moves "
  "above — open crawler access, real HTML, valid schema, claimed profiles, published prices — newer "
  "tools can read you too.", PALE, SLATE))
SP(6)
E.append(callout("THE 90-MINUTE CLAIM SPRINT",
  "In one sitting: Google Business Profile → Bing Webmaster Tools + IndexNow → Bing Places → "
  "Apple Business → Yelp → LinkedIn company page → Facebook/Instagram business profiles → X account. "
  "All free. Use the same name, description and hours on every one."))
PB()

# ===== PROJECTION + CTA =====
P("WHAT COMES NEXT", "kicker")
if PROJECTED and N:
    P("If You Finish the Fix" if N == 1 else "If You Finish the Fixes", "h1")
    RULE()
    E.append(columns([("Today", CLIENT["score"]), (f"After {'the fix' if N == 1 else f'{N} fixes'}", PROJECTED)],
                     width=330, highlight=1))
    SP(8)
    P(f"If {'that fix is' if N == 1 else 'both fixes are' if N == 2 else f'all {N} fixes are'} done and nothing else on {SITE} changes, our scan would go from "
      f"<b>{CLIENT['score']}</b> to about <b>{PROJECTED}</b>. That is our score for how well machines can read your "
      "site. It is not a promise about rankings, or that AI tools will name you. Nobody can promise that.")
else:
    P("Keep Checking", "h1")
    RULE()
P("Re-measure monthly", "h2")
P("Ask ChatGPT, Gemini, and Perplexity: “best [your category] in [your area]” and “what is "
  f"{escape(CLIENT.get('business') or CLIENT['site'])}?” Write down whether they name you and get the facts right. "
  "You can run the scan again anytime, free, at <b>aoaudit.com</b>.")
SP(8)
E.append(KeepTogether([
  Paragraph("What is the playbook?", S["h2"]),
  Paragraph("<b>Be the Answer: The AI-Search Authority Playbook</b> is our 12-page, step-by-step guide "
    "to everything this report diagnoses — the “how” behind every fix. Inside: copy-paste JSON-LD "
    "schema templates you adapt in minutes, the answer-first page format with before/after examples, "
    "the walkthroughs for claiming every AI surface (Bing Webmaster + IndexNow, Apple Business, Bing "
    "Places, and the rest), the agent-readiness checklist, how to measure your share of AI answers for "
    "free, and the full 30-day sprint calendar. It's the same system this audit is built on, written "
    "for a non-technical owner working a couple of evenings a week.", S["body"]),
  Spacer(1, 4),
  callout("TWO WAYS TO GET THIS DONE",
    "<b>Do it yourself — the Playbook, $39.</b> Every fix in this report, step by step, with the "
    "copy-paste templates. 30-day no-questions refund. Get it now: "
    "<b>aoaudit.gumroad.com/l/playbook</b><br/><br/>"
    "<b>Have it done for you — The Answer, $497.</b> We implement everything in this report: schema "
    "installed and validated, all profiles claimed (Google, Bing, Apple, Yelp), FAQ page live, prices "
    "published, and a before/after re-scan. <b>Every fix implemented and verified, or it's free.</b> "
    "Typical turnaround: about two weeks. "
    "Reply “ANSWER” to claim a spot, or <a href='https://buy.stripe.com/6oU28s1Dg0CudLT9oH9sk00' color='#B4552D'><b>buy The Answer now</b></a> — limited to a few businesses at a time. "
    "(For scale: a traditional SEO agency runs $3,000–$8,000/month on a contract.)",
    LIGHT_AMBER, colors.HexColor("#B4552D")),
  Spacer(1, 6),
  callout("KEEP IT WARM — AO CARE ($249/mo · founding rate $149)",
    "Fixing your AO Score once is the start; staying the answer is the game. AO Care keeps your whole "
    "score climbing every month: Google Business Profile upkeep (posts, reviews, Q&amp;A, categories — your "
    "#1 local asset, feeding Maps AND Gemini), a monthly re-scan so you can watch your number hold and "
    "rise, and one improvement applied for you. $249/mo, no contract, cancel anytime — and the first 5 "
    "businesses lock in a founding rate of $149/mo for life. Reply “CARE” to claim the founding rate, or <a href='https://buy.stripe.com/3cIeVedlYetkePX8kD9sk01' color='#1E8468'><b>start AO Care now at $249/mo</b></a>.",
    LIGHT_TEAL, TEAL),
  Spacer(1, 10),
  Paragraph("Before you go", S["h2"]),
  callout("THE QUESTION WORTH ASKING EVERY VENDOR",
    "Every pass or fail in this report came from our own scan of your live site, not from anything "
    "you told us. Your AO Score counts only what we verified ourselves. Anywhere we did ask you "
    "directly, we labeled it plainly and never let it move your number.<br/><br/>"
    "Carry that question into your next conversation with any vendor, including a future one with "
    "us: which parts of this did they verify themselves, and which parts did you tell them? A report "
    "that can't answer that isn't asking for your trust. It's asking you to skip checking.",
    LIGHT_TEAL, TEAL),
  Spacer(1, 10),
  Paragraph("Report prepared by Alejandro Ojeda · Be the Answer — aoaudit.com · Website scan "
    f"results are from the scan you ran. Report built {CLIENT['date']}. AI companies change how their "
    "tools work often, so check their own pages before you rely on a detail here.", S["small"]),
]))

doc.build(E)
print("Wrote", OUT)
