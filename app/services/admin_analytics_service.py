import numpy as np
from datetime import datetime, timedelta, timezone
from collections import defaultdict
from bson import ObjectId
from app.db.mongodb import users_collection, events_collection, conversations_collection, analytics_collection
from app.services.ml_service import extract_features, calculate_elbow, apply_kmeans, apply_pca

async def get_admin_dashboard_data(plan_filter: str = "all", days: int = 30) -> dict:
    """Obtiene todos los datos para el dashboard de administrador con filtros"""
    
    # Filtro base
    plan_query = {}
    if plan_filter != "all":
        plan_query["plan"] = plan_filter
    
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    
    # ============================================================
    # ESTADÍSTICAS GENERALES
    # ============================================================
    total_users = await users_collection.count_documents(plan_query)
    active_users = await users_collection.count_documents({"last_login": {"$gte": cutoff}, **plan_query})
    
    # Eventos filtrados por usuarios del plan
    if plan_filter != "all":
        plan_user_ids = [u["_id"] async for u in users_collection.find(plan_query, {"_id": 1})]
        event_user_filter = {"user_id": {"$in": plan_user_ids}} if plan_user_ids else {"user_id": None}
    else:
        event_user_filter = {}
    
    total_events = await events_collection.count_documents(event_user_filter)
    total_conversations = await conversations_collection.count_documents({})
    
    # ============================================================
    # DISTRIBUCIONES
    # ============================================================
    plans_distribution = {}
    async for doc in users_collection.aggregate([{"$group": {"_id": "$plan", "count": {"$sum": 1}}}]):
        plans_distribution[doc["_id"]] = doc["count"]
    
    roles_distribution = {}
    async for doc in users_collection.aggregate([{"$group": {"_id": "$role", "count": {"$sum": 1}}}]):
        roles_distribution[doc.get("_id", "user")] = doc["count"]
    
    # Género
    gender_distribution = {"male": 0, "female": 0, "other": 0}
    async for u in users_collection.find(plan_query):
        g = u.get("gender") or "other"
        if g in gender_distribution:
            gender_distribution[g] += 1
    
    # Edad
    age_distribution = {"18-24": 0, "25-34": 0, "35-44": 0, "45+": 0}
    async for u in users_collection.find(plan_query):
        age = u.get("age")
        if age:
            if age < 25: age_distribution["18-24"] += 1
            elif age < 35: age_distribution["25-34"] += 1
            elif age < 45: age_distribution["35-44"] += 1
            else: age_distribution["45+"] += 1
    
    # Prioridad
    priority_distribution = {"high": 0, "medium": 0, "low": 0}
    async for event in events_collection.find({"start_datetime": {"$gte": cutoff}, **event_user_filter}):
        p = event.get("priority", "medium")
        if p in priority_distribution:
            priority_distribution[p] += 1
    
    # ============================================================
    # CRECIMIENTO
    # ============================================================
    user_growth = []
    for i in range(days, 0, -1):
        date = datetime.now(timezone.utc) - timedelta(days=i)
        next_date = date + timedelta(days=1)
        count = await users_collection.count_documents({"created_at": {"$gte": date, "$lt": next_date}, **plan_query})
        user_growth.append({"date": date.strftime("%Y-%m-%d"), "count": count})
    
    events_per_day = []
    for i in range(days, 0, -1):
        date = datetime.now(timezone.utc) - timedelta(days=i)
        next_date = date + timedelta(days=1)
        count = await events_collection.count_documents({"start_datetime": {"$gte": date, "$lt": next_date}, **event_user_filter})
        events_per_day.append({"date": date.strftime("%Y-%m-%d"), "count": count})
    
    # ============================================================
    # MAPA DE CALOR HORARIO
    # ============================================================
    hourly_distribution = {h: 0 for h in range(24)}
    async for event in events_collection.find({"start_datetime": {"$gte": cutoff}, **event_user_filter}):
        if event.get("start_datetime"):
            hourly_distribution[event["start_datetime"].hour] += 1
    
    # ============================================================
    # TOP USUARIOS
    # ============================================================
    top_users = []
    pipeline = [
        {"$match": plan_query},
        {"$sort": {"usage.total_events": -1}},
        {"$limit": 10},
        {"$project": {"full_name": 1, "email": 1, "plan": 1, "usage.total_events": 1, "usage.total_conversations": 1, "gender": 1, "age": 1}}
    ]
    async for doc in users_collection.aggregate(pipeline):
        top_users.append({
            "name": doc.get("full_name", "Sin nombre"),
            "email": doc.get("email", ""),
            "plan": doc.get("plan", "lumine_one"),
            "total_events": doc.get("usage", {}).get("total_events", 0),
            "total_conversations": doc.get("usage", {}).get("total_conversations", 0),
            "gender": doc.get("gender", ""),
            "age": doc.get("age"),
        })
    
    # ============================================================
    # MÉTRICAS ML GLOBALES
    # ============================================================
    all_events = []
    async for event in events_collection.find({"start_datetime": {"$gte": cutoff}, **event_user_filter}).limit(500):
        all_events.append(event)
    
    ml_insights = {}
    if len(all_events) >= 10:
        features = extract_features(all_events)
        elbow = calculate_elbow(features)
        clusters = apply_kmeans(features, elbow["optimal_k"])
        pca = apply_pca(features)
        
        # Categorías con nombres
        labels = clusters.get("labels", [])
        categories_list = []
        if labels:
            from collections import Counter
            label_counts = Counter(labels)
            for label, count in label_counts.most_common():
                categories_list.append({"name": f"Categoría {label+1}", "count": count})
        
        ml_insights = {
            "optimal_clusters": elbow["optimal_k"],
            "k_values": elbow["k_values"],
            "inertias": elbow["inertias"],
            "cluster_quality": clusters.get("quality", "N/A"),
            "silhouette_score": clusters.get("silhouette", 0),
            "pca_variance": pca.get("total_variance", 0),
            "total_events_analyzed": len(all_events),
            "categories": categories_list,
        }
    
    # ============================================================
    # TASA DE CONVERSIÓN DE PLANES
    # ============================================================
    plan_upgrades = await analytics_collection.count_documents({"data.type": "plan_change"})
    
    return {
        "overview": {
            "total_users": total_users,
            "total_events": total_events,
            "total_conversations": total_conversations,
            "active_users_7d": active_users,
            "plan_upgrades": plan_upgrades,
        },
        "distributions": {
            "plans": plans_distribution,
            "roles": roles_distribution,
            "priority": priority_distribution,
            "hourly": hourly_distribution,
            "gender": gender_distribution,
            "age": age_distribution,
        },
        "growth": {
            "users": user_growth,
            "events": events_per_day,
        },
        "top_users": top_users,
        "ml_insights": ml_insights,
    }



async def get_user_analytics(user_id: str = None) -> dict:
    """Obtiene analíticas detalladas de un usuario específico"""
    if user_id:
        user = await users_collection.find_one({"_id": ObjectId(user_id)})
        if not user:
            return {"error": "Usuario no encontrado"}
        
        events = []
        async for e in events_collection.find({"user_id": ObjectId(user_id)}).limit(100):
            events.append(e)
        
        return {
            "user": {
                "name": user.get("full_name", ""),
                "email": user.get("email", ""),
                "plan": user.get("plan", ""),
                "role": user.get("role", "user"),
                "created_at": user.get("created_at"),
            },
            "stats": {
                "total_events": len(events),
                "tasks": len([e for e in events if e.get("event_type") == "task"]),
                "events_count": len([e for e in events if e.get("event_type") == "event"]),
                "created_by_ai": len([e for e in events if e.get("created_by_lumine")]),
            }
        }
    
    # Lista de todos los usuarios
    users = []
    async for u in users_collection.find({}).limit(50):
        users.append({
            "id": str(u["_id"]),
            "name": u.get("full_name", ""),
            "email": u.get("email", ""),
            "plan": u.get("plan", "lumine_one"),
            "role": u.get("role", "user"),
            "events": u.get("usage", {}).get("total_events", 0),
        })
    return {"users": users}