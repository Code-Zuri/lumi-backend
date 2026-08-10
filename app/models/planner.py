# app/models/planner.py
from pydantic import BaseModel
from typing import Optional, List

class TaskInput(BaseModel):
    title: str
    description: Optional[str] = ""
    priority: Optional[str] = "medium"
    due_date: Optional[str] = None
    duration_minutes: Optional[int] = None
    category: Optional[str] = None

class PlannerConfig(BaseModel):
    plan_days: int = 1
    breaks_enabled: bool = True
    break_duration: int = 15
    break_interval: int = 90
    default_task_duration: int = 30
    split_long_tasks: bool = True
    max_session_duration: int = 120
    working_hours_start: int = 8
    working_hours_end: int = 18
    lunch_break: bool = True
    lunch_time: str = "12:00"
    lunch_duration: int = 60

class PlannerRequest(BaseModel):
    tasks: List[TaskInput]
    config: Optional[PlannerConfig] = None
    start_date: Optional[str] = None

class PlannerResponse(BaseModel):
    plan: dict
    summary: str
    config_used: dict
    insights: dict