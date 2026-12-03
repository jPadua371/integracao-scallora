"""Renderização PDF desacoplada do ORM e dos endpoints HTTP."""
from decimal import Decimal, InvalidOperation
from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    HRFlowable,
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


STATUS_LABELS = {
    "available": "Disponível",
    "no_data": "Sem dados no período",
    "undefined": "Não calculável (denominador zero)",
    "insufficient_data": "Dados insuficientes",
}


def _safe_text(value):
    """Escapa markup e limita o texto aos caracteres WinAnsi do PDF padrão."""
    value = str(value or "")
    value = value.encode("cp1252", errors="replace").decode("cp1252")
    return escape(value).replace("\n", "<br/>")


def _format_number(value, places=2):
    try:
        number = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        return "—"
    rendered = f"{number:,.{places}f}"
    return rendered.replace(",", "X").replace(".", ",").replace("X", ".")


def format_metric_value(metric):
    if metric.get("status") != "available" or metric.get("value") is None:
        return "—"
    unit = metric.get("unit")
    if unit == "currency":
        return f"R$ {_format_number(metric['value'])}"
    if unit == "percent":
        return f"{_format_number(metric['value'])}%"
    if unit == "count":
        return _format_number(metric["value"], places=0)
    return _format_number(metric["value"])


def render_report_pdf(*, user_name, user_email, period_label, start_date, end_date,
                      platform, niche, metrics, generated_at):
    """Gera bytes PDF; valores e estados devem vir do catálogo central Avançado."""
    buffer = BytesIO()
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(
        name="ScalloraTitle", parent=styles["Title"], fontName="Helvetica-Bold",
        fontSize=19, leading=23, textColor=colors.HexColor("#163B63"), alignment=TA_LEFT,
        spaceAfter=4 * mm,
    ))
    styles.add(ParagraphStyle(
        name="ScalloraSection", parent=styles["Heading2"], fontName="Helvetica-Bold",
        fontSize=12, leading=15, textColor=colors.HexColor("#176B57"), spaceBefore=3 * mm,
        spaceAfter=2 * mm,
    ))
    styles.add(ParagraphStyle(
        name="ScalloraBody", parent=styles["BodyText"], fontName="Helvetica",
        fontSize=9, leading=13, textColor=colors.HexColor("#263445"), spaceAfter=1.2 * mm,
    ))
    styles.add(ParagraphStyle(
        name="ScalloraSmall", parent=styles["BodyText"], fontName="Helvetica",
        fontSize=8, leading=11, textColor=colors.HexColor("#5A6673"),
    ))
    styles.add(ParagraphStyle(
        name="ScalloraValue", parent=styles["Heading2"], fontName="Helvetica-Bold",
        fontSize=15, leading=18, textColor=colors.HexColor("#163B63"), spaceAfter=1 * mm,
    ))

    doc = SimpleDocTemplate(
        buffer, pagesize=A4, rightMargin=18 * mm, leftMargin=18 * mm,
        topMargin=17 * mm, bottomMargin=17 * mm,
        title="Relatório de métricas — Scallora",
        author="Scallora",
        subject="Relatório configurável da tela Avançado",
    )
    story = [
        Paragraph("Scallora", styles["ScalloraTitle"]),
        Paragraph("Relatório de métricas avançadas", styles["Heading2"]),
        Paragraph(
            "Documento gerado a partir do mesmo catálogo e da mesma fachada de métricas da tela Avançado.",
            styles["ScalloraBody"],
        ),
        Spacer(1, 2 * mm),
        HRFlowable(width="100%", thickness=0.8, color=colors.HexColor("#CBD5E1")),
        Spacer(1, 3 * mm),
    ]

    metadata_rows = [
        [Paragraph("<b>Usuário</b>", styles["ScalloraSmall"]), Paragraph(_safe_text(user_name), styles["ScalloraBody"])],
        [Paragraph("<b>E-mail</b>", styles["ScalloraSmall"]), Paragraph(_safe_text(user_email or "Não informado"), styles["ScalloraBody"])],
        [Paragraph("<b>Recorte</b>", styles["ScalloraSmall"]), Paragraph(_safe_text(period_label), styles["ScalloraBody"])],
        [Paragraph("<b>Período</b>", styles["ScalloraSmall"]), Paragraph(f"{start_date:%d/%m/%Y} a {end_date:%d/%m/%Y}", styles["ScalloraBody"])],
        [Paragraph("<b>Plataforma</b>", styles["ScalloraSmall"]), Paragraph(_safe_text(platform or "Todas as plataformas"), styles["ScalloraBody"])],
        [Paragraph("<b>Nicho</b>", styles["ScalloraSmall"]), Paragraph(_safe_text(niche or "Todos os nichos"), styles["ScalloraBody"])],
        [Paragraph("<b>Gerado em</b>", styles["ScalloraSmall"]), Paragraph(_safe_text(generated_at), styles["ScalloraBody"])],
    ]
    metadata = Table(metadata_rows, colWidths=[30 * mm, 140 * mm], hAlign="LEFT")
    metadata.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F1F5F9")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 7),
        ("RIGHTPADDING", (0, 0), (-1, -1), 7),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LINEBELOW", (0, 0), (-1, -1), 0.25, colors.HexColor("#DCE3EA")),
    ]))
    story.extend([metadata, Spacer(1, 5 * mm), Paragraph("Métricas selecionadas", styles["ScalloraSection"])])

    if not metrics:
        story.append(Paragraph("Nenhuma métrica foi selecionada.", styles["ScalloraBody"]))

    for metric in metrics:
        label = _safe_text(metric.get("full_name") or metric.get("label") or metric.get("key"))
        status = metric.get("status") or "insufficient_data"
        status_label = STATUS_LABELS.get(status, "Dados insuficientes")
        value = _safe_text(format_metric_value(metric))
        pieces = [
            Paragraph(f"{label} — {value}", styles["ScalloraValue"]),
            Paragraph(f"<b>Estado:</b> {_safe_text(status_label)}", styles["ScalloraSmall"]),
        ]
        explanation = metric.get("help") or metric.get("explanation") or ""
        if explanation:
            pieces.append(Paragraph(_safe_text(explanation), styles["ScalloraBody"]))
        formula = metric.get("formula") or metric.get("formula_help") or ""
        if formula:
            pieces.append(Paragraph(f"<b>Fórmula/regra:</b> {_safe_text(formula)}", styles["ScalloraSmall"]))
        source = metric.get("source") or ""
        if source:
            pieces.append(Paragraph(f"<b>Fonte:</b> {_safe_text(source)}", styles["ScalloraSmall"]))
        limitation = metric.get("limitation") or ""
        if limitation:
            pieces.append(Paragraph(f"<b>Limitação:</b> {_safe_text(limitation)}", styles["ScalloraSmall"]))
        story.append(KeepTogether(pieces))
        story.append(Spacer(1, 3 * mm))
        story.append(HRFlowable(width="100%", thickness=0.35, color=colors.HexColor("#E2E8F0")))
        story.append(Spacer(1, 2 * mm))

    story.append(Spacer(1, 4 * mm))
    story.append(Paragraph(
        "Valores indisponíveis são apresentados como traço (—), sem serem convertidos em zero. "
        "Os indicadores mantêm as fontes, fórmulas e limitações do catálogo da tela Avançado. "
        "O resultado operacional do ROI Manager não deve ser interpretado como lucro líquido consolidado.",
        styles["ScalloraSmall"],
    ))

    def draw_page(canvas, document):
        canvas.saveState()
        width, height = A4
        canvas.setStrokeColor(colors.HexColor("#DCE3EA"))
        canvas.line(18 * mm, 12 * mm, width - 18 * mm, 12 * mm)
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(colors.HexColor("#64748B"))
        canvas.drawString(18 * mm, 8 * mm, "Scallora · Relatório privado")
        canvas.drawRightString(width - 18 * mm, 8 * mm, f"Página {document.page}")
        canvas.restoreState()

    doc.build(story, onFirstPage=draw_page, onLaterPages=draw_page)
    return buffer.getvalue()
