# app/models/plan.py
from pydantic import BaseModel
from enum import Enum
from typing import Optional
from datetime import datetime


class PlanType(str, Enum):
    ONE = "lumine_one"
    NEXUS = "lumine_nexus"
    QUANTUM = "lumine_quantum"


class PlanInfo(BaseModel):
    id: str
    name: str
    description: str
    price: str
    features: list[str]
    limits: dict


PLANS = {
    PlanType.ONE: PlanInfo(
        id="lumine_one",
        name="Lumine One",
        description="Perfecto para empezar a organizarte",
        price="Gratis",
        features=[
            "Hasta 50 eventos al mes",
            "20 conversaciones al día",
            "Modelo IA estándar",
            "Resumen básico de actividad",
            "Historial de 7 días",
            "Soporte por email"
        ],
        limits={
            "max_events_per_month": 50,
            "max_conversations_per_day": 20,
            "whisper_minutes_per_month": 0,
            "elevenlabs_minutes_per_month": 0,
            "models_available": ["gemini"],
            "ml_features": ["basic"],
            "history_days": 7,
            "can_export": False,
            "weekly_report": False,
            "smart_categories": False,
            "productivity_patterns": False,
            "routine_suggestions": False,
            "predictions": False,
        }
    ),
    PlanType.NEXUS: PlanInfo(
        id="lumine_nexus",
        name="Lumine Nexus",
        description="Para quienes buscan más productividad",
        price="$4.99/mes",
        features=[
            "Hasta 500 eventos al mes",
            "100 conversaciones al día",
            "Modelo IA avanzado",
            "Chat de voz (30 min/mes)",
            "Respuestas de voz (20 min/mes)",
            "Categorías inteligentes",
            "Patrones de productividad",
            "Resumen semanal",
            "Historial de 30 días",
            "Soporte prioritario"
        ],
        limits={
            "max_events_per_month": 500,
            "max_conversations_per_day": 100,
            "whisper_minutes_per_month": 30,
            "elevenlabs_minutes_per_month": 20,
            "models_available": ["gpt-3.5-turbo", "gemini"],
            "ml_features": ["basic", "advanced"],
            "history_days": 30,
            "can_export": False,
            "weekly_report": True,
            "smart_categories": True,
            "productivity_patterns": True,
            "routine_suggestions": False,
            "predictions": False,
        }
    ),
    PlanType.QUANTUM: PlanInfo(
        id="lumine_quantum",
        name="Lumine Quantum",
        description="La experiencia completa con IA predictiva",
        price="$9.99/mes",
        features=[
            "Eventos ilimitados",
            "Conversaciones ilimitadas",
            "Modelo IA premium",
            "Chat de voz ilimitado",
            "Respuestas de voz ilimitadas",
            "Categorías inteligentes",
            "Patrones de productividad",
            "Rutinas automáticas",
            "Predicciones semanales",
            "Resumen semanal en PDF",
            "Exportar datos",
            "Historial de 12 meses",
            "Soporte 24/7",
            "API personal"
        ],
        limits={
            "max_events_per_month": 999999,
            "max_conversations_per_day": 999999,
            "whisper_minutes_per_month": 999999,
            "elevenlabs_minutes_per_month": 999999,
            "models_available": ["gpt-4o", "gpt-3.5-turbo", "gemini"],
            "ml_features": ["basic", "advanced", "premium"],
            "history_days": 365,
            "can_export": True,
            "weekly_report": True,
            "smart_categories": True,
            "productivity_patterns": True,
            "routine_suggestions": True,
            "predictions": True,
        }
    )
}


class PlanSelection(BaseModel):
    plan: PlanType


class PlanStatus(BaseModel):
    current_plan: PlanInfo
    usage: dict
    can_upgrade_to: list[PlanInfo]


