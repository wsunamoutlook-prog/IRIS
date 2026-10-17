"""Render the one-page Spradlin concept note without a local TeX installation.

The editable Overleaf source is AImplitude_Spradlin_brief.tex. This PDF is a
content-matched local preview because Tectonic cannot fetch its missing bundle
in the current offline environment.
"""

from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    Flowable,
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
)


HERE = Path(__file__).resolve().parent
OUTPUT = HERE.parents[1] / "output" / "pdf" / "AImplitude_Spradlin_brief.pdf"
OUTPUT.parent.mkdir(parents=True, exist_ok=True)

pdfmetrics.registerFont(
    TTFont("STIXText", "/System/Library/Fonts/Supplemental/STIXTwoText.ttf")
)
pdfmetrics.registerFont(
    TTFont("TimesNewRoman", "/System/Library/Fonts/Supplemental/Times New Roman.ttf")
)
pdfmetrics.registerFont(
    TTFont("TimesNewRoman-Bold", "/System/Library/Fonts/Supplemental/Times New Roman Bold.ttf")
)
pdfmetrics.registerFont(
    TTFont("TimesNewRoman-Italic", "/System/Library/Fonts/Supplemental/Times New Roman Italic.ttf")
)
pdfmetrics.registerFont(
    TTFont("TimesNewRoman-BoldItalic", "/System/Library/Fonts/Supplemental/Times New Roman Bold Italic.ttf")
)
pdfmetrics.registerFontFamily(
    "TimesNewRoman", normal="TimesNewRoman", bold="TimesNewRoman-Bold",
    italic="TimesNewRoman-Italic", boldItalic="TimesNewRoman-BoldItalic",
)
pdfmetrics.registerFont(
    TTFont("Arial", "/System/Library/Fonts/Supplemental/Arial.ttf")
)
pdfmetrics.registerFont(
    TTFont("Arial-Bold", "/System/Library/Fonts/Supplemental/Arial Bold.ttf")
)

BLUE = colors.HexColor("#1E49A5")
GREEN = colors.HexColor("#1B6949")
RED = colors.HexColor("#A73A32")
INK = colors.HexColor("#212B36")
MUTED = colors.HexColor("#5B6774")


class WorkflowFigure(Flowable):
    def __init__(self):
        super().__init__()
        self.width = 500
        self.height = 178

    def draw(self):
        c = self.canv

        def label(text, x, y, color):
            c.setFillColor(color)
            c.setFont("Arial-Bold", 9.1)
            c.drawString(x, y, text)

        def box(x, y, w, h, edge, heading, lines):
            c.setStrokeColor(edge)
            c.setLineWidth(1.0)
            c.roundRect(x, y, w, h, 6, fill=0, stroke=1)
            c.setFillColor(INK)
            c.setFont("Arial-Bold", 8.1)
            c.drawCentredString(x + w / 2, y + h - 16, heading)
            c.setFont("Arial", 7.6)
            for index, line in enumerate(lines):
                c.drawCentredString(x + w / 2, y + h - 30 - index * 10, line)

        def arrow(points):
            c.setStrokeColor(INK)
            c.setFillColor(INK)
            c.setLineWidth(0.75)
            p = c.beginPath()
            p.moveTo(*points[0])
            for point in points[1:]:
                p.lineTo(*point)
            c.drawPath(p)
            x0, y0 = points[-2]
            x1, y1 = points[-1]
            if abs(x1 - x0) >= abs(y1 - y0):
                sign = 1 if x1 > x0 else -1
                head = [(x1, y1), (x1 - 5 * sign, y1 + 2.4),
                        (x1 - 5 * sign, y1 - 2.4)]
            else:
                sign = 1 if y1 > y0 else -1
                head = [(x1, y1), (x1 - 2.4, y1 - 5 * sign),
                        (x1 + 2.4, y1 - 5 * sign)]
            p = c.beginPath()
            p.moveTo(*head[0])
            p.lineTo(*head[1])
            p.lineTo(*head[2])
            p.close()
            c.drawPath(p, fill=1, stroke=0)

        label("AI proposal and feedback", 0, 163, BLUE)
        label("Deterministic pipeline", 130, 76, GREEN)

        top_y, bottom_y, top_h, bottom_h = 99, 6, 47, 48
        box(0, top_y, 140, top_h, BLUE, "1. Candidate proposal",
            ["states, masses,", "correlated F for p and n"])
        box(180, top_y, 140, top_h, BLUE, "2. Search memory",
            ["amplitudes, failures,", "predictions"])
        box(360, top_y, 140, top_h, BLUE, "3. Strategy update",
            ["choose the next", "candidate"])

        box(0, bottom_y, 110, bottom_h, GREEN, "4. On-shell checks",
            ["full amplitude,", "poles, locality"])
        box(130, bottom_y, 110, bottom_h, GREEN, "5. Observable map",
            ["NR matching,", "nucleus and halo"])
        box(260, bottom_y, 110, bottom_h, RED, "6. Data comparison",
            ["LZ spectrum and", "external tests"])
        box(390, bottom_y, 110, bottom_h, GREEN, "7. Interpretation",
            ["cross-channel", "implications"])

        arrow([(70, top_y), (70, bottom_y + bottom_h)])
        arrow([(110, 30), (130, 30)])
        arrow([(240, 30), (260, 30)])
        arrow([(370, 30), (390, 30)])
        arrow([(445, bottom_y + bottom_h), (445, 69),
               (250, 69), (250, top_y)])
        arrow([(320, 122), (360, 122)])
        arrow([(430, top_y + top_h), (430, 153),
               (70, 153), (70, top_y + top_h)])


title = ParagraphStyle(
    "title", fontName="Arial-Bold", fontSize=14.2, leading=17,
    textColor=INK, alignment=TA_CENTER, spaceAfter=3
)
subtitle = ParagraphStyle(
    "subtitle", fontName="Arial", fontSize=8.6, leading=11,
    textColor=MUTED, alignment=TA_CENTER, spaceAfter=10
)
body = ParagraphStyle(
    "body", fontName="TimesNewRoman", fontSize=10.0, leading=13.25,
    textColor=INK, spaceAfter=7.5
)
equation = ParagraphStyle(
    "equation", fontName="STIXText", fontSize=12.2, leading=16,
    textColor=INK, alignment=TA_CENTER, spaceAfter=9
)
caption = ParagraphStyle(
    "caption", fontName="Arial", fontSize=7.2, leading=9,
    textColor=MUTED, alignment=TA_CENTER, spaceAfter=8
)
references = ParagraphStyle(
    "references", fontName="Arial", fontSize=7.3, leading=10,
    textColor=MUTED
)

story = [
    Paragraph(
        "AImplitude: from on-shell amplitudes to testable dark-matter hypotheses",
        title,
    ),
    Paragraph("A one-page research question for discussion", subtitle),
    Paragraph(
        "<b>Motivation and empirical target.</b> We want to move beyond AI "
        "demonstrations on known calculations and ask whether an agent can "
        "propose a <i>new, falsifiable scattering mechanism</i>. LZ has reported "
        "one nuclear-recoil candidate at 248 ± 23 (stat) ± 23 (sys) keV; "
        "its global background-only tension is 2.6σ for the collaboration's "
        "tested hypotheses. This is a timely test case, not an established "
        "dark-matter signal.",
        body,
    ),
    Paragraph(
        "<b>Starting theory space.</b> For massive spin-1/2 dark states and "
        "N = p, n, let C = (χ<sub>i</sub>N → χ<sub>j</sub>N). We write the "
        "spin-resolved 2-to-2 amplitude as",
        body,
    ),
    Paragraph(
        "M<sub>C</sub>(s,t) = Σ<sub>a=1</sub><super>16</super> "
        "F<sub>a</sub><super>C</super>(s,t) A<sub>a</sub><super>C</super>.",
        equation,
    ),
    Paragraph(
        "The generic spin structures specify kinematics; they do not determine "
        "the dynamical functions. An agent would propose a <i>finite, correlated</i> "
        "coefficient vector rather than sixteen arbitrary functions or a fixed "
        "list of familiar interactions. The framework includes local contacts, "
        "physical exchange poles, and constrained loop cuts; the first search "
        "uses only a certified finite slice. Deterministic checks test full-amplitude "
        "regularity, locality or factorization as appropriate, channel relations, "
        "and perturbative unitarity in a stated domain. This alone does not prove "
        "UV completeness.",
        body,
    ),
    Spacer(1, 3),
    WorkflowFigure(),
    Paragraph(
        "Proposed workflow, not a claim that every module is implemented.",
        caption,
    ),
    Paragraph(
        "<b>The unresolved physics question.</b> A candidate amplitude can be "
        "mapped through nonrelativistic matching, nuclear responses, the halo "
        "distribution, and detector response to an event spectrum. But at the "
        "low momentum transfers of direct detection, could this wash out the "
        "analytic and spin information that motivated an amplitude-first search? "
        "A single DM-nucleon channel also cannot uniquely identify a mediator or "
        "electroweak multiplet. We would report a validated amplitude class "
        "and a discriminating prediction first, and claim a specific microscopic "
        "interpretation only after related channels pass independent checks.",
        body,
    ),
    Paragraph(
        "<b>Advice sought.</b> (1) Are 2-to-2 on-shell consistency conditions enough "
        "to define a useful finite search, or should cross-channel and higher-point "
        "consistency enter at the outset? (2) Is LZ nuclear recoil informative "
        "for this purpose, or would a collider, precision, or cosmological "
        "observable retain more of the amplitude's physical structure?",
        body,
    ),
    Paragraph(
        'Context: <link href="https://arxiv.org/abs/1709.04891" color="#1E49A5">'
        "Arkani-Hamed–Huang–Huang</link>; "
        '<link href="https://arxiv.org/abs/2008.09652" color="#1E49A5">'
        "Durieux et al.</link>; "
        '<link href="https://arxiv.org/abs/2609.02823" color="#1E49A5">'
        "LZ extended-recoil search</link>.",
        references,
    ),
]

doc = SimpleDocTemplate(
    str(OUTPUT), pagesize=A4,
    leftMargin=44, rightMargin=44, topMargin=36, bottomMargin=34,
    title="AImplitude: a research question for Professor Spradlin",
    author="Wenrong Sun",
)
doc.build(story)
print(OUTPUT)
