"""Build the endterm deck (presentation/HTI_Endterm.pptx) with python-pptx.

Run from the project root after analysis/analysis.py:  python3 presentation/build_deck.py
Numbers are read from analysis/output/results.json so the deck stays in sync with the analysis.
"""

import json
from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
FIGS = ROOT / "analysis" / "output" / "figures" / "deck"
R = json.loads((ROOT / "analysis" / "output" / "results.json").read_text())
OUT = ROOT / "presentation" / "HTI_Endterm.pptx"

INK, MUTED, LINE, PAPER, TINT = "17212B", "5A6875", "D3DAE1", "FFFFFF", "F3F5F7"
A, B, C = "596270", "14A38F", "7048E8"
WARN, GOOD = "C2620F", "2F8A4F"
TINT_B, TINT_C, TINT_WARN, TINT_GOOD = "E1F4F0", "ECE7FC", "F8EADF", "E2F1E7"
FONT = "Calibri"
W, H = 13.333, 7.5
MX = 0.6  # side margin

prs = Presentation()
prs.slide_width, prs.slide_height = Inches(W), Inches(H)
BLANK = prs.slide_layouts[6]


def rgb(h):
    return RGBColor.from_string(h)


def text(slide, x, y, w, h, content, size=16, color=INK, bold=False, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP,
         italic=False, spacing=4, name=None):
    """content: str, or list of paragraphs; a paragraph is str or list of (text, {opts}) runs."""
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    if name:
        tb.name = name
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = anchor
    paras = content if isinstance(content, list) else [content]
    for i, para in enumerate(paras):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.space_after = Pt(spacing)
        runs = para if isinstance(para, list) else [(para, {})]
        for t, o in runs:
            r = p.add_run()
            r.text = t
            f = r.font
            f.name = o.get("font", FONT)
            f.size = Pt(o.get("size", size))
            f.bold = o.get("bold", bold)
            f.italic = o.get("italic", italic)
            f.color.rgb = rgb(o.get("color", color))
    return tb


def bullets(slide, x, y, w, h, items, size=16, color=INK, gap=8):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    for i, item in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.space_after = Pt(gap)
        runs = item if isinstance(item, list) else [(item, {})]
        pPr = p._p.get_or_add_pPr()
        pPr.set("marL", str(Inches(0.22)))
        pPr.set("indent", str(-Inches(0.22)))
        bu = pPr.makeelement("{http://schemas.openxmlformats.org/drawingml/2006/main}buChar", {"char": "•"})
        pPr.append(bu)
        for t, o in runs:
            r = p.add_run()
            r.text = t
            r.font.name = FONT
            r.font.size = Pt(o.get("size", size))
            r.font.bold = o.get("bold", False)
            r.font.color.rgb = rgb(o.get("color", color))
    return tb


def box(slide, x, y, w, h, fill=TINT, line=None, radius=0.06, name=None):
    s = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    s.adjustments[0] = radius
    s.fill.solid()
    s.fill.fore_color.rgb = rgb(fill)
    if line:
        s.line.color.rgb = rgb(line)
        s.line.width = Pt(1)
    else:
        s.line.fill.background()
    s.shadow.inherit = False
    if name:
        s.name = name
    return s


def chip(slide, x, y, letter, label, fill, dark=False):
    c = slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(x), Inches(y), Inches(0.42), Inches(0.42))
    c.fill.solid(); c.fill.fore_color.rgb = rgb(fill); c.line.fill.background(); c.shadow.inherit = False
    tf = c.text_frame
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    p = tf.paragraphs[0]; p.alignment = PP_ALIGN.CENTER
    r = p.add_run(); r.text = letter; r.font.size = Pt(15); r.font.bold = True; r.font.name = FONT
    r.font.color.rgb = rgb("FFFFFF")
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    text(slide, x + 0.55, y, 3.6, 0.42, label, size=16, color="FFFFFF" if dark else INK, anchor=MSO_ANCHOR.MIDDLE)


def image(slide, path, x, y, w=None, h=None):
    im = Image.open(path)
    ratio = im.height / im.width
    if w and h:  # fit inside the box, keep aspect, centre
        if w * ratio > h:
            w2, h2 = h / ratio, h
        else:
            w2, h2 = w, w * ratio
        x, y, w, h = x + (w - w2) / 2, y + (h - h2) / 2, w2, h2
    elif w:
        h = w * ratio
    else:
        w = h / ratio
    return slide.shapes.add_picture(str(path), Inches(x), Inches(y), Inches(w), Inches(h))


def background(slide, color):
    bg = slide.background.fill
    bg.solid()
    bg.fore_color.rgb = rgb(color)


def new_slide(title=None, n=None, dark=False, notes=""):
    s = prs.slides.add_slide(BLANK)
    background(s, INK if dark else PAPER)
    if title:
        text(s, MX, 0.45, W - 2 * MX, 0.9, title, size=32, bold=True, color="FFFFFF" if dark else INK,
             anchor=MSO_ANCHOR.TOP, name="Title")
    if n is not None:
        fc = "AEB8C2" if dark else MUTED
        text(s, MX, H - 0.42, 8, 0.25, "Cognitive Load in AI-Assisted Simulated Trading · HTI endterm", size=10, color=fc)
        text(s, W - MX - 1, H - 0.42, 1, 0.25, str(n), size=10, color=fc, align=PP_ALIGN.RIGHT)
    if notes:
        s.notes_slide.notes_text_frame.text = notes
    return s


def table(slide, x, y, w, rows, col_w, size=13, header_fill=INK, row_h=0.4, first_bold=True, fills=None):
    shp = slide.shapes.add_table(len(rows), len(rows[0]), Inches(x), Inches(y), Inches(w), Inches(row_h * len(rows)))
    tbl = shp.table
    tblPr = tbl._tbl.tblPr
    for k in ("bandRow", "firstRow"):
        tblPr.set(k, "0")
    style = tblPr.find("{http://schemas.openxmlformats.org/drawingml/2006/main}tableStyleId")
    if style is not None:
        style.text = "{5940675A-B579-460E-94D1-54222C63F5DA}"  # "No Style, Table Grid"
    for j, cw in enumerate(col_w):
        tbl.columns[j].width = Inches(cw)
    for i, row in enumerate(rows):
        tbl.rows[i].height = Inches(row_h)
        for j, val in enumerate(row):
            cell = tbl.cell(i, j)
            cell.margin_left = cell.margin_right = Inches(0.1)
            cell.margin_top = cell.margin_bottom = Inches(0.05)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.fill.solid()
            if i == 0:
                cell.fill.fore_color.rgb = rgb(header_fill)
            else:
                cell.fill.fore_color.rgb = rgb((fills or {}).get((i, j), PAPER if i % 2 else TINT))
            tf = cell.text_frame
            tf.word_wrap = True
            runs = val if isinstance(val, list) else [(val, {})]
            p = tf.paragraphs[0]
            for t, o in runs:
                r = p.add_run()
                r.text = t
                r.font.name = FONT
                r.font.size = Pt(o.get("size", size))
                r.font.bold = o.get("bold", i == 0 or (first_bold and j == 0))
                r.font.color.rgb = rgb("FFFFFF" if i == 0 else o.get("color", INK))
    return tbl


def stat(slide, x, y, w, big, label, color=INK, fill=TINT, h=1.45, big_size=40):
    box(slide, x, y, w, h, fill=fill)
    text(slide, x + 0.25, y + 0.15, w - 0.5, 0.75, big, size=big_size, bold=True, color=color)
    text(slide, x + 0.25, y + 0.88, w - 0.5, h - 0.95, label, size=13, color=INK)


def pct(v):
    return f"{v * 100:.0f}%"


rel, sec, prim = R["reliance"], R["secondary_holm"], R["primary_tlx_C_minus_B"]
oth, fac, mod = R["other_contrasts_unadjusted"], R["factors"], R["models"]
bc = {d["condition"]: d for d in R["by_condition"]}

# ---------------------------------------------------------------- 1 title / problem
s = new_slide(dark=True, notes=(
    "We studied a question that matters as AI advisors start explaining themselves: when an AI explains its trading "
    "advice, do people check it, or just trust it more? We measured two things together: how hard the task felt, and "
    "whether people made the right decision. (0:40)"))
text(s, MX, 0.7, 9, 0.35, "HUMAN–TECHNOLOGY INTERACTION · ENDTERM", size=13, color="AEB8C2", bold=True)
text(s, MX, 1.25, 11.6, 2.4, "When an AI explains its trading advice, do people check it or just trust it?",
     size=44, bold=True, color="FFFFFF")
text(s, MX, 3.75, 10.5, 1.0, "Cognitive load and decision quality in AI-assisted simulated trading: "
     "a within-subjects experiment with 46 participants", size=20, color="D5DCE3")
chip(s, MX, 5.05, "A", "No advice (control)", A, dark=True)
chip(s, MX + 3.9, 5.05, "B", "Recommendation only", B, dark=True)
chip(s, MX + 7.8, 5.05, "C", "Recommendation + explanation", C, dark=True)
text(s, MX, 6.55, 9, 0.35, "[Team member names]  ·  [Course code]  ·  December 2026", size=14, color="AEB8C2")

# ---------------------------------------------------------------- 2 why it matters
s = new_slide("Explanations are treated as a safety feature. Are they?", 2, notes=(
    "This applies to robo-advisors and trading copilots, and to any AI that shows its reasoning. Explanations are "
    "often assumed to make AI safer. If they actually make people accept mistakes, that assumption is backwards. "
    "(0:40)"))
cards = [
    (B, TINT_B, "Applications", ["Robo-advisors and broker copilots", "LLM assistants that give financial advice",
                                  "Any AI aid that shows its reasoning: credit, triage, fraud review"]),
    (WARN, TINT_WARN, "The risk", ["Explainability is pushed as a safeguard",
                                   "If a reason makes wrong advice more convincing, it removes the human check",
                                   "An easier-feeling interface can still give worse decisions"]),
    (C, TINT_C, "Potential impact", ["Evidence on how to present AI advice",
                                     "Measure effort and decision quality together",
                                     "Design rules so users catch AI errors without extra load"]),
]
cw = (W - 2 * MX - 2 * 0.4) / 3
for i, (col, tint, head, items) in enumerate(cards):
    x = MX + i * (cw + 0.4)
    box(s, x, 1.75, cw, 4.6, fill=tint)
    dot = s.shapes.add_shape(MSO_SHAPE.OVAL, Inches(x + 0.35), Inches(2.1), Inches(0.5), Inches(0.5))
    dot.fill.solid(); dot.fill.fore_color.rgb = rgb(col); dot.line.fill.background(); dot.shadow.inherit = False
    text(s, x + 0.35, 2.85, cw - 0.7, 0.5, head, size=22, bold=True)
    bullets(s, x + 0.35, 3.55, cw - 0.7, 2.7, items, size=16, gap=10)
text(s, MX, 6.55, W - 2 * MX, 0.4, [[("Research question: ", {"bold": True}),
     ("how does adding a short explanation to an AI recommendation change perceived workload and decision quality?", {})]],
     size=16)

# ---------------------------------------------------------------- 3 literature
s = new_slide("Prior work: explanations raise acceptance, right or wrong", 3, notes=(
    "The literature points both ways. Bansal and colleagues found that explanations raised acceptance whether the AI "
    "was right or wrong. Vasconcelos showed that explanations help when checking them is cheap. Schemmer argued we "
    "must separate taking good advice from rejecting bad advice, and Vaccaro's meta-analysis shows human-AI teams "
    "often do worse than the AI alone. What's missing is a test that measures workload and reliance together, in a "
    "financial decision with a known correct answer and errors we control. Sources are numbered as in our literature "
    "report. (1:00)"))
rows = [
    ["Source", "What they found", "What we did with it"],
    ["Bansal et al., CHI 2021 [8]", "Explanations raised acceptance whether the AI was right or wrong",
     "Identical advice in B and C; count harmful switches"],
    ["Vasconcelos et al., CSCW 2023 [14]", "Explanations help only when verifying is cheaper than solving",
     "Explanations cite numbers shown on screen"],
    ["Buçinca et al., CSCW 2021 [7]", "Forcing deliberation cuts over-reliance but feels effortful",
     "Same initial choice in every condition"],
    ["Schemmer et al., IUI 2023 [9]", "Uptake of good advice ≠ rejection of bad advice",
     "Initial vs final choice; beneficial vs harmful switches"],
    ["Vaccaro et al., Nat. Hum. Behav. 2024 [10]", "Human–AI teams often trail the better of the two",
     "Benchmark against the advisor alone (75%)"],
    ["Parasuraman & Manzey 2010 [4]; Lee & See 2004 [3]", "Automation bias affects novices and experts",
     "Planted, detectable errors; record experience"],
    ["Hart & Staveland 1988 [2]; Hart 2006 [11]", "NASA-TLX; unweighted Raw TLX", "Six ratings after every block"],
]
table(s, MX, 1.55, W - 2 * MX, rows, [3.6, 4.6, 3.93], size=13, row_h=0.5)
box(s, MX, 5.75, W - 2 * MX, 1.05, fill=TINT_C)
text(s, MX + 0.3, 5.87, W - 2 * MX - 0.6, 0.85, [[("Gap: ", {"bold": True, "color": C}),
     ("prior studies use classification or puzzle tasks. Few measure workload and reliance together, in a financial "
      "decision with a known correct answer and planted, typed errors (loss cap, fee, odds).", {})]],
     size=16, anchor=MSO_ANCHOR.MIDDLE)

# ---------------------------------------------------------------- 4 protocol (full image)
s = prs.slides.add_slide(BLANK)
background(s, "F3F5F7")
s.shapes.add_picture(str(ROOT / "project_slide.png"), 0, 0, prs.slide_width, prs.slide_height)
s.notes_slide.notes_text_frame.text = (
    "Our protocol: each participant did three blocks: no advice, a recommendation, or the same recommendation with a "
    "short explanation. On every trial they first chose on their own, then saw the review panel, then made a final "
    "choice, with 30 seconds per phase. The correct answer is the highest expected payoff that stays within a loss "
    "cap. Our simulated advisor was right three times out of four; the fourth was a planted error: ignoring the cap, "
    "ignoring the fee, or treating the odds as 50/50. Condition order was counterbalanced over six orders and three "
    "scenario-set mappings. After each block participants rated workload on NASA-TLX. (1:00)")

# ---------------------------------------------------------------- 5 participants / data / changes
dq, smp = R["data_quality"], R["sample"]
s = new_slide("46 participants, complete logging, one frozen protocol", 5, notes=(
    "46 of 47 participants completed the study, against a target of 25; one aborted session is excluded. Sessions "
    "took about four and a half minutes, there was one timeout in over a thousand decisions, and logging was "
    "complete. Compared with our proposal we shortened the session and lengthened the timer after piloting "
    "[CONFIRM reasons]. Consent was confirmed before every session, IDs are anonymous, and the debrief explains the "
    "planted errors [CONFIRM approval]. We analysed at the participant level with paired tests and Holm correction, "
    "as pre-registered in our report, plus logistic models with participant-clustered errors. (0:45)"))
sw = 2.55
stat(s, MX, 1.6, sw, str(smp["sessions_complete"]), "completed sessions (target 25); 1 aborted, excluded", color=B)
stat(s, MX + sw + 0.3, 1.6, sw, f"{smp['session_minutes']['median']:.1f} min", "median session; 12 scored trials each")
stat(s, MX, 3.3, sw, f"{dq['timeout_rate_pct']:.2f}%", "timeouts: 1 of 1,104 decision phases")
stat(s, MX + sw + 0.3, 3.3, sw, "100%", "sessions with all 12 trials and 3 TLX blocks logged", color=GOOD)
text(s, MX, 5.0, 2 * sw + 0.3, 1.8, [
    [("Sample: ", {"bold": True}), ("23 no trading · 12 occasional · 8 monthly+ · 3 not reported. "
                                    "[CONFIRM recruitment]", {})],
    [("Ethics: ", {"bold": True}), ("consent confirmed in-app; anonymous IDs; no money or personal data; debrief "
                                    "reveals the planted errors. [CONFIRM approval]", {})],
    [("Analysis: ", {"bold": True}), ("participant-level paired tests, Holm correction, cluster bootstrap CIs; "
                                      "logistic models with clustered SEs.", {})]], size=14, spacing=8)
rx = MX + 2 * sw + 0.9
text(s, rx, 1.6, W - MX - rx, 0.4, "Changes from the proposal after piloting", size=18, bold=True)
rows = [["Proposal (v2)", "What ran", "Why [CONFIRM]"],
        ["36 trials, 12 per condition", "12 trials, 4 per condition", "Keep the session short"],
        ["20 s per decision phase", "30 s per phase", "Pilot: 20 s too short to calculate"],
        ["3 practice trials + quiz", "1 practice trial, with feedback", "Shorter session"],
        ["Trust item after B and C", "Dropped", "Shorter questionnaire"],
        ["9 of 12 advice correct", "3 of 4 per block", "Same 75% advisor accuracy"]]
table(s, rx, 2.1, W - MX - rx, rows, [2.25, 2.1, 1.78], size=13, row_h=0.55, first_bold=False)
text(s, rx, 5.6, W - MX - rx, 1.2, "Settings were frozen before data collection: all 46 sessions ran protocol "
     "short-pilot-v1 with 30 s phases.", size=14, color=MUTED)

# ---------------------------------------------------------------- 6 result 1 accuracy
ab = sec["accuracy_B_minus_A"]; cb = sec["accuracy_C_minus_B"]
s = new_slide("Advice raises accuracy; the explanation adds little on average", 6, notes=(
    "Advice works on average. Before seeing advice everyone was around 46% accurate. After a recommendation, final "
    f"accuracy rose to {pct(bc['B']['final_accuracy'])}, and with an explanation to {pct(bc['C']['final_accuracy'])}. "
    f"The recommendation effect is significant (B minus A {ab['mean_diff']*100:+.1f} points, Holm p = "
    f"{ab['p_holm']:.3f}); the extra benefit of the explanation is not (Holm p = {cb['p_holm']:.2f}). Splitting by "
    "whether the advice was right shows why: with correct advice the explanation pushed accuracy to 80%, with wrong "
    "advice it dropped to 15%. Even the best human-AI team stayed below the advisor alone at 75%. (1:00)"))
image(s, FIGS / "fig1_accuracy_initial_final.png", MX, 1.5, w=6.0, h=4.3)
image(s, FIGS / "fig2_accuracy_by_advice_correctness.png", MX + 6.2, 1.5, w=6.0, h=4.3)
text(s, MX, 1.4, 6.0, 0.3, "Initial vs final accuracy", size=14, bold=True, color=MUTED)
text(s, MX + 6.2, 1.4, 6.0, 0.3, "Final accuracy by whether the advice was right", size=14, bold=True, color=MUTED)
box(s, MX, 5.95, W - 2 * MX, 0.85, fill=TINT)
text(s, MX + 0.3, 5.95, W - 2 * MX - 0.6, 0.85, [[
    ("B − A ", {"bold": True}), (f"{ab['mean_diff']*100:+.1f} pts, Holm p = {ab['p_holm']:.3f}   ·   ", {}),
    ("C − B ", {"bold": True}), (f"{cb['mean_diff']*100:+.1f} pts, Holm p = {cb['p_holm']:.2f}   ·   ", {}),
    ("Team ", {"bold": True}), ("61–64% < ", {}), ("advisor alone 75%", {"bold": True, "color": WARN})]], size=15, anchor=MSO_ANCHOR.MIDDLE)

# ---------------------------------------------------------------- 7 result 2 reliance
mc = R["mcnemar_adopt_wrong_C_vs_B"]; m2 = mod["M2_switch_to_advice"]["explanation_effect_when_advice_wrong"]
x4 = fac["risk_scenario_X4_final_violation"]
s = new_slide("Explanations made people follow wrong advice more", 7, notes=(
    "The explanation increased reliance in both directions. Among people who were initially right and then saw wrong "
    f"advice, {pct(rel['B']['harmful_switch']['rate'])} switched to it with a recommendation alone and "
    f"{pct(rel['C']['harmful_switch']['rate'])} with an explanation. Overall, "
    f"{pct(rel['C']['adopted_wrong_advice']['rate'])} of final answers followed wrong advice when it was explained. "
    f"The same participants compared in B and C: {mc['C_only']} followed the wrong advice only with the explanation, "
    f"{mc['B_only']} only without, exact p = {mc['exact_p']:.3f}. On the loss-cap error, {pct(x4['C'])} of explained "
    "answers broke the cap: the explanation discussed expected payoff and never mentioned the constraint. "
    "The interaction term itself is not significant, so we describe this as more reliance overall. (0:50)"))
image(s, FIGS / "fig3_switches.png", MX, 1.5, w=7.6, h=5.2)
rx = MX + 7.9
stat(s, rx, 1.55, W - MX - rx, pct(x4["C"]), "of final answers with an explanation broke the loss cap on the "
     f"cap-ignoring error (B {pct(x4['B'])}, A {pct(x4['A'])})", color=WARN, fill=TINT_WARN, h=1.6)
stat(s, rx, 3.35, W - MX - rx, f"{mc['C_only']} vs {mc['B_only']}", "participants who followed wrong advice only with "
     f"vs only without the explanation (paired, p = {mc['exact_p']:.3f})", color=C, fill=TINT_C, h=1.6)
stat(s, rx, 5.15, W - MX - rx, f"OR {m2['OR']:.1f}", "odds of switching to wrong advice with vs without the "
     f"explanation (95% CI {m2['OR_ci'][0]:.1f}–{m2['OR_ci'][1]:.1f})", color=INK, fill=TINT, h=1.6)

# ---------------------------------------------------------------- 8 result 3 workload & time
per = fac["tlx_period3_minus_period1"]; rt = oth["final_rt_C_minus_B"]
s = new_slide("Workload did not change; practice mattered more than advice", 8, notes=(
    f"Our primary outcome, workload, did not change: C minus B was {prim['mean_diff']:+.2f} points, 95% CI "
    f"{prim['ci95'][0]:.2f} to {prim['ci95'][1]:.2f}, p = {prim['p']:.2f}, so we can rule out anything larger than "
    "about two points on a 0-100 scale. No TLX subscale differed. What did reduce workload was practice: "
    f"{abs(per['mean_diff']):.1f} points lower in the third block than the first. The explanation added "
    f"{rt['mean_diff']:.2f} seconds to the final choice, which suggests people skimmed it rather than checked it. (0:50)"))
text(s, MX, 1.4, 6.0, 0.3, "Raw NASA-TLX by condition (primary outcome)", size=14, bold=True, color=MUTED)
text(s, MX + 6.2, 1.4, 6.0, 0.3, "Raw NASA-TLX by block position", size=14, bold=True, color=MUTED)
image(s, FIGS / "fig4_tlx.png", MX, 1.8, w=6.0, h=4.0)
image(s, FIGS / "fig7_tlx_by_block.png", MX + 6.2, 1.8, w=6.0, h=4.0)
box(s, MX, 5.95, W - 2 * MX, 0.85, fill=TINT)
text(s, MX + 0.3, 5.95, W - 2 * MX - 0.6, 0.85, [[
    ("Primary C − B: ", {"bold": True}), (f"{prim['mean_diff']:+.2f} pts [{prim['ci95'][0]:.2f}, {prim['ci95'][1]:.2f}], "
                                          f"p = {prim['p']:.2f}   ·   ", {}),
    ("Practice: ", {"bold": True}), (f"{per['mean_diff']:+.1f} pts, block 3 vs 1   ·   ", {}),
    ("Explanation time: ", {"bold": True}), (f"+{rt['mean_diff']:.2f} s", {})]],
    size=15, anchor=MSO_ANCHOR.MIDDLE)

# ---------------------------------------------------------------- 9 interaction factors
ef = {(d["error_type"], d["condition"]): d["mean"] for d in fac["error_type_final_accuracy"]}
s = new_slide("What drove performance and workload", 9, notes=(
    "The interaction factors that mattered were the correctness of the advice combined with whether it was "
    "explained, the type of error, and how much people deliberated. Most decisions took under five seconds. "
    "Participants who reported more effort were actually more accurate. Trading experience made no reliable "
    "difference. Error-type cells have about 15 participants each, so read them as descriptive. (0:35)"))
rows = [["Factor", "Effect", "Evidence"],
        ["Advice correctness × explanation", "Explanation helps on right advice, hurts on wrong",
         "Right: 72% → 80%  ·  wrong: 26% → 15% (B → C)"],
        ["Type of advice error", "Loss-cap error near-invisible when explained; any advice broke the odds error",
         f"Cap: B {pct(ef[('risk','B')])} vs C {pct(ef[('risk','C')])}  ·  odds: A {pct(ef[('probability','A')])} → "
         f"B/C {pct(ef[('probability','B')])}"],
        ["Practice (block position)", "Workload falls; accuracy does not change",
         f"TLX {per['mean_diff']:+.1f} pts; accuracy 55% / 59% / 57%"],
        ["Deliberation", "Most first choices were fast, often guesses",
         f"Median {fac['median_initial_rt_s']:.1f} s; {fac['participants_median_initial_rt_under_5s']} of 46 under 5 s"],
        ["Effort", "Those reporting more workload were more accurate",
         f"Spearman ρ = {fac['tlx_vs_final_accuracy_spearman']['rho']:.2f}, p = {fac['tlx_vs_final_accuracy_spearman']['p']:.2f}"],
        ["Trading experience", "No reliable moderation", "Interaction ORs ns (n = 43)"]]
fills = {(1, 1): TINT_C, (1, 2): TINT_C, (2, 1): TINT_WARN, (2, 2): TINT_WARN}
table(s, MX, 1.55, W - 2 * MX, rows, [3.2, 4.4, 4.53], size=14, row_h=0.68, fills=fills)
text(s, MX, 6.5, W - 2 * MX, 0.35, "Error-type cells hold about 15 participants each; treat them as descriptive.",
     size=12, color=MUTED)

# ---------------------------------------------------------------- 10 conclusion
s = new_slide("Better followers, not better checkers", 10, dark=True, notes=(
    "To sum up: advice improved accuracy at no workload cost, but a typical explanation made people better followers, "
    "not better checkers. We exceeded the 25-participant target. Our tool is ready to reuse, and for real products "
    "we'd recommend explanations that show the verification step, such as the worst-case loss against the cap, "
    "rather than justifying the answer. Scaling up needs hosting, attention checks and real incentives, and real "
    "markets have no known correct answer. The main limitations are the short session, quick guess-like decisions, "
    "and a mostly novice sample. Next we'd test verification-style explanations with longer sessions and incentives. "
    "Thank you. (0:40)"))
cols = [
    ("Objectives vs outcome", [
        [("RQ1 explanation: ", {"bold": True}), ("workload unchanged; no accuracy gain; more reliance on wrong advice", {})],
        [("RQ2 advice: ", {"bold": True}), ("+15 pts accuracy at no workload cost", {})],
        [("RQ3 experience: ", {"bold": True}), ("no reliable moderation", {})],
        [("Data: ", {"bold": True}), ("46 participants vs 25 targeted", {})]]),
    ("Deployability", [
        [("Tool: ", {"bold": True}), ("runs on any laptop; reusable for new advice designs", {})],
        [("Design rule: ", {"bold": True}), ("explanations should show the check (“worst loss 13 ≤ cap 15”), not justify", {})],
        [("Scaling: ", {"bold": True}), ("hosting, attention checks, incentives; real markets lack a known answer", {})]]),
    ("Limitations and next steps", [
        "12 trials; one planted error per assisted block",
        "Fast, often guessed choices; no-advice accuracy 46%",
        "Mostly novice convenience sample; no real money",
        [("Next: ", {"bold": True}), ("verification-style explanations, full 36-trial protocol, incentives, LLM advisor", {})]]),
]
cw = (W - 2 * MX - 2 * 0.35) / 3
for i, (head, items) in enumerate(cols):
    x = MX + i * (cw + 0.35)
    box(s, x, 1.55, cw, 4.3, fill="223040")
    text(s, x + 0.3, 1.8, cw - 0.6, 0.45, head, size=20, bold=True, color="FFFFFF")
    bullets(s, x + 0.3, 2.45, cw - 0.6, 3.3, items, size=15, color="E4EAEF", gap=9)
text(s, MX, 6.1, W - 2 * MX, 0.6, "An explanation is not a safety feature by default: here it made people more "
     "confident followers, not better checkers.", size=18, italic=True, color="FFFFFF")

# ---------------------------------------------------------------- backups
def backup(title, n, notes=""):
    s = new_slide(title, n, notes=notes)
    text(s, W - MX - 1.6, 0.2, 1.6, 0.25, "BACKUP", size=11, bold=True, color=MUTED, align=PP_ALIGN.RIGHT)
    return s


def fp(v):
    return "< .001" if v < 0.001 else f"{v:.3f}"


def fmt_c(name, d, holm=None):
    return [name, f"{d['mean_diff']:+.3f}", f"[{d['ci95'][0]:.3f}, {d['ci95'][1]:.3f}]", fp(d['p']),
            "—" if holm is None else f"{holm:.3f}", f"{d['d_z']:.2f}"]


s = backup("All pre-registered contrasts", 11)
rows = [["Contrast (participant level, n = 46)", "Mean diff", "95% CI", "p", "Holm p", "d_z"],
        fmt_c("Primary: Raw TLX, C − B", prim),
        fmt_c("Final accuracy, C − B", sec["accuracy_C_minus_B"], sec["accuracy_C_minus_B"]["p_holm"]),
        fmt_c("Raw TLX, B − A", sec["tlx_B_minus_A"], sec["tlx_B_minus_A"]["p_holm"]),
        fmt_c("Final accuracy, B − A", sec["accuracy_B_minus_A"], sec["accuracy_B_minus_A"]["p_holm"]),
        fmt_c("Final accuracy, C − A (exploratory)", oth["accuracy_C_minus_A"]),
        fmt_c("Raw TLX, C − A (exploratory)", oth["tlx_C_minus_A"]),
        fmt_c("Final-choice time (s), C − B (exploratory)", oth["final_rt_C_minus_B"]),
        fmt_c("Raw TLX, block 3 − block 1 (exploratory)", per)]
table(s, MX, 1.55, W - 2 * MX, rows, [4.6, 1.4, 2.4, 1.2, 1.2, 1.33], size=14, row_h=0.52)
text(s, MX, 6.4, W - 2 * MX, 0.4, "Accuracy differences are proportions (0.147 = 14.7 points). Paired t-tests; Holm "
     "correction over the declared secondary family; bootstrap CIs agree (results.json).", size=12, color=MUTED)

s = backup("Logistic models with participant-clustered standard errors", 12)
def mrows(key, keep):
    out = []
    for t in mod[key]["terms"]:
        if t["term"] in keep:
            out.append([t["term"], f"{t['OR']:.2f}", f"[{t['OR_lo']:.2f}, {t['OR_hi']:.2f}]", fp(t['p'])])
    return out
rows = [["Term", "Odds ratio", "95% CI", "p"],
        [[("M1 final correct ~ condition + block + scenario", {"bold": True, "color": C})], "", "", ""],
        *mrows("M1_final_correct", ["cond[B]", "cond[C]", "period[2]", "period[3]"]),
        [[("M2 switch to advice ~ explanation × advice wrong + block (n = 202)", {"bold": True, "color": C})], "", "", ""],
        *mrows("M2_switch_to_advice", ["explanation(C)", "advice_wrong", "explanation x advice_wrong"]),
        ["explanation, when advice wrong", f"{m2['OR']:.2f}", f"[{m2['OR_ci'][0]:.2f}, {m2['OR_ci'][1]:.2f}]", f"{m2['p']:.3f}"],
        [[("M3 final correct ~ condition × experienced (n = 43)", {"bold": True, "color": C})], "", "", ""],
        *mrows("M3_experience_moderation", ["cond[B] x experienced", "cond[C] x experienced"])]
table(s, MX, 1.5, W - 2 * MX, rows, [6.6, 1.8, 2.3, 1.43], size=13, row_h=0.36, first_bold=False)

s = backup("Workload subscales and decision time", 13)
image(s, FIGS / "fig5_tlx_subscales.png", MX, 1.5, w=6.0, h=4.9)
image(s, FIGS / "fig6_final_rt.png", MX + 6.2, 1.5, w=6.0, h=4.9)
text(s, MX, 6.5, W - 2 * MX, 0.35, "No subscale differed by condition (all Friedman p > .10). Final-choice time: "
     "participant medians.", size=12, color=MUTED)

s = backup("Final accuracy on each planted-error scenario", 14)
image(s, FIGS / "fig8_error_types.png", MX + 1.5, 1.5, w=W - 2 * MX - 3, h=5.0)

prs.save(OUT)
print("Wrote", OUT, "with", len(prs.slides), "slides")
