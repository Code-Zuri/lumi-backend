# app/services/ml_service.py
import numpy as np
from datetime import datetime, timedelta, timezone
from bson import ObjectId
from sklearn.decomposition import PCA
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import silhouette_score, davies_bouldin_score, calinski_harabasz_score
from app.db.mongodb import events_collection
from app.models.plan import PLANS, PlanType
import asyncio
import json as json_module
from google import genai as google_genai
from app.core.config import settings

async def get_user_events_for_ml(user_id: str, days: int = 30) -> list:
    """Obtiene eventos del usuario para análisis ML"""
    start_date = datetime.now(timezone.utc) - timedelta(days=days)
    
    cursor = events_collection.find({
        "user_id": ObjectId(user_id),
        "start_datetime": {"$gte": start_date}
    })
    
    events = []
    async for event in cursor:
        events.append(event)
    
    return events


def extract_features(events: list) -> np.ndarray:
    """Extrae características numéricas de los eventos para ML"""
    if not events:
        return np.array([])
    
    features = []
    for event in events:
        start = event.get("start_datetime")
        end = event.get("end_datetime", start)
        
        if not start:
            continue
        
        # Características
        hour_of_day = start.hour + start.minute / 60.0  # 0-23.99
        day_of_week = start.weekday()  # 0=Lunes, 6=Domingo
        duration = max(0, (end - start).total_seconds() / 3600.0)  # horas
        priority_num = {"low": 0, "medium": 1, "high": 2}.get(event.get("priority", "medium"), 1)
        is_task = 1 if event.get("event_type") == "task" else 0
        
        features.append([hour_of_day, day_of_week, duration, priority_num, is_task])
    
    return np.array(features)


def calculate_elbow(features: np.ndarray, max_k: int = 10) -> dict:
    """Calcula el método del codo para encontrar K óptimo"""
    if len(features) < 3:
        return {"optimal_k": 1, "k_values": [], "inertias": [], "message": "Pocos datos para analizar"}
    
    scaler = StandardScaler()
    features_scaled = scaler.fit_transform(features)
    
    inertias = []
    k_values = list(range(1, min(max_k + 1, len(features))))
    
    for k in k_values:
        kmeans = KMeans(n_clusters=k, random_state=42, n_init=10)
        kmeans.fit(features_scaled)
        inertias.append(kmeans.inertia_)
    
    # Calcular el punto del codo (máxima curvatura)
    optimal_k = 1
    if len(k_values) >= 3:
        # Método simple: mayor diferencia entre pendientes
        diffs = []
        for i in range(1, len(inertias) - 1):
            slope1 = inertias[i-1] - inertias[i]
            slope2 = inertias[i] - inertias[i+1]
            diffs.append(abs(slope1 - slope2))
        
        if diffs:
            optimal_k = k_values[diffs.index(max(diffs)) + 1]
    
    return {
        "optimal_k": optimal_k,
        "k_values": k_values,
        "inertias": [round(i, 2) for i in inertias]
    }


def apply_kmeans(features: np.ndarray, k: int) -> dict:
    """Aplica K-Means y devuelve resultados"""
    if len(features) < k:
        return {"labels": [], "centers": [], "silhouette": 0}
    
    scaler = StandardScaler()
    features_scaled = scaler.fit_transform(features)
    
    kmeans = KMeans(n_clusters=k, random_state=42, n_init=10)
    labels = kmeans.fit_predict(features_scaled)
    
    # Métricas de evaluación
    silhouette = 0
    davies = 0
    calinski = 0
    
    if len(set(labels)) > 1 and len(features) > len(set(labels)):
        try:
            silhouette = round(silhouette_score(features_scaled, labels), 3)
            davies = round(davies_bouldin_score(features_scaled, labels), 3)
            calinski = round(calinski_harabasz_score(features_scaled, labels), 3)
        except:
            pass
    
    return {
        "labels": labels.tolist(),
        "centers": kmeans.cluster_centers_.tolist(),
        "silhouette": silhouette,
        "davies_bouldin": davies,
        "calinski_harabasz": calinski,
        "quality": "Alta" if silhouette > 0.5 else "Media" if silhouette > 0.3 else "Baja"
    }


def apply_pca(features: np.ndarray, n_components: int = 2) -> dict:
    """Aplica PCA para reducción de dimensionalidad"""
    if len(features) < n_components:
        return {"components": [], "variance_explained": [], "message": "Pocos datos"}
    
    scaler = StandardScaler()
    features_scaled = scaler.fit_transform(features)
    
    pca = PCA(n_components=min(n_components, len(features)))
    pca_result = pca.fit_transform(features_scaled)
    
    return {
        "components": pca_result.tolist(),
        "variance_explained": [round(v, 3) for v in pca.explained_variance_ratio_],
        "total_variance": round(sum(pca.explained_variance_ratio_), 3)
    }


def generate_insights(events: list, clusters: dict, user_name: str = "") -> list:
    """Genera insights en lenguaje natural a partir de resultados ML"""
    insights = []
    
    # Insight de categorías
    if clusters.get("quality") == "Alta":
        insights.append({
            "icon": "tag",
            "title": "Categorías detectadas",
            "highlight": f"{clusters.get('optimal_k', 2)} tipos de actividades",
            "detail": "Tus eventos se agrupan naturalmente en categorías. Podemos organizarlas automáticamente.",
            "action": "Ver categorías"
        })
    
    # Insight de calidad
    if clusters.get("silhouette", 0) > 0.5:
        insights.append({
            "icon": "check-circle",
            "title": "Patrones consistentes",
            "highlight": "Rutina estable detectada",
            "detail": "Tus hábitos son muy regulares. Podemos optimizar tu agenda semanal.",
            "action": "Ver rutina sugerida"
        })
    
    # Insight de horario
    if events:
        hours = [e.get("start_datetime").hour for e in events if e.get("start_datetime")]
        if hours:
            morning = sum(1 for h in hours if 5 <= h < 12)
            afternoon = sum(1 for h in hours if 12 <= h < 17)
            evening = sum(1 for h in hours if 17 <= h < 22)
            
            best_time = "mañana" if morning > afternoon else "tarde" if afternoon > evening else "noche"
            insights.append({
                "icon": "clock",
                "title": "Tu mejor momento",
                "highlight": f"Por la {best_time}",
                "detail": f"Realizas la mayoría de tus actividades en la {best_time}. Reserva ese horario para lo importante.",
                "action": "Ajustar horario"
            })
    
    return insights[:3]  # Máximo 3 insights


# Cliente Gemini para ML
gemini_ml_client = None
if settings.gemini_api_key:
    try:
        gemini_ml_client = google_genai.Client(api_key=settings.gemini_api_key)
        print("✅ Gemini (ML Insights) configurado")
    except Exception as e:
        print(f"⚠️ Error Gemini ML: {e}")


async def name_categories_with_ai(clusters: dict, events: list) -> list:
    """Usa Gemini para generar nombres descriptivos de categorías"""
    if not gemini_ml_client:
        return generate_fallback_names(clusters, events)
    
    categories = []
    default_icons = ["briefcase", "user", "dumbbell", "users", "book", "heart", "music", "folder"]
    default_colors = ["#6C63FF", "#6BCB77", "#FFD93D", "#FF6B6B", "#4FC3F7", "#FF8FAB", "#FFB74D", "#81C784"]
    
    for i in range(clusters.get("optimal_k", 2)):
        cluster_events = [
            e for j, e in enumerate(events) 
            if j < len(clusters["labels"]) and clusters["labels"][j] == i
        ]
        
        if not cluster_events:
            continue
        
        titles = [e.get("title", "") for e in cluster_events if e.get("title")]
        
        if titles:
            ai_name = await ask_gemini_for_category_name(titles)
            if ai_name:
                categories.append({
                    "name": ai_name["name"],
                    "icon": ai_name.get("icon", default_icons[i % len(default_icons)]),
                    "color": ai_name.get("color", default_colors[i % len(default_colors)]),
                    "count": len(cluster_events),
                    "examples": titles[:3]
                })
                continue
        
        # Fallback
        fallback = generate_fallback_names(clusters, events)
        if i < len(fallback):
            categories.append(fallback[i])
    
    return categories


async def ask_gemini_for_category_name(titles: list) -> dict | None:
    """Pregunta a Gemini cómo nombrar esta categoría"""
    if not gemini_ml_client or not titles:
        return None
    
    titles_text = "\n".join([f"- {t}" for t in titles[:10]])
    
    prompt = f"""Analiza estos títulos de eventos/tareas:

{titles_text}

Genera:
1. Un nombre corto (máx 2 palabras, español)
2. Un icono de Lucide React (ej: briefcase, user, dumbbell, users, book, heart, coffee, code, calendar, clock)
3. Un color hex (ej: #6C63FF)

Responde SOLO con JSON:
{{"name": "Nombre", "icon": "icono", "color": "#HEX"}}"""

    try:
        loop = asyncio.get_event_loop()
        response = await loop.run_in_executor(
            None,
            lambda: gemini_ml_client.models.generate_content(
                model="gemini-2.0-flash-lite",
                contents=prompt
            )
        )
        
        text = response.text.strip()
        
        # Extraer JSON
        match = __import__('re').search(r'\{.*?\}', text, __import__('re').DOTALL)
        if match:
            return json_module.loads(match.group(0))
        return None
    except Exception as e:
        print(f"⚠️ Error Gemini categoría: {e}")
        return None


def generate_fallback_names(clusters: dict, events: list) -> list:
    """Nombres predefinidos si Gemini no está disponible"""
    default_names = ["Trabajo", "Personal", "Ejercicio", "Social", "Estudio"]
    default_icons = ["briefcase", "user", "dumbbell", "users", "book"]
    default_colors = ["#6C63FF", "#6BCB77", "#FFD93D", "#FF6B6B", "#4FC3F7"]
    
    categories = []
    for i in range(clusters.get("optimal_k", 2)):
        cluster_events = [
            e for j, e in enumerate(events) 
            if j < len(clusters["labels"]) and clusters["labels"][j] == i
        ]
        
        if cluster_events:
            titles = [e.get("title", "") for e in cluster_events if e.get("title")]
            categories.append({
                "name": default_names[i % len(default_names)],
                "icon": default_icons[i % len(default_icons)],
                "color": default_colors[i % len(default_colors)],
                "count": len(cluster_events),
                "examples": titles[:3]
            })
    
    return categories


async def get_smart_categories(user_id: str, days: int = 30) -> dict:
    """Obtiene categorías inteligentes con IA"""
    events = await get_user_events_for_ml(user_id, days)
    
    if len(events) < 3:
        return {
            "message": "Necesito más eventos para detectar categorías. Sigue usando Lumine.",
            "categories": [],
            "confidence": "Baja"
        }
    
    features = extract_features(events)
    elbow = calculate_elbow(features)
    clusters = apply_kmeans(features, elbow["optimal_k"])
    
    categories = await name_categories_with_ai(
        {"optimal_k": elbow["optimal_k"], "labels": clusters["labels"]},
        events
    )
    
    return {
        "categories": categories,
        "confidence": clusters["quality"],
        "message": f"Encontré {len(categories)} tipos de actividades en tu agenda."
    }


