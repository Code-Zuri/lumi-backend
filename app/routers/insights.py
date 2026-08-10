from fastapi import APIRouter, Depends, HTTPException
from app.core.dependencies import get_current_user
from app.services.analytics_service import get_full_analytics
from app.services.pdf_service import generate_weekly_pdf
from fastapi.responses import Response
from app.services.analytics_service import get_full_analytics
from app.services.pdf_service import generate_weekly_pdf
from app.models.plan import PLANS, PlanType
from app.services.ml_service import (
    get_user_events_for_ml,
    extract_features,
    calculate_elbow,
    apply_kmeans,
    apply_pca,
    generate_insights,
    get_smart_categories
)
from app.services.usage_service import get_user_usage
from collections import Counter

router = APIRouter()


# Verifica que el plan del usuario tenga acceso a la funcionalidad solicitada.
def check_ml_access(feature: str):
    async def verifier(current_user: dict = Depends(get_current_user)):
        plan = PLANS[PlanType(current_user.get("plan", "lumine_one"))]
        if not plan.limits.get(feature, False):
            raise HTTPException(403, "Requiere un plan superior.")
        return current_user
    return verifier


# Obtiene un resumen de la actividad reciente del usuario.
@router.get("/insights/summary")
async def get_summary(current_user: dict = Depends(get_current_user)):
    user_id = str(current_user["_id"])
    usage = await get_user_usage(user_id)
    events = await get_user_events_for_ml(user_id, days=7)
    total = len(events)
    tasks = sum(1 for e in events if e.get("event_type") == "task")
    created_by_ai = sum(1 for e in events if e.get("created_by_lumine"))
    days_count = {}
    for e in events:
        if e.get("start_datetime"):
            day = e["start_datetime"].strftime("%A")
            days_count[day] = days_count.get(day, 0) + 1
    most_active_day = max(days_count, key=days_count.get) if days_count else "Sin datos"
    return {
        "total_events_this_week": total,
        "tasks_completed": tasks,
        "created_by_lumine": created_by_ai,
        "most_active_day": most_active_day,
        "usage": usage,
        "message": f"Has tenido {total} actividades esta semana."
    }


@router.get("/insights/categories")
async def get_categories(current_user: dict = Depends(check_ml_access("smart_categories"))):
    user_id = str(current_user["_id"])
    plan = PLANS[PlanType(current_user.get("plan", "lumine_one"))]
    result = await get_smart_categories(user_id, days=plan.limits["history_days"])
    return result


# Genera patrones de productividad utilizando algoritmos de Machine Learning.
@router.get("/insights/productivity")
async def get_productivity(current_user: dict = Depends(check_ml_access("productivity_patterns"))):
    user_id = str(current_user["_id"])
    plan = PLANS[PlanType(current_user.get("plan", "lumine_one"))]
    events = await get_user_events_for_ml(user_id, days=plan.limits["history_days"])
    if len(events) < 5:
        return {"message": "Necesito mas datos.", "insights": []}
    features = extract_features(events)
    elbow = calculate_elbow(features)
    clusters = apply_kmeans(features, elbow["optimal_k"])
    insights = generate_insights(events, {**clusters, "optimal_k": elbow["optimal_k"]})
    return {"insights": insights, "analyzed_events": len(events)}


# Analiza la rutina del usuario para sugerir bloques de tiempo óptimos.
@router.get("/insights/routine")
async def get_routine(current_user: dict = Depends(check_ml_access("routine_suggestions"))):
    user_id = str(current_user["_id"])
    events = await get_user_events_for_ml(user_id, days=30)
    if len(events) < 10:
        return {"message": "Necesito al menos 10 eventos.", "blocks": []}
    features = extract_features(events)
    elbow = calculate_elbow(features)
    clusters = apply_kmeans(features, elbow["optimal_k"])
    pca_result = apply_pca(features)
    hour_groups = {"Manana (6-12)": [], "Tarde (12-18)": [], "Noche (18-24)": []}
    for event in events:
        if event.get("start_datetime"):
            hour = event["start_datetime"].hour
            if 6 <= hour < 12:
                hour_groups["Manana (6-12)"].append(event)
            elif 12 <= hour < 18:
                hour_groups["Tarde (12-18)"].append(event)
            else:
                hour_groups["Noche (18-24)"].append(event)
    blocks = []
    for block_name, block_events in hour_groups.items():
        if block_events:
            priorities = [e.get("priority", "medium") for e in block_events]
            most_common = max(set(priorities), key=priorities.count) if priorities else "medium"
            blocks.append({
                "name": block_name,
                "time": block_name.split("(")[1].replace(")", ""),
                "event_count": len(block_events),
                "typical_priority": most_common,
                "color": {"high": "#FF6B6B", "medium": "#FFD93D", "low": "#6BCB77"}.get(most_common, "#6C63FF"),
                "suggestion": f"Reserva este bloque para tareas de prioridad {most_common}"
            })
    return {"blocks": blocks, "confidence": clusters["quality"]}


# Predice la carga de trabajo futura a partir del historial del usuario.
@router.get("/insights/predictions")
async def get_predictions(current_user: dict = Depends(check_ml_access("predictions"))):
    user_id = str(current_user["_id"])
    events = await get_user_events_for_ml(user_id, days=30)
    if len(events) < 15:
        return {"message": "Necesito mas datos.", "predictions": []}
    days = [e["start_datetime"].strftime("%A") for e in events if e.get("start_datetime")]
    day_counts = Counter(days)
    avg_per_day = len(events) / max(1, len(set(days)))
    predictions = []
    if day_counts:
        busiest = day_counts.most_common(1)[0]
        predictions.append({
            "icon": "calendar",
            "title": "Dia mas ocupado",
            "detail": f"Esta semana, el {busiest[0]} sera tu dia con mas actividad",
            "confidence": "Alta" if busiest[1] > avg_per_day * 1.5 else "Media"
        })
    predictions.append({
        "icon": "bar-chart",
        "title": "Carga estimada",
        "detail": f"Se esperan alrededor de {int(avg_per_day * 7)} actividades esta semana",
        "confidence": "Media"
    })
    return {"predictions": predictions, "based_on_days": len(events)}

@router.get("/insights/analytics")
async def get_analytics_dashboard(
    current_user: dict = Depends(check_ml_access("predictions"))
):
    """Dashboard completo con gráficas ML (solo Quantum)"""
    user_id = str(current_user["_id"])
    result = await get_full_analytics(user_id)
    return result


@router.get("/insights/export/pdf")
async def export_weekly_pdf(
    current_user: dict = Depends(check_ml_access("predictions"))
):
    """Exporta resumen semanal en PDF con todas las gráficas (solo Quantum)"""
    user_id = str(current_user["_id"])
    user_name = current_user.get("full_name", "Usuario")
    
    pdf_bytes = await generate_weekly_pdf(user_id, user_name)
    
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f"attachment; filename=lumine_resumen_semanal.pdf"
        }
    )


@router.get("/insights/analytics")
async def get_analytics_dashboard(
    current_user: dict = Depends(check_ml_access("predictions"))
):
    """Dashboard completo con gráficas ML (solo Quantum)"""
    user_id = str(current_user["_id"])
    result = await get_full_analytics(user_id)
    return result


@router.get("/insights/export/pdf")
async def export_weekly_pdf(
    current_user: dict = Depends(check_ml_access("predictions"))
):
    """Exporta resumen semanal en PDF con gráficas (solo Quantum)"""
    user_id = str(current_user["_id"])
    user_name = current_user.get("full_name", "Usuario")
    
    pdf_bytes = await generate_weekly_pdf(user_id, user_name)
    
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": "attachment; filename=lumine_resumen_semanal.pdf"
        }
    )