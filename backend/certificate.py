"""Certificate PDF generator using ReportLab.

Generates an elegant editorial-style completion certificate.
"""
import io
from datetime import datetime, timezone
from reportlab.lib.pagesizes import landscape, A4
from reportlab.lib.colors import HexColor
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

BORDEAUX = HexColor("#8B1E41")
INK = HexColor("#1A1A1A")
INK_2 = HexColor("#4A4A4A")
BONE = HexColor("#FDFBF7")
BORDER = HexColor("#E2D9D0")
WARM = HexColor("#D97757")


def build_certificate_pdf(
    learner_name: str,
    course_title: str,
    course_level: str,
    course_dialect: str,
    teacher_name: str,
    completion_date_iso: str,
    lessons_completed: int,
    xp_earned: int,
) -> bytes:
    buf = io.BytesIO()
    W, H = landscape(A4)  # 842 x 595
    c = canvas.Canvas(buf, pagesize=landscape(A4))

    # Background
    c.setFillColor(BONE)
    c.rect(0, 0, W, H, fill=1, stroke=0)

    # Outer border
    c.setStrokeColor(BORDER)
    c.setLineWidth(2)
    c.rect(30, 30, W - 60, H - 60, fill=0)

    # Inner accent line
    c.setStrokeColor(BORDEAUX)
    c.setLineWidth(0.5)
    c.rect(45, 45, W - 90, H - 90, fill=0)

    # Header eyebrow
    c.setFillColor(BORDEAUX)
    c.setFont("Helvetica-Bold", 10)
    eyebrow = "CERTIFICAT · BONJOUR LMS"
    c.drawCentredString(W / 2, H - 90, eyebrow)

    # Big title
    c.setFillColor(INK)
    try:
        c.setFont("Times-Italic", 46)
    except Exception:
        c.setFont("Helvetica-Oblique", 46)
    c.drawCentredString(W / 2, H - 150, "Certificat d'Accomplissement")

    # Subtitle
    c.setFillColor(INK_2)
    c.setFont("Helvetica", 12)
    c.drawCentredString(W / 2, H - 178, "Ce document atteste que")

    # Learner name (hero)
    c.setFillColor(BORDEAUX)
    try:
        c.setFont("Times-Bold", 34)
    except Exception:
        c.setFont("Helvetica-Bold", 34)
    c.drawCentredString(W / 2, H - 225, learner_name)

    # A short flourish line under the name
    c.setStrokeColor(WARM)
    c.setLineWidth(1)
    line_y = H - 240
    c.line(W / 2 - 90, line_y, W / 2 + 90, line_y)

    # Body
    c.setFillColor(INK_2)
    c.setFont("Helvetica", 12)
    c.drawCentredString(W / 2, H - 275, "a complété avec succès le cours de français")

    # Course title
    c.setFillColor(INK)
    try:
        c.setFont("Times-Italic", 22)
    except Exception:
        c.setFont("Helvetica-Oblique", 22)
    c.drawCentredString(W / 2, H - 310, f"« {course_title} »")

    # Course meta
    dialect_label = {
        "quebec": "français québécois",
        "european": "français européen",
        "both": "français standard",
    }.get(course_dialect, "français")
    c.setFillColor(INK_2)
    c.setFont("Helvetica", 12)
    c.drawCentredString(
        W / 2, H - 340,
        f"Niveau CEFR {course_level} · {dialect_label} · enseigné par {teacher_name}",
    )

    # Stats row
    c.setFont("Helvetica-Bold", 11)
    stats_y = H - 400
    stat_gap = 200
    center = W / 2
    labels = [
        (str(lessons_completed), "leçons complétées"),
        (str(xp_earned), "XP accumulés"),
        (_fmt_date(completion_date_iso), "date"),
    ]
    positions = [center - stat_gap, center, center + stat_gap]
    for (val, label), x in zip(labels, positions):
        c.setFillColor(BORDEAUX)
        c.setFont("Helvetica-Bold", 22)
        c.drawCentredString(x, stats_y, val)
        c.setFillColor(INK_2)
        c.setFont("Helvetica", 9)
        c.drawCentredString(x, stats_y - 16, label.upper())

    # Signature area
    sig_y = 90
    c.setStrokeColor(INK)
    c.setLineWidth(0.5)
    c.line(W / 2 - 200, sig_y, W / 2 - 60, sig_y)
    c.line(W / 2 + 60, sig_y, W / 2 + 200, sig_y)

    c.setFillColor(INK_2)
    c.setFont("Helvetica", 9)
    c.drawCentredString(W / 2 - 130, sig_y - 12, teacher_name.upper())
    c.drawCentredString(W / 2 - 130, sig_y - 24, "Enseignant")
    c.drawCentredString(W / 2 + 130, sig_y - 12, "BONJOUR")
    c.drawCentredString(W / 2 + 130, sig_y - 24, "Plateforme")

    # Corner brand
    c.setFillColor(BORDEAUX)
    c.setFont("Helvetica-Bold", 16)
    c.drawString(60, H - 60, "B.")
    c.setFillColor(INK_2)
    c.setFont("Helvetica", 8)
    c.drawString(75, H - 60, "Bonjour LMS")

    c.showPage()
    c.save()
    return buf.getvalue()


def _fmt_date(iso: str) -> str:
    try:
        dt = datetime.fromisoformat(iso.replace("Z", "+00:00"))
        return dt.strftime("%d %b %Y")
    except Exception:
        return iso[:10]
