# app/services/pdf_service.py
import io
import base64
from datetime import datetime, timezone
from reportlab.lib.pagesizes import A4
from reportlab.lib.colors import HexColor
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Image, Table, TableStyle,
    PageBreak, HRFlowable
)
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from app.services.analytics_service import (
    get_user_events_range, generate_elbow_chart, generate_pca_chart,
    generate_cluster_distribution_chart, generate_weekly_trend_chart,
    generate_hourly_heatmap_chart, generate_regression_chart
)
from app.services.ml_service import (
    extract_features, calculate_elbow, apply_kmeans, apply_pca, get_smart_categories
)


async def generate_weekly_pdf(user_id: str, user_name: str) -> bytes:
    """Genera un PDF con el resumen semanal y todas las gráficas ML"""
    
    # Obtener datos
    events = await get_user_events_range(user_id, days=90)
    features = extract_features(events)
    elbow = calculate_elbow(features)
    clusters = apply_kmeans(features, elbow["optimal_k"])
    pca_result = apply_pca(features)
    categories = await get_smart_categories(user_id, days=90)
    
    # Generar gráficas
    elbow_chart_b64 = generate_elbow_chart(elbow["k_values"], elbow["inertias"], elbow["optimal_k"])
    pca_chart_b64 = generate_pca_chart(pca_result["components"], pca_result["variance_explained"], clusters["labels"])
    distribution_b64 = generate_cluster_distribution_chart(categories["categories"])
    weekly_b64 = generate_weekly_trend_chart(events)
    heatmap_b64 = generate_hourly_heatmap_chart(events)
    regression_data = generate_regression_chart(events)
    
    # Crear PDF
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=A4,
        leftMargin=20*mm, rightMargin=20*mm,
        topMargin=15*mm, bottomMargin=15*mm
    )
    
    styles = getSampleStyleSheet()
    
    # Estilos personalizados
    title_style = ParagraphStyle('Title', parent=styles['Title'],
        fontSize=24, textColor=HexColor('#6C63FF'), spaceAfter=5*mm, alignment=TA_CENTER)
    subtitle_style = ParagraphStyle('Subtitle', parent=styles['Normal'],
        fontSize=12, textColor=HexColor('#888888'), alignment=TA_CENTER, spaceAfter=10*mm)
    h2_style = ParagraphStyle('H2', parent=styles['Heading2'],
        fontSize=16, textColor=HexColor('#FFFFFF'), spaceBefore=10*mm, spaceAfter=5*mm)
    body_style = ParagraphStyle('Body', parent=styles['Normal'],
        fontSize=10, textColor=HexColor('#CCCCCC'), spaceAfter=3*mm)
    metric_style = ParagraphStyle('Metric', parent=styles['Normal'],
        fontSize=11, textColor=HexColor('#B0B0C0'))
    
    story = []
    
    # ===== PORTADA =====
    story.append(Spacer(1, 30*mm))
    story.append(Paragraph("LumineIA", title_style))
    story.append(Paragraph(f"Resumen Semanal de {user_name}", subtitle_style))
    story.append(HRFlowable(width="80%", color=HexColor('#6C63FF'), thickness=1))
    story.append(Spacer(1, 10*mm))
    story.append(Paragraph(f"Generado el {datetime.now().strftime('%d de %B de %Y')}", body_style))
    story.append(Paragraph(f"Período analizado: 90 días", body_style))
    story.append(Paragraph(f"Total eventos analizados: {len(events)}", body_style))
    story.append(PageBreak())
    
    # ===== MÉTRICAS DE ML =====
    story.append(Paragraph("🧠 Métricas de Machine Learning", h2_style))
    story.append(HRFlowable(width="100%", color=HexColor('#2A2A3E'), thickness=0.5))
    
    metrics_data = [
        ["Métrica", "Valor", "Interpretación"],
        ["K óptimo (Codo)", str(elbow["optimal_k"]), "Categorías naturales detectadas"],
        ["Silhouette Score", str(clusters["silhouette"]), "Alta" if clusters["silhouette"] > 0.5 else "Media"],
        ["Davies-Bouldin", str(clusters["davies_bouldin"]), "Buena separación" if clusters["davies_bouldin"] < 0.5 else "Regular"],
        ["Calinski-Harabasz", str(clusters["calinski_harabasz"]), "Grupos definidos"],
        ["Varianza PCA", f"{pca_result['total_variance']*100:.1f}%", "Información retenida"],
        ["R² Regresión", str(regression_data["r2_score"]), "Alta precisión" if regression_data["r2_score"] > 0.7 else "Media"],
        ["Tendencia", regression_data["trend"], "Predicción 30 días"],
    ]
    
    table = Table(metrics_data, colWidths=[50*mm, 40*mm, 80*mm])
    table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), HexColor('#6C63FF')),
        ('TEXTCOLOR', (0, 0), (-1, 0), HexColor('#FFFFFF')),
        ('BACKGROUND', (0, 1), (-1, -1), HexColor('#1A1A2E')),
        ('TEXTCOLOR', (0, 1), (-1, -1), HexColor('#CCCCCC')),
        ('GRID', (0, 0), (-1, -1), 0.5, HexColor('#2A2A3E')),
        ('PADDING', (0, 0), (-1, -1), 6),
    ]))
    story.append(table)
    story.append(PageBreak())
    
    # ===== GRÁFICAS =====
    charts = [
        ("Método del Codo", elbow_chart_b64, "El punto rojo marca el número óptimo de categorías para tus actividades."),
        ("Visualización PCA", pca_chart_b64, "Cada punto es un evento. Los colores muestran los grupos naturales."),
        ("Distribución de Categorías", distribution_b64, "Cómo se distribuyen tus actividades entre las categorías detectadas."),
        ("Tendencia Semanal", weekly_b64, "Evolución de tu actividad en las últimas 12 semanas."),
        ("Mapa de Calor Horario", heatmap_b64, "Tus horas y días más activos. Más intenso = más actividad."),
        ("Regresión Lineal Predictiva", regression_data["chart_base64"], f"Predicción de actividad para los próximos 30 días. Tendencia: {regression_data['trend']}."),
    ]
    
    for title, chart_b64, description in charts:
        story.append(Paragraph(title, h2_style))
        story.append(Paragraph(description, body_style))
        
        # Convertir base64 a imagen
        chart_bytes = base64.b64decode(chart_b64)
        chart_image = Image(io.BytesIO(chart_bytes), width=160*mm, height=90*mm)
        story.append(chart_image)
        story.append(Spacer(1, 5*mm))
    
    # ===== CATEGORÍAS =====
    story.append(PageBreak())
    story.append(Paragraph("🏷️ Categorías Detectadas", h2_style))
    story.append(HRFlowable(width="100%", color=HexColor('#2A2A3E'), thickness=0.5))
    
    for cat in categories["categories"]:
        story.append(Paragraph(f"<b>{cat['name']}</b> - {cat['count']} eventos", metric_style))
        story.append(Paragraph(f"Ejemplos: {', '.join(cat['examples'][:3])}", body_style))
        story.append(Spacer(1, 3*mm))
    
    doc.build(story)
    buffer.seek(0)
    return buffer.read()