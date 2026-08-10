# app/routers/planner.py
from fastapi import APIRouter, Depends, HTTPException
from app.core.dependencies import get_current_user
from app.models.planner import PlannerRequest, PlannerResponse, TaskInput
from app.services.planner_service import (
    analyze_user_context, generate_daily_plan,generate_autonomous_plan, name_task_with_ai, generate_autonomous_weekly_plan, DEFAULT_CONFIG
)

router = APIRouter()


@router.post("/planner/generate", response_model=PlannerResponse)
async def generate_plan(
    request: PlannerRequest,
    current_user: dict = Depends(get_current_user)
):
    """
    Genera un plan diario/semanal inteligente.
    Requiere al menos 1 tarea y 3 eventos previos en la agenda.
    """
    user_id = str(current_user["_id"])
    
    if not request.tasks:
        raise HTTPException(status_code=400, detail="Se requiere al menos una tarea")
    
    # Convertir tareas a diccionarios
    tasks = []
    for task in request.tasks:
        # Enriquecer tarea con IA (nombre, descripción, categoría)
        enriched = await name_task_with_ai(task.title, task.description or "")
        
        tasks.append({
            "title": enriched.get("name", task.title),
            "description": enriched.get("description", task.description or ""),
            "priority": task.priority or enriched.get("priority", "medium"),
            "category": task.category or enriched.get("category", "Personal"),
            "due_date": task.due_date,
            "duration_minutes": task.duration_minutes or enriched.get("duration_minutes", 30),
        })
    
    config = request.config.dict() if request.config else DEFAULT_CONFIG
    
    result = await generate_daily_plan(
        user_id=user_id,
        tasks=tasks,
        config=config,
        start_date=request.start_date
    )
    
    return PlannerResponse(
        plan=result["plan"],
        summary=result["summary"],
        config_used=result["config_used"],
        insights=result["insights"]
    )


@router.post("/planner/enrich-task")
async def enrich_task(
    task: TaskInput,
    current_user: dict = Depends(get_current_user)
):
    """Enriquece una tarea con IA: nombre, descripción, categoría, duración"""
    result = await name_task_with_ai(task.title, task.description or "")
    return result


@router.get("/planner/config/defaults")
async def get_default_config():
    """Obtiene la configuración por defecto del planificador"""
    return DEFAULT_CONFIG

@router.get("/planner/context")
async def get_user_context(current_user: dict = Depends(get_current_user)):
    """Analiza el contexto y rutinas del usuario"""
    user_id = str(current_user["_id"])
    context = await analyze_user_context(user_id)
    return context

# En app/routers/planner.py

@router.post("/planner/auto")
async def auto_planner(
    request: dict = None,
    current_user: dict = Depends(get_current_user)
):
    """
    AI Planner Autónomo.
    Lee la agenda del usuario, analiza con ML,
    y sugiere una reorganización inteligente.
    """
    user_id = str(current_user["_id"])
    
    config = request.get("config", DEFAULT_CONFIG) if request else DEFAULT_CONFIG
    days_to_plan = config.get("plan_days", 3)
    
    result = await generate_autonomous_plan(user_id, config, days_to_plan)
    return result

@router.post("/planner/auto-weekly")
async def auto_weekly_planner(
    request: dict = None,
    current_user: dict = Depends(get_current_user)
):
    user_id = str(current_user["_id"])
    user_name = current_user.get("full_name", "Usuario")
    
    selected_days = request.get("selected_days") if request else None
    start_date = request.get("start_date") if request else None
    
    result = await generate_autonomous_weekly_plan(
        user_id=user_id,
        user_name=user_name,
        selected_days=selected_days,
        start_date=start_date
    )
    return result