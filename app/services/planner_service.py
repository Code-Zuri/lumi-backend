


# app/services/planner_service.py
import asyncio
import json as json_module
import re as re_module
from datetime import datetime, timedelta, timezone
from collections import defaultdict
from bson import ObjectId
from app.db.mongodb import events_collection
from app.services.ml_service import (
    get_user_events_for_ml, extract_features, calculate_elbow,
    apply_kmeans, apply_pca, get_smart_categories,
)
from google import genai as google_genai
from app.core.config import settings
from openai import AsyncOpenAI

# ============================================================
# CLIENTES IA
# ============================================================
gemini_client = None
if settings.gemini_api_key:
    try:
        gemini_client = google_genai.Client(api_key=settings.gemini_api_key)
    except: pass

openai_client = None
if settings.openai_api_key and settings.openai_api_key != "sk-...":
    try:
        openai_client = AsyncOpenAI(api_key=settings.openai_api_key)
    except: pass

# ============================================================
# CONFIGURACIÓN
# ============================================================
DEFAULT_CONFIG = {
    "plan_days": 1, "breaks_enabled": True, "break_duration": 15,
    "break_interval": 90, "default_task_duration": 30, "split_long_tasks": True,
    "max_session_duration": 120, "working_hours_start": 8, "working_hours_end": 18,
    "lunch_break": True, "lunch_time": "12:00", "lunch_duration": 60,
}

# ============================================================
# UTILIDAD IA
# ============================================================
async def _call_ai(prompt: str, max_tokens: int = 150) -> str | None:
    # OpenAI primero
    if openai_client:
        try:
            r = await openai_client.chat.completions.create(
                model="gpt-3.5-turbo", messages=[{"role": "user", "content": prompt}],
                temperature=0.5, max_tokens=max_tokens
            )
            return r.choices[0].message.content.strip()
        except: pass
    # Gemini fallback
    if gemini_client:
        try:
            loop = asyncio.get_event_loop()
            r = await loop.run_in_executor(None, lambda: gemini_client.models.generate_content(
                model="gemini-2.0-flash-lite", contents=prompt
            ))
            return r.text.strip()
        except: pass
    return None

# ============================================================
# NOMBRAR TAREAS
# ============================================================
async def name_task_with_ai(title: str, description: str = "") -> dict:
    prompt = f"""Analiza: "{title}". Descripción: "{description or 'Sin descripción'}".
Genera JSON: {{"name":"...","description":"...","category":"...","priority":"...","duration_minutes":30}}"""
    result = await _call_ai(prompt, 200)
    if result:
        match = re_module.search(r"\{.*?\}", result, re_module.DOTALL)
        if match:
            try: return json_module.loads(match.group(0))
            except: pass
    return {"name": title, "description": description or "Tarea agregada por Lumine",
            "category": "Personal", "priority": "medium", "duration_minutes": 30}

# ============================================================
# CONTEXTO
# ============================================================
async def analyze_user_context(user_id: str) -> dict:
    events = await get_user_events_for_ml(user_id, days=60)
    if len(events) < 5:
        return {"fixed_blocks": [], "recurring_events": [], "routines": [],
                "context_summary": "Necesito más datos para entender tu rutina."}
    recurring = _detect_recurring_events(events)
    fixed = _detect_fixed_blocks(events)
    routines = _detect_weekly_routines(events)
    summary = await _summarize_user_context(recurring, fixed)
    return {"fixed_blocks": fixed, "recurring_events": recurring,
            "routines": routines, "context_summary": summary}

def _detect_recurring_events(events: list) -> list:
    groups = defaultdict(list)
    for e in events:
        t = e.get("title", "").lower().strip().split("[")[0].split("(")[0].strip()
        if len(t) > 3: groups[t].append(e)
    result = []
    for title, lst in groups.items():
        if len(lst) >= 2:
            days = defaultdict(list)
            for e in lst:
                if e.get("start_datetime"):
                    dn = e["start_datetime"].strftime("%A")
                    dur = int((e["end_datetime"]-e["start_datetime"]).total_seconds()/60) if e.get("end_datetime") else 0
                    days[dn].append({"hour": e["start_datetime"].hour, "duration": dur})
            rec_days = []
            for day, occ in days.items():
                if len(occ) >= 2:
                    rec_days.append({"day": day, "hour": round(sum(o["hour"] for o in occ)/len(occ)),
                                     "duration_minutes": round(sum(o["duration"] for o in occ)/len(occ))})
            if rec_days:
                result.append({"title": title.capitalize(), "days": rec_days, "occurrences": len(lst)})
    return result[:5]

def _detect_fixed_blocks(events: list) -> list:
    matrix = defaultdict(lambda: defaultdict(int))
    for e in events:
        if e.get("start_datetime"): matrix[e["start_datetime"].weekday()][e["start_datetime"].hour] += 1
    days_names = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]
    result = []
    for day_idx, hours in matrix.items():
        busy = sorted([h for h, c in hours.items() if c >= 2])
        if busy:
            blocks, start, end = [], busy[0], busy[0]
            for h in busy[1:]:
                if h == end+1: end = h
                else: blocks.append((start, end+1)); start = end = h
            blocks.append((start, end+1))
            for s, e in blocks:
                if e-s >= 1:
                    result.append({"day": days_names[day_idx], "day_index": day_idx,
                                   "start_hour": s, "end_hour": e, "duration_hours": e-s})
    return result

def _detect_weekly_routines(events: list) -> list:
    rec = _detect_recurring_events(events)
    return [{"title": r["title"], "schedule": ", ".join([f"{d['day']} {d['hour']}:00 ({d['duration_minutes']}min)" for d in r["days"]]),
             "days_count": len(r["days"]), "total_occurrences": r["occurrences"]} for r in rec if r["occurrences"] >= 3]

async def _summarize_user_context(recurring: list, fixed: list) -> str:
    if not recurring and not fixed: return "No detecté rutinas fijas."
    text = "Rutinas:\n" + "\n".join([f"- {r['title']}: {len(r['days'])} días/semana" for r in recurring])
    text += "\nBloques:\n" + "\n".join([f"- {b['day']}: {b['start_hour']}:00-{b['end_hour']}:00" for b in fixed[:5]])
    return await _call_ai(f"Describe en 2 frases:\n{text}") or "Detecté algunas rutinas."

# ============================================================
# PLANIFICADOR MANUAL
# ============================================================
async def generate_daily_plan(user_id: str, tasks: list, config: dict = None, start_date: str = None) -> dict:
    config = config or DEFAULT_CONFIG
    start_date = start_date or datetime.now(timezone.utc).strftime("%Y-%m-%d")
    days = config.get("plan_days", 1)
    context = await analyze_user_context(user_id)
    events = await get_user_events_for_ml(user_id, days=60)
    categories = await get_smart_categories(user_id, days=60) if len(events) >= 3 else {"categories": []}
    best_hours = await _analyze_best_hours(events)
    existing = await _get_existing_events(user_id, start_date, days)
    slots = _calculate_available_slots_with_context(existing, config, start_date, days, context.get("fixed_blocks", []))
    plan = _assign_tasks_to_slots(sort_tasks_by_priority(tasks), slots, config, best_hours)
    if config["breaks_enabled"]: plan = _add_breaks_to_plan(plan, config)
    if config["lunch_break"]: plan = _add_lunch_breaks(plan, config, start_date, days)
    summary = await _generate_plan_summary(plan, categories)
    return {"plan": plan, "summary": summary, "config_used": config, "context": context,
            "insights": {"best_hours": best_hours, "categories_detected": categories.get("categories", []),
                         "total_tasks_planned": len(tasks), "tasks_scheduled": len(plan["scheduled_tasks"]),
                         "tasks_deferred": len(plan["deferred_tasks"]), "fixed_blocks_considered": len(context.get("fixed_blocks", []))}}

# ============================================================
# PLANIFICADOR AUTÓNOMO
# ============================================================
async def generate_autonomous_plan(user_id: str, config: dict = None, days: int = 3) -> dict:
    config = config or DEFAULT_CONFIG
    start_date = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    existing = await _get_existing_events(user_id, start_date, days)
    all_events = await get_user_events_for_ml(user_id, days=60)
    features = extract_features(all_events) if len(all_events) >= 5 else None
    categories = await get_smart_categories(user_id, days=60) if len(all_events) >= 5 else {"categories": []}
    pca = apply_pca(features) if features is not None and len(features) >= 3 else None
    elbow = calculate_elbow(features) if features is not None and len(features) >= 5 else None
    clusters = apply_kmeans(features, elbow["optimal_k"]) if features is not None and elbow else None
    best_hours = await _analyze_best_hours(all_events)
    daily_prod = _analyze_daily_productivity(all_events)
    hourly_prod = _analyze_hourly_productivity(all_events)
    context = await analyze_user_context(user_id)
    slots = _calculate_available_slots_with_context(existing, config, start_date, days, context.get("fixed_blocks", []))
    conflicts = _find_scheduling_conflicts(existing, best_hours)
    suggestions = _generate_reorganization_suggestions(existing, best_hours, daily_prod, hourly_prod, conflicts, slots, categories)
    summary = await _generate_autonomous_summary(suggestions, best_hours, conflicts, categories)
    return {"analysis": {"total_events_analyzed": len(all_events), "events_in_range": len(existing),
                         "days_analyzed": days, "best_hours": best_hours, "daily_productivity": daily_prod,
                         "hourly_productivity": hourly_prod, "fixed_blocks_detected": len(context.get("fixed_blocks", []))},
            "ml_insights": {"pca_variance": pca.get("total_variance") if pca else None,
                           "optimal_clusters": elbow["optimal_k"] if elbow else None,
                           "cluster_quality": clusters["quality"] if clusters else None,
                           "categories": categories.get("categories", [])},
            "conflicts": conflicts, "suggestions": suggestions, "available_slots": slots, "summary": summary}

# ============================================================
# PLANIFICADOR SEMANAL AUTÓNOMO
# ============================================================
async def generate_autonomous_weekly_plan(
    user_id: str, user_name: str = "Usuario",
    selected_days: list = None, start_date: str = None
) -> dict:
    if start_date is None:
        start_date = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    start_dt = datetime.fromisoformat(start_date)
    
    if selected_days and len(selected_days) > 0:
        target_day_names = [d.get("name", "") for d in selected_days]
        target_day_indices = []
        dni = {"Lunes": 0, "Martes": 1, "Miércoles": 2, "Jueves": 3, "Viernes": 4, "Sábado": 5, "Domingo": 6}
        for name in target_day_names:
            if name in dni: target_day_indices.append(dni[name])
        days = len(selected_days)
    else:
        days = 7; target_day_names = None; target_day_indices = None
    
    all_events = await get_user_events_for_ml(user_id, days=90)
    existing_events = await _get_existing_events(user_id, start_date, days)
    print(f"📊 {len(all_events)} historial, {len(existing_events)} esta semana")
    
    if len(all_events) >= 3:
        features = extract_features(all_events)
        elbow = calculate_elbow(features)
        clusters = apply_kmeans(features, elbow["optimal_k"])
        pca = apply_pca(features)
        categories = await get_smart_categories(user_id, days=90)
    else:
        features = None; elbow = {"optimal_k": 1}
        clusters = {"quality": "Baja", "labels": [], "silhouette": 0}
        pca = {"total_variance": 0}; categories = {"categories": []}
    
    best_hours = await _analyze_best_hours(all_events)
    context = await analyze_user_context(user_id)
    predicted_tasks = await _predict_upcoming_tasks_from_date(all_events, start_dt, target_day_indices)
    ai_suggested_tasks = await _ask_ai_for_task_suggestions_for_days(all_events, categories, best_hours, user_name, start_dt, target_day_names)
    
    all_suggested_tasks = []
    for task in predicted_tasks:
        enriched = await name_task_with_ai(task["title"], task.get("description", ""))
        all_suggested_tasks.append({**enriched, "preferred_start_time": task.get("preferred_start_time"),
                                    "due_date": task.get("due_date"), "source": "ml_prediction",
                                    "confidence": task.get("confidence", "media")})
    for task in ai_suggested_tasks:
        enriched = await name_task_with_ai(task["title"], task.get("description", ""))
        all_suggested_tasks.append({**enriched, "preferred_start_time": task.get("preferred_start_time"),
                                    "due_date": task.get("due_date"), "source": "ai_suggestion",
                                    "confidence": task.get("confidence", "media")})
    
    available_slots = _calculate_available_slots_with_context(
    existing_events, DEFAULT_CONFIG, start_date, days,
    fixed=context.get("fixed_blocks", [])
    )
    
    # Si no hay slots, crear slots artificiales en horas valle
    if len(available_slots) == 0:
        print("⚠️ No hay slots libres. Creando slots artificiales...")
        for day_offset in range(days):
            cd = start_dt + timedelta(days=day_offset)
            dn = cd.strftime("%A")
            if target_day_names and dn not in target_day_names: continue
            available_slots.append({"date": cd.strftime("%Y-%m-%d"), "day": dn,
                                    "start": cd.replace(hour=6, minute=0).isoformat(),
                                    "end": cd.replace(hour=7, minute=30).isoformat(), "duration_minutes": 90})
            available_slots.append({"date": cd.strftime("%Y-%m-%d"), "day": dn,
                                    "start": cd.replace(hour=20, minute=0).isoformat(),
                                    "end": cd.replace(hour=22, minute=0).isoformat(), "duration_minutes": 120})
    
    if target_day_names:
        available_slots = [s for s in available_slots if s.get("day", "") in target_day_names]
        end_date = start_dt + timedelta(days=days)
        available_slots = [s for s in available_slots if start_date <= s.get("date", "") < end_date.strftime("%Y-%m-%d")]
    
    sorted_tasks = sort_tasks_by_priority(all_suggested_tasks)
    plan = _assign_tasks_to_slots(sorted_tasks, available_slots, DEFAULT_CONFIG, best_hours)
    
    # Forzar asignación si no hay tareas programadas
    if len(plan.get("scheduled_tasks", [])) == 0 and all_suggested_tasks:
        print("⚠️ Forzando asignación de tareas...")
        for i, task in enumerate(all_suggested_tasks):
            if i < len(available_slots):
                slot = available_slots[i]
                task["start_datetime"] = slot["start"]
                task["end_datetime"] = (datetime.fromisoformat(slot["start"]) + timedelta(minutes=task.get("duration_minutes", 30))).isoformat()
                task["date"] = slot["date"]; task["day"] = slot.get("day", "")
                plan["scheduled_tasks"].append(task)
    
    plan = _add_breaks_to_plan(plan, DEFAULT_CONFIG)
    plan = _add_lunch_breaks(plan, DEFAULT_CONFIG, start_date, days)
    
    print(f"📋 Tareas programadas: {len(plan.get('scheduled_tasks', []))}")
    
    scheduled = plan.get('scheduled_tasks', [])
    tasks_list = "\n".join([f"- {t.get('name', t.get('title', '?'))}: {t.get('date', '?')} {t.get('preferred_start_time', t.get('start_datetime', '?'))}" for t in scheduled[:5]]) if scheduled else "Sin tareas"
    days_text = f"{len(target_day_names)} días ({', '.join(target_day_names)})" if target_day_names else "7 días"
    
    summary_prompt = f"""Resume para {user_name} su plan de {days_text} desde {start_date}.
TAREAS CONCRETAS:
{tasks_list}
Total: {len(scheduled)} tareas. Predichas: {len(predicted_tasks)}. Sugeridas: {len(ai_suggested_tasks)}.
Menciona al menos 2 tareas por su nombre. Sé motivador."""
    
    summary = await _call_ai(summary_prompt, 300)
    
    return {"plan": plan, "summary": summary or f"¡Hola {user_name}! Plan listo.",
            "analysis": {"total_events_analyzed": len(all_events), "days_analyzed": days, "start_date": start_date,
                         "best_hours": best_hours, "fixed_blocks_detected": len(context.get("fixed_blocks", []))},
            "predictions": {"ml_predicted_tasks": predicted_tasks, "ai_suggested_tasks": ai_suggested_tasks,
                           "total_tasks_generated": len(all_suggested_tasks)},
            "ml_insights": {"optimal_clusters": elbow["optimal_k"], "cluster_quality": clusters.get("quality", "Baja"),
                           "pca_variance": pca.get("total_variance", 0), "categories": categories.get("categories", [])},
            "context": context}

# ============================================================
# FUNCIONES INTERNAS
# ============================================================
async def _analyze_best_hours(events: list) -> dict:
    if not events: return {"peak": "morning", "message": "Sin datos"}
    hp = defaultdict(int)
    for e in events:
        if e.get("start_datetime") and e.get("priority") == "high": hp[e["start_datetime"].hour] += 1
    m, a, ev = sum(hp[h] for h in range(6,12)), sum(hp[h] for h in range(12,18)), sum(hp[h] for h in range(18,22))
    peak = "morning" if m > a else "afternoon" if a > ev else "evening"
    return {"peak": peak, "message": f"Tu mejor momento es por la {peak}"}

async def _get_existing_events(user_id: str, start_date: str, days: int) -> list:
    start = datetime.fromisoformat(start_date); end = start + timedelta(days=days)
    return [e async for e in events_collection.find({"user_id": ObjectId(user_id), "start_datetime": {"$gte": start, "$lt": end}})]

def _calculate_available_slots_with_context(existing: list, config: dict, start_date: str, days: int, fixed: list = None) -> list:
    slots, start = [], datetime.fromisoformat(start_date)
    for d in range(days):
        cd = start + timedelta(days=d); dn = cd.strftime("%A")
        ds, de = cd.replace(hour=config["working_hours_start"], minute=0), cd.replace(hour=config["working_hours_end"], minute=0)
        busy = [(e["start_datetime"], e.get("end_datetime", e["start_datetime"]+timedelta(hours=1))) for e in existing if e["start_datetime"].date() == cd.date()]
        if fixed:
            for b in fixed:
                if b["day"] == dn:
                    bs, be = cd.replace(hour=b["start_hour"], minute=0), cd.replace(hour=b["end_hour"], minute=0)
                    busy.append((bs, be))
                    if bs - timedelta(hours=1) >= ds: busy.append((bs - timedelta(hours=1), bs))
        busy.sort(); ct = ds
        for bs, be in busy:
            if ct < bs:
                gap = int((bs-ct).total_seconds()/60)
                if gap >= 15: slots.append({"date": cd.strftime("%Y-%m-%d"), "day": dn, "start": ct.isoformat(), "end": bs.isoformat(), "duration_minutes": gap})
            ct = max(ct, be)
        if ct < de:
            gap = int((de-ct).total_seconds()/60)
            if gap >= 15: slots.append({"date": cd.strftime("%Y-%m-%d"), "day": dn, "start": ct.isoformat(), "end": de.isoformat(), "duration_minutes": gap})
    return slots

def sort_tasks_by_priority(tasks: list) -> list:
    return sorted(tasks, key=lambda t: (0 if t.get("due_date") else 1, {"high":0,"medium":1,"low":2}.get(t.get("priority","low"),2)))

def _assign_tasks_to_slots(tasks: list, slots: list, config: dict, best_hours: dict) -> dict:
    scheduled, deferred = [], []
    sbd = defaultdict(list)
    for s in slots: sbd[s["date"]].append(dict(s))
    dates = sorted(sbd.keys())
    if not dates: return {"scheduled_tasks": [], "deferred_tasks": [{**t, "reason": "No hay slots"} for t in tasks]}
    
    with_date = [t for t in tasks if t.get("due_date")]
    without_date = [t for t in tasks if not t.get("due_date")]
    
    for task in with_date:
        dd, dur = task["due_date"], task.get("duration_minutes", config["default_task_duration"])
        if dd in sbd:
            assigned = False
            ps = task.get("preferred_start_time")
            if ps:
                ph, pm = map(int, ps.split(":"))
                for slot in list(sbd[dd]):
                    ss, se = datetime.fromisoformat(slot["start"]), datetime.fromisoformat(slot["end"])
                    ds2 = ss.replace(hour=ph, minute=pm); de2 = ds2 + timedelta(minutes=dur)
                    if ds2 >= ss and de2 <= se:
                        scheduled.append({**task, "start_datetime": ds2.isoformat(), "end_datetime": de2.isoformat(), "date": slot["date"], "day": slot.get("day",""), "preferred_time_respected": True})
                        if ds2 > ss: sbd[dd].append({"date": slot["date"], "day": slot.get("day",""), "start": ss.isoformat(), "end": ds2.isoformat(), "duration_minutes": int((ds2-ss).total_seconds()/60)})
                        if de2 < se: sbd[dd].append({"date": slot["date"], "day": slot.get("day",""), "start": de2.isoformat(), "end": se.isoformat(), "duration_minutes": int((se-de2).total_seconds()/60)})
                        sbd[dd].remove(slot); assigned = True; break
            if not assigned:
                for slot in sbd[dd]:
                    if slot["duration_minutes"] >= dur:
                        ss = datetime.fromisoformat(slot["start"])
                        scheduled.append({**task, "start_datetime": ss.isoformat(), "end_datetime": (ss+timedelta(minutes=dur)).isoformat(), "date": slot["date"], "day": slot.get("day","")})
                        slot["start"] = (ss+timedelta(minutes=dur)).isoformat(); slot["duration_minutes"] -= dur
                        assigned = True; break
            if not assigned: deferred.append({**task, "reason": f"Sin espacio el {dd}"})
        else: deferred.append({**task, "reason": f"Fecha {dd} fuera de rango"})
    
    tpd = max(1, -(-len(without_date)//len(dates))); ti = 0
    for date in dates:
        ds_list, tt = sbd[date], 0
        while ti < len(without_date) and ds_list and tt < tpd:
            task, dur = without_date[ti], without_date[ti].get("duration_minutes", config["default_task_duration"])
            assigned = False
            ps = task.get("preferred_start_time")
            if ps:
                ph, pm = map(int, ps.split(":"))
                for slot in list(ds_list):
                    ss, se = datetime.fromisoformat(slot["start"]), datetime.fromisoformat(slot["end"])
                    ds2 = ss.replace(hour=ph, minute=pm); de2 = ds2 + timedelta(minutes=dur)
                    if ds2 >= ss and de2 <= se:
                        scheduled.append({**task, "start_datetime": ds2.isoformat(), "end_datetime": de2.isoformat(), "date": slot["date"], "day": slot.get("day",""), "preferred_time_respected": True})
                        if ds2 > ss: ds_list.append({"date": slot["date"], "day": slot.get("day",""), "start": ss.isoformat(), "end": ds2.isoformat(), "duration_minutes": int((ds2-ss).total_seconds()/60)})
                        if de2 < se: ds_list.append({"date": slot["date"], "day": slot.get("day",""), "start": de2.isoformat(), "end": se.isoformat(), "duration_minutes": int((se-de2).total_seconds()/60)})
                        ds_list.remove(slot); assigned = True; break
            if not assigned:
                for slot in ds_list:
                    if slot["duration_minutes"] >= dur:
                        ss = datetime.fromisoformat(slot["start"])
                        scheduled.append({**task, "start_datetime": ss.isoformat(), "end_datetime": (ss+timedelta(minutes=dur)).isoformat(), "date": slot["date"], "day": slot.get("day","")})
                        slot["start"] = (ss+timedelta(minutes=dur)).isoformat(); slot["duration_minutes"] -= dur
                        assigned = True; break
            if assigned: ti += 1; tt += 1
            else: break
    while ti < len(without_date):
        deferred.append({**without_date[ti], "reason": "Sin espacio"}); ti += 1
    return {"scheduled_tasks": scheduled, "deferred_tasks": deferred}

def _add_breaks_to_plan(plan: dict, config: dict) -> dict:
    st = plan.get("scheduled_tasks", [])
    if not st: return plan
    breaks = []
    for i in range(len(st)-1):
        ce = datetime.fromisoformat(st[i]["end_datetime"]); ns = datetime.fromisoformat(st[i+1]["start_datetime"])
        gap = int((ns-ce).total_seconds()/60)
        if gap >= config["break_duration"] + 10:
            bs = ce + timedelta(minutes=5)
            breaks.append({"title": "Descanso", "type": "break", "start_datetime": bs.isoformat(),
                           "end_datetime": (bs+timedelta(minutes=config["break_duration"])).isoformat(),
                           "date": bs.strftime("%Y-%m-%d"), "duration_minutes": config["break_duration"]})
    plan["breaks"] = breaks
    return plan

def _add_lunch_breaks(plan: dict, config: dict, start_date: str, days: int) -> dict:
    lh, lm = map(int, config["lunch_time"].split(":")); start = datetime.fromisoformat(start_date)
    lunches = []
    for d in range(days):
        cd = start + timedelta(days=d); ds = cd.strftime("%Y-%m-%d")
        lunches.append({"title": "Almuerzo", "type": "lunch", "start_datetime": f"{ds}T{lh:02d}:{lm:02d}:00",
                        "end_datetime": f"{ds}T{lh:02d}:{lm+config['lunch_duration']:02d}:00",
                        "date": ds, "duration_minutes": config["lunch_duration"]})
    plan["lunch_breaks"] = lunches
    return plan

async def _generate_plan_summary(plan: dict, categories: dict) -> str:
    sc, dc, bc = len(plan.get("scheduled_tasks",[])), len(plan.get("deferred_tasks",[])), len(plan.get("breaks",[]))
    text = "\n".join([f"- {t.get('name',t.get('title',''))}" for t in plan.get("scheduled_tasks",[])[:5]])
    return await _call_ai(f"Resume: {sc} tareas, {dc} pospuestas. Tareas: {text}") or f"Plan listo. {sc} tareas."

def _analyze_daily_productivity(events: list) -> dict:
    days = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]
    prod = {d: {"total": 0, "high_priority": 0, "score": 0} for d in days}
    for e in events:
        if e.get("start_datetime"):
            dn = e["start_datetime"].strftime("%A")
            if dn in prod: prod[dn]["total"] += 1
            if e.get("priority") == "high" and dn in prod: prod[dn]["high_priority"] += 1
    mx = max(p["total"] for p in prod.values()) or 1
    for d in days: prod[d]["score"] = round((prod[d]["total"]/mx)*100)
    return prod

def _analyze_hourly_productivity(events: list) -> dict:
    hp = {h: {"total": 0, "high_priority": 0} for h in range(24)}
    for e in events:
        if e.get("start_datetime"): hp[e["start_datetime"].hour]["total"] += 1
        if e.get("priority") == "high": hp[e["start_datetime"].hour]["high_priority"] += 1
    return hp

def _find_scheduling_conflicts(events: list, best_hours: dict) -> list:
    conflicts = []
    se = sorted([e for e in events if e.get("start_datetime")], key=lambda e: e["start_datetime"])
    for i in range(len(se)-1):
        e1, e2 = se[i], se[i+1]
        if e1.get("end_datetime", e1["start_datetime"]+timedelta(hours=1)) > e2["start_datetime"]:
            conflicts.append({"type": "overlap", "event1": e1.get("title"), "event2": e2.get("title"),
                             "date": e1["start_datetime"].strftime("%Y-%m-%d"), "suggestion": "Solapados."})
        if e1.get("priority") == "high" and best_hours.get("peak") == "morning" and e1["start_datetime"].hour >= 14:
            conflicts.append({"type": "suboptimal", "event": e1.get("title"), "current_hour": e1["start_datetime"].hour,
                             "suggestion": "Mejor por la mañana."})
    return conflicts[:5]

def _generate_reorganization_suggestions(events, best_hours, daily_prod, hourly_prod, conflicts, slots, categories) -> list:
    suggestions = []
    peak_range = "8-11 AM" if best_hours.get("peak")=="morning" else "2-5 PM" if best_hours.get("peak")=="afternoon" else "6-9 PM"
    bad = [e for e in events if e.get("priority")=="high" and e.get("start_datetime") and e["start_datetime"].hour not in (range(8,12) if best_hours.get("peak")=="morning" else range(14,18))]
    if bad: suggestions.append({"type": "move_to_peak", "title": "Mover a horario pico", "detail": f"{len(bad)} tareas fuera de tu pico ({peak_range}).", "affected": [e.get("title") for e in bad[:3]], "action": "Reorganizar"})
    good = [s for s in slots if s["duration_minutes"]>=30]
    if good: suggestions.append({"type": "free_slots", "title": "Huecos libres", "detail": f"{len(good)} bloques libres.", "slots": good[:3], "action": "Aprovechar"})
    best_day = max(daily_prod, key=lambda d: daily_prod[d]["score"])
    suggestions.append({"type": "best_day", "title": f"Día productivo: {best_day}", "detail": f"{daily_prod[best_day]['score']}% de tareas.", "action": f"Priorizar {best_day}"})
    if conflicts: suggestions.append({"type": "conflicts", "title": "Conflictos", "detail": f"{len(conflicts)} ajustes.", "action": "Revisar"})
    return suggestions

async def _generate_autonomous_summary(suggestions, best_hours, conflicts, categories) -> str:
    text = "\n".join([f"- {s['title']}: {s['detail']}" for s in suggestions[:3]])
    return await _call_ai(f"Resume: {best_hours.get('message','')}. {len(conflicts)} conflictos. {text}") or f"Tu mejor momento: {best_hours.get('peak','mañana')}."

async def _predict_upcoming_tasks_from_date(events: list, start_date: datetime, target_day_indices: list = None) -> list:
    predictions, seen = [], set()
    day_names = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]
    recurring = _detect_recurring_events(events)
    for event in recurring:
        if event["occurrences"] >= 1:
            for day_info in event["days"]:
                dn = day_info["day"]; di = day_names.index(dn) if dn in day_names else -1
                if target_day_indices is not None and di not in target_day_indices: continue
                if event["title"].lower() in seen: continue
                seen.add(event["title"].lower())
                nd = _find_next_day(start_date, dn)
                predictions.append({"title": event["title"], "preferred_start_time": f"{day_info['hour']:02d}:00",
                                    "due_date": nd.strftime("%Y-%m-%d") if nd else None,
                                    "confidence": "alta" if event["occurrences"] >= 3 else "media", "occurrences": event["occurrences"]})
    if not predictions:
        tc = defaultdict(int); th = defaultdict(list)
        for e in events:
            t = e.get("title", "").strip()
            if len(t) > 2: tc[t.lower()] += 1
            if e.get("start_datetime"): th[t.lower()].append(e["start_datetime"].hour)
        for title, count in sorted(tc.items(), key=lambda x: x[1], reverse=True)[:5]:
            if title not in seen and count >= 1:
                seen.add(title); hours = th.get(title, [9])
                predictions.append({"title": title.capitalize(), "preferred_start_time": f"{round(sum(hours)/len(hours)):02d}:00",
                                    "due_date": None, "confidence": "media" if count >= 2 else "baja", "occurrences": count})
    print(f"🔮 Predicciones: {len(predictions)}")
    return predictions[:5]

def _find_next_day(from_date: datetime, target_day_name: str) -> datetime | None:
    day_names = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]
    day_names_en = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    if target_day_name in day_names: target_en = day_names_en[day_names.index(target_day_name)]
    elif target_day_name in day_names_en: target_en = target_day_name
    else: return None
    current = from_date
    for _ in range(14):
        if current.strftime("%A") == target_en: return current
        current += timedelta(days=1)
    return None

async def _ask_ai_for_task_suggestions_for_days(events, categories, best_hours, user_name, start_date, target_day_names=None) -> list:
    all_titles = list(set([e.get("title", "") for e in events if e.get("title") and len(e.get("title","").strip()) > 2]))
    tasks_count = len([e for e in events if e.get("event_type") == "task"])
    titles_text = "\n".join([f"- {t}" for t in all_titles[:20]]) if all_titles else "Sin eventos previos"
    days_info = f"Días: {', '.join(target_day_names)} desde {start_date.strftime('%Y-%m-%d')}" if target_day_names else f"7 días desde {start_date.strftime('%Y-%m-%d')}"
    
    prompt = f"""Eres Lumine, asistente de {user_name}. Historial REAL:
{titles_text}
Stats: {tasks_count} tareas. {days_info}. Mejor horario: {best_hours.get('message','')}.
Sugiere 3-5 tareas basadas en su historial. Responde JSON array:
[{{"title": "...", "priority": "high", "preferred_start_time": "09:00", "due_date": "{start_date.strftime('%Y-%m-%d')}", "confidence": "alta"}}]"""
    
    result = await _call_ai(prompt, 500)
    if result:
        try:
            match = re_module.search(r'\[.*\]', result, re_module.DOTALL)
            if match:
                tasks = json_module.loads(match.group(0))
                if target_day_names and tasks:
                    day_map = {"Monday":"Lunes","Tuesday":"Martes","Wednesday":"Miércoles","Thursday":"Jueves","Friday":"Viernes","Saturday":"Sábado","Sunday":"Domingo"}
                    return [t for t in tasks if not t.get("due_date") or day_map.get(datetime.fromisoformat(t["due_date"]).strftime("%A"),"") in target_day_names]
                return tasks
        except: pass
    
    fallback, seen = [], set()
    for e in events[-5:]:
        t = e.get("title","").strip()
        if t and t.lower() not in seen:
            seen.add(t.lower())
            fallback.append({"title": t, "priority": e.get("priority","medium"), "preferred_start_time": "09:00", "due_date": None, "confidence": "baja"})
    return fallback[:5]

async def save_plan_to_events(user_id: str, plan: dict) -> dict:
    from app.services.memory_service import add_memory_episode
    scheduled = plan.get("scheduled_tasks", [])
    saved, errors = [], []
    for task in scheduled:
        try:
            start = datetime.fromisoformat(task["start_datetime"])
            end = datetime.fromisoformat(task["end_datetime"]) if task.get("end_datetime") else start + timedelta(minutes=task.get("duration_minutes", 30))
            event = {
                "user_id": ObjectId(user_id), "title": task.get("name") or task.get("title", "Tarea"),
                "description": task.get("description", ""), "start_datetime": start, "end_datetime": end,
                "all_day": False, "event_type": "task", "priority": task.get("priority", "medium"),
                "location": task.get("location", ""), "category": task.get("category", "Personal"),
                "metadata": {"source": "ai_planner"}, "created_by_lumine": True, "created_at": datetime.now(timezone.utc),
            }
            result = await events_collection.insert_one(event)
            await add_memory_episode(user_id, f"Tarea creada por AI Planner: {event['title']}")
            saved.append({"id": str(result.inserted_id), "title": event["title"], "start_datetime": event["start_datetime"].isoformat()})
        except Exception as e:
            errors.append({"task": task.get("title", "Desconocida"), "error": str(e)})
    return {"saved_count": len(saved), "error_count": len(errors), "saved": saved, "errors": errors}

async def save_full_plan_to_events(user_id: str, plan: dict) -> dict:
    from app.services.memory_service import add_memory_episode
    all_items = []
    for task in plan.get("scheduled_tasks", []): all_items.append({**task, "save_type": "task"})
    for b in plan.get("breaks", []): all_items.append({**b, "save_type": "break"})
    for l in plan.get("lunch_breaks", []): all_items.append({**l, "save_type": "lunch"})
    saved, errors = [], []
    for item in all_items:
        try:
            start = datetime.fromisoformat(item["start_datetime"])
            end = datetime.fromisoformat(item["end_datetime"]) if item.get("end_datetime") else start + timedelta(minutes=30)
            event = {
                "user_id": ObjectId(user_id), "title": item.get("name") or item.get("title", "Tarea"),
                "description": item.get("description", ""), "start_datetime": start, "end_datetime": end,
                "all_day": False, "event_type": "task" if item["save_type"] == "task" else "event",
                "priority": item.get("priority", "medium"), "location": item.get("location", ""),
                "category": item.get("category", "Personal"), "metadata": {"source": "ai_planner", "type": item["save_type"]},
                "created_by_lumine": True, "created_at": datetime.now(timezone.utc),
            }
            result = await events_collection.insert_one(event)
            await add_memory_episode(user_id, f"{'Tarea' if item['save_type']=='task' else 'Descanso'} creado: {event['title']}")
            saved.append({"id": str(result.inserted_id), "title": event["title"], "type": item["save_type"]})
        except Exception as e:
            errors.append({"item": item.get("title", "Desconocido"), "error": str(e)})
    return {"saved_count": len(saved), "error_count": len(errors), "saved": saved, "errors": errors}