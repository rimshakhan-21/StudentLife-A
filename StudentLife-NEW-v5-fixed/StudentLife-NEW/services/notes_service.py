import re
import unicodedata
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.lib import colors
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import HRFlowable, Paragraph, SimpleDocTemplate, Spacer

from services import ai_service
from services.ai_service import AIError

NOTE_STYLES = {
    "detailed": ("Detailed Notes", "Write comprehensive, well-structured notes. Cover every important section in depth with headings and subheadings, definitions, key concepts, examples, important points and a closing summary."),
    "short": ("Short Notes", "Write concise short notes: headings, one-line definitions and the most important points only. Keep it compact, about one page."),
    "revision": ("Quick Revision Notes", "Write ultra-compact quick revision notes: bullet lists, key terms, formulas or rules, mnemonics where helpful, and a 'Remember this' box at the end."),
    "exam": ("Exam-Oriented Notes", "Write exam-oriented notes: likely exam questions, must-know definitions, points worth marks, comparisons in lists, common mistakes, and a short last-minute checklist."),
    "qa": ("Question and Answer Notes", "Write notes as question and answer pairs. Format each as '**Q:** question' followed by '**A:** answer'. Group them under headings and include definition and example questions."),
}

TOPIC_MODE_LIMIT = 200


def build_prompt(source, style, title, document_based):
    label, instruction = NOTE_STYLES[style]
    if document_based:
        rule = (
            "Use ONLY information found in the SOURCE below. Do not add facts, examples or definitions that "
            "are not supported by it. If something you would normally include (such as an example) is absent "
            "from the SOURCE, skip it or write 'Not covered in the source.'"
        )
        source_block = f"SOURCE ({title}):\n{source}"
    else:
        rule = "The input below is a short topic. Use accurate, standard textbook knowledge."
        source_block = f"TOPIC: {source}"
    return f"""Create study notes. Style: {label}.
{instruction}

{rule}

Formatting: Markdown only. Use '#' for the title, '##' and '###' for headings, '-' for bullet points, **bold** for key terms. Include a 'Summary' section where appropriate. Do not wrap the answer in code fences.

{source_block}"""


def generate_notes(source, style, title, max_chars):
    if style not in NOTE_STYLES:
        raise AIError("Unknown note style.")
    source = source.strip()
    if not source:
        raise AIError("There is no text to create notes from.")
    document_based = len(source) >= TOPIC_MODE_LIMIT
    source, truncated = ai_service.source_limit_note(source, max_chars)
    content = ai_service.generate_text(
        build_prompt(source, style, title, document_based),
        "You are LearnMate, an accurate study-notes writer for college students.",
        temperature=0.3,
    )
    content = re.sub(r"^```(?:markdown|md)?\s*|\s*```$", "", content.strip())
    if len(content) < 80:
        raise AIError("The AI returned notes that were too short to use. Please try again.")
    if truncated:
        content += "\n\n> Note: the source was very long, so only the first part was used."
    return content


_FONT_CACHE = {}


def _font_names():
    if "fonts" in _FONT_CACHE:
        return _FONT_CACHE["fonts"]
    candidates = [
        ("C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/arialbd.ttf"),
        ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
        ("/System/Library/Fonts/Supplemental/Arial.ttf", "/System/Library/Fonts/Supplemental/Arial Bold.ttf"),
    ]
    try:
        import matplotlib

        base = Path(matplotlib.get_data_path()) / "fonts" / "ttf"
        candidates.append((str(base / "DejaVuSans.ttf"), str(base / "DejaVuSans-Bold.ttf")))
    except ImportError:
        pass
    for regular, bold in candidates:
        if Path(regular).exists() and Path(bold).exists():
            pdfmetrics.registerFont(TTFont("NotesFont", regular))
            pdfmetrics.registerFont(TTFont("NotesFont-Bold", bold))
            pdfmetrics.registerFontFamily("NotesFont", normal="NotesFont", bold="NotesFont-Bold", italic="NotesFont", boldItalic="NotesFont-Bold")
            _FONT_CACHE["fonts"] = ("NotesFont", "NotesFont-Bold", True)
            return _FONT_CACHE["fonts"]
    _FONT_CACHE["fonts"] = ("Helvetica", "Helvetica-Bold", False)
    return _FONT_CACHE["fonts"]


def _prepare(text, unicode_ok):
    text = text.replace("\u2022", "-").replace("\u2192", "->")
    if not unicode_ok:
        text = unicodedata.normalize("NFKD", text).encode("latin-1", "ignore").decode("latin-1")
    text = escape(text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)
    text = re.sub(r"(?<!\*)\*(?!\s)(.+?)(?<!\s)\*(?!\*)", r"\1", text)
    return re.sub(r"`([^`]+)`", r"<font face='Courier'>\1</font>", text)


def notes_to_pdf(title, markdown):
    regular, bold, unicode_ok = _font_names()
    palette = {"navy": colors.HexColor("#2B2F4A"), "periwinkle": colors.HexColor("#7A6BC9"), "sky": colors.HexColor("#A8D6EF")}
    base = getSampleStyleSheet()
    body = ParagraphStyle("body", parent=base["BodyText"], fontName=regular, fontSize=10.5, leading=15, textColor=palette["navy"])
    styles = {
        1: ParagraphStyle("h1", parent=body, fontName=bold, fontSize=20, leading=25, textColor=palette["periwinkle"], spaceAfter=8),
        2: ParagraphStyle("h2", parent=body, fontName=bold, fontSize=14.5, leading=19, textColor=palette["periwinkle"], spaceBefore=10, spaceAfter=4),
        3: ParagraphStyle("h3", parent=body, fontName=bold, fontSize=12, leading=16, spaceBefore=6, spaceAfter=2),
    }
    bullet = ParagraphStyle("bullet", parent=body, leftIndent=16, bulletIndent=5, spaceAfter=2)
    quote = ParagraphStyle("quote", parent=body, leftIndent=12, textColor=colors.HexColor("#555555"))

    story = [Paragraph(_prepare(title, unicode_ok), styles[1]), HRFlowable(width="100%", color=palette["sky"], thickness=1.2), Spacer(1, 6)]
    for raw in markdown.splitlines():
        line = raw.rstrip()
        if not line.strip():
            story.append(Spacer(1, 4))
            continue
        heading = re.match(r"^(#{1,6})\s+(.*)", line)
        if heading:
            level = min(len(heading.group(1)), 3)
            if level == 1 and heading.group(2).strip().lower() == title.strip().lower():
                continue
            story.append(Paragraph(_prepare(heading.group(2), unicode_ok), styles[level]))
        elif re.match(r"^\s*[-*+]\s+", line):
            indent = len(line) - len(line.lstrip())
            style = ParagraphStyle("b2", parent=bullet, leftIndent=16 + min(indent, 8) * 3)
            story.append(Paragraph(_prepare(re.sub(r"^\s*[-*+]\s+", "", line), unicode_ok), style, bulletText="-"))
        elif re.match(r"^\s*\d+[.)]\s+", line):
            number = re.match(r"^\s*(\d+)[.)]\s+(.*)", line)
            story.append(Paragraph(_prepare(number.group(2), unicode_ok), bullet, bulletText=f"{number.group(1)}."))
        elif line.startswith(">"):
            story.append(Paragraph(_prepare(line.lstrip("> "), unicode_ok), quote))
        elif re.match(r"^\s*(-{3,}|_{3,})\s*$", line):
            story.append(HRFlowable(width="100%", color=palette["sky"]))
        else:
            story.append(Paragraph(_prepare(line, unicode_ok), body))

    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm, topMargin=18 * mm, bottomMargin=18 * mm, title=title, author="StudentLife AI")

    def footer(canvas, document):
        canvas.saveState()
        canvas.setFont(regular, 8)
        canvas.setFillColor(colors.HexColor("#7A6BC9"))
        canvas.drawString(20 * mm, 10 * mm, "StudentLife AI - LearnMate Notes")
        canvas.drawRightString(A4[0] - 20 * mm, 10 * mm, f"Page {document.page}")
        canvas.restoreState()

    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    buffer.seek(0)
    return buffer
