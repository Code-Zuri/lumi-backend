from fastapi import APIRouter, Depends, HTTPException
from app.core.dependencies import get_current_user
from app.models.plan import PlanType, PlanSelection, PlanStatus, PLANS
from app.services.usage_service import get_user_usage
from app.db.mongodb import users_collection
from bson import ObjectId
from datetime import datetime, UTC  # ← Agregar UTC

router = APIRouter()


@router.get("/plans", response_model=list)
async def get_all_plans():
    """Obtiene todos los planes disponibles (público)"""
    return [
        {
            "id": p.id,
            "name": p.name,
            "description": p.description,
            "price": p.price,
            "features": p.features
        }
        for p in PLANS.values()
    ]


@router.get("/plans/me", response_model=PlanStatus)
async def get_my_plan(current_user: dict = Depends(get_current_user)):
    """Obtiene el plan actual del usuario autenticado"""
    user_id = str(current_user["_id"])
    plan_type = PlanType(current_user.get("plan", "lumine_one"))
    usage = await get_user_usage(user_id)
    
    plan_order = [PlanType.ONE, PlanType.NEXUS, PlanType.QUANTUM]
    current_index = plan_order.index(plan_type)
    can_upgrade = [PLANS[p] for p in plan_order[current_index + 1:]]
    
    return PlanStatus(
        current_plan=PLANS[plan_type],
        usage=usage,
        can_upgrade_to=can_upgrade
    )


@router.post("/plans/change")
async def change_plan(
    selection: PlanSelection,
    current_user: dict = Depends(get_current_user)
):
    """Cambia el plan del usuario"""
    user_id = str(current_user["_id"])
    current_plan = PlanType(current_user.get("plan", "lumine_one"))
    new_plan = selection.plan
    
    plan_order = [PlanType.ONE, PlanType.NEXUS, PlanType.QUANTUM]
    if plan_order.index(new_plan) <= plan_order.index(current_plan):
        message = "Plan cambiado exitosamente (downgrade)"
    else:
        message = f"¡Actualizado a {PLANS[new_plan].name}!"
    
    # Actualizar en MongoDB
    await users_collection.update_one(
        {"_id": ObjectId(user_id)},
        {"$set": {
            "plan": new_plan.value,
            "plan_updated_at": datetime.now(UTC)  # ← CORREGIDO
        }}
    )
    
    return {
        "message": message,
        "plan": PLANS[new_plan].name,
        "plan_id": new_plan.value,
        "features": PLANS[new_plan].features
    }


