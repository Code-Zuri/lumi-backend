# app/services/analytics_service.py
import io
import base64
import numpy as np
from datetime import datetime, timedelta, timezone
from bson import ObjectId
from sklearn.linear_model import LinearRegression
from app.db.mongodb import events_collection
import matplotlib
matplotlib.use('Agg')  # Sin interfaz gráfica
import matplotlib.pyplot as plt
from collections import Counter, defaultdict


async def get_user_events_range(user_id: str, days: int = 90) -> list:
    """Obtiene eventos del usuario para un rango de días"""
    start_date = datetime.now(timezone.utc) - timedelta(days=days)
    
    cursor = events_collection.find({
        "user_id": ObjectId(user_id),
        "start_datetime": {"$gte": start_date}
    }).sort("start_datetime", 1)
    
    events = []
    async for event in cursor:
        events.append(event)
    
    return events


def generate_elbow_chart(k_values: list, inertias: list, optimal_k: int) -> str:
    """Genera gráfica del método del codo en base64"""
    plt.figure(figsize=(8, 5), facecolor='#0F0F1A')
    ax = plt.gca()
    ax.set_facecolor('#0F0F1A')
    
    plt.plot(k_values, inertias, 'o-', color='#6C63FF', linewidth=2, markersize=8)
    plt.axvline(x=optimal_k, color='#FF6B6B', linestyle='--', label=f'K óptimo = {optimal_k}')
    
    plt.xlabel('Número de clusters (K)', color='#B0B0C0', fontsize=12)
    plt.ylabel('Inercia (WCSS)', color='#B0B0C0', fontsize=12)
    plt.title('Método del Codo - Número óptimo de categorías', color='#FFFFFF', fontsize=14, fontweight='bold')
    plt.legend(facecolor='#1A1A2E', edgecolor='#2A2A3E', labelcolor='#FFFFFF')
    plt.grid(True, alpha=0.2, color='#FFFFFF')
    
    ax.spines['bottom'].set_color('#2A2A3E')
    ax.spines['top'].set_color('#2A2A3E')
    ax.spines['left'].set_color('#2A2A3E')
    ax.spines['right'].set_color('#2A2A3E')
    ax.tick_params(colors='#B0B0C0')
    
    buf = io.BytesIO()
    plt.savefig(buf, format='png', dpi=150, bbox_inches='tight', facecolor='#0F0F1A')
    plt.close()
    buf.seek(0)
    return base64.b64encode(buf.read()).decode('utf-8')


def generate_pca_chart(components: list, variance: list, labels: list = None) -> str:
    """Genera gráfica de visualización PCA en 2D"""
    plt.figure(figsize=(8, 6), facecolor='#0F0F1A')
    ax = plt.gca()
    ax.set_facecolor('#0F0F1A')
    
    components = np.array(components)
    
    if labels is None:
        plt.scatter(components[:, 0], components[:, 1], c='#6C63FF', alpha=0.6, s=50)
    else:
        colors = ['#6C63FF', '#6BCB77', '#FFD93D', '#FF6B6B', '#4FC3F7']
        for i, label in enumerate(set(labels)):
            mask = np.array(labels) == label
            plt.scatter(components[mask, 0], components[mask, 1], 
                       c=colors[i % len(colors)], alpha=0.6, s=50, label=f'Grupo {i+1}')
        plt.legend(facecolor='#1A1A2E', edgecolor='#2A2A3E', labelcolor='#FFFFFF')
    
    plt.xlabel(f'Componente 1 ({variance[0]*100:.1f}%)', color='#B0B0C0', fontsize=12)
    plt.ylabel(f'Componente 2 ({variance[1]*100:.1f}%)', color='#B0B0C0', fontsize=12)
    plt.title('Visualización PCA - Agrupación de actividades', color='#FFFFFF', fontsize=14, fontweight='bold')
    plt.grid(True, alpha=0.2, color='#FFFFFF')
    
    ax.spines['bottom'].set_color('#2A2A3E')
    ax.spines['top'].set_color('#2A2A3E')
    ax.spines['left'].set_color('#2A2A3E')
    ax.spines['right'].set_color('#2A2A3E')
    ax.tick_params(colors='#B0B0C0')
    
    buf = io.BytesIO()
    plt.savefig(buf, format='png', dpi=150, bbox_inches='tight', facecolor='#0F0F1A')
    plt.close()
    buf.seek(0)
    return base64.b64encode(buf.read()).decode('utf-8')


def generate_cluster_distribution_chart(categories: list) -> str:
    """Genera gráfica de distribución de clusters (pastel)"""
    plt.figure(figsize=(8, 6), facecolor='#0F0F1A')
    
    names = [c['name'] for c in categories]
    counts = [c['count'] for c in categories]
    colors = [c['color'] for c in categories]
    
    plt.pie(counts, labels=names, colors=colors, autopct='%1.1f%%',
            startangle=90, textprops={'color': '#FFFFFF', 'fontsize': 12})
    plt.title('Distribución de categorías', color='#FFFFFF', fontsize=14, fontweight='bold')
    
    buf = io.BytesIO()
    plt.savefig(buf, format='png', dpi=150, bbox_inches='tight', facecolor='#0F0F1A')
    plt.close()
    buf.seek(0)
    return base64.b64encode(buf.read()).decode('utf-8')


def generate_weekly_trend_chart(events: list) -> str:
    """Genera gráfica de tendencia semanal"""
    weekly_counts = defaultdict(int)
    
    for event in events:
        if event.get("start_datetime"):
            # Calcular semana
            week_start = event["start_datetime"] - timedelta(days=event["start_datetime"].weekday())
            week_key = week_start.strftime("%d %b")
            weekly_counts[week_key] += 1
    
    weeks = list(weekly_counts.keys())[-12:]  # Últimas 12 semanas
    counts = [weekly_counts[w] for w in weeks]
    
    plt.figure(figsize=(10, 5), facecolor='#0F0F1A')
    ax = plt.gca()
    ax.set_facecolor('#0F0F1A')
    
    plt.plot(weeks, counts, 'o-', color='#6C63FF', linewidth=2, markersize=8)
    plt.fill_between(range(len(weeks)), counts, alpha=0.2, color='#6C63FF')
    
    plt.xlabel('Semana', color='#B0B0C0', fontsize=12)
    plt.ylabel('Actividades', color='#B0B0C0', fontsize=12)
    plt.title('Tendencia semanal de actividades', color='#FFFFFF', fontsize=14, fontweight='bold')
    plt.xticks(rotation=45, color='#B0B0C0')
    plt.grid(True, alpha=0.2, color='#FFFFFF')
    
    ax.spines['bottom'].set_color('#2A2A3E')
    ax.spines['top'].set_color('#2A2A3E')
    ax.spines['left'].set_color('#2A2A3E')
    ax.spines['right'].set_color('#2A2A3E')
    ax.tick_params(colors='#B0B0C0')
    
    buf = io.BytesIO()
    plt.savefig(buf, format='png', dpi=150, bbox_inches='tight', facecolor='#0F0F1A')
    plt.close()
    buf.seek(0)
    return base64.b64encode(buf.read()).decode('utf-8')


def generate_hourly_heatmap_chart(events: list) -> str:
    """Genera mapa de calor de actividad por hora y día"""
    days_names = ['Lun', 'Mar', 'Mié', 'Jue', 'Vie', 'Sáb', 'Dom']
    hours = list(range(6, 24))  # 6 AM a 11 PM
    heatmap_data = np.zeros((7, len(hours)))
    
    for event in events:
        if event.get("start_datetime"):
            day = event["start_datetime"].weekday()
            hour = event["start_datetime"].hour
            if 6 <= hour < 24:
                heatmap_data[day][hour - 6] += 1
    
    plt.figure(figsize=(12, 6), facecolor='#0F0F1A')
    ax = plt.gca()
    
    im = plt.imshow(heatmap_data, cmap='Purples', aspect='auto', interpolation='nearest')
    
    plt.xticks(range(len(hours)), [f'{h}:00' for h in hours], color='#B0B0C0', fontsize=10)
    plt.yticks(range(7), days_names, color='#B0B0C0', fontsize=12)
    plt.xlabel('Hora del día', color='#B0B0C0', fontsize=12)
    plt.ylabel('Día de la semana', color='#B0B0C0', fontsize=12)
    plt.title('Mapa de calor - Actividad por día y hora', color='#FFFFFF', fontsize=14, fontweight='bold')
    
    cbar = plt.colorbar(im)
    cbar.set_label('Cantidad de eventos', color='#FFFFFF')
    cbar.ax.yaxis.set_tick_params(color='#B0B0C0')
    
    buf = io.BytesIO()
    plt.savefig(buf, format='png', dpi=150, bbox_inches='tight', facecolor='#0F0F1A')
    plt.close()
    buf.seek(0)
    return base64.b64encode(buf.read()).decode('utf-8')


def generate_regression_chart(events: list, days_ahead: int = 30) -> dict:
    """Genera gráfica de regresión lineal predictiva"""
    daily_counts = defaultdict(int)
    
    for event in events:
        if event.get("start_datetime"):
            day = event["start_datetime"].strftime("%Y-%m-%d")
            daily_counts[day] += 1
    
    sorted_days = sorted(daily_counts.keys())
    X = np.array(range(len(sorted_days))).reshape(-1, 1)
    y = np.array([daily_counts[d] for d in sorted_days])
    
    # Regresión lineal
    model = LinearRegression()
    model.fit(X, y)
    
    # Predecir
    future_X = np.array(range(len(sorted_days), len(sorted_days) + days_ahead)).reshape(-1, 1)
    predictions = model.predict(future_X)
    
    # Gráfica
    plt.figure(figsize=(12, 6), facecolor='#0F0F1A')
    ax = plt.gca()
    ax.set_facecolor('#0F0F1A')
    
    # Datos reales
    plt.scatter(X[-60:], y[-60:], c='#6C63FF', alpha=0.5, s=30, label='Datos reales')
    
    # Línea de regresión
    all_X = np.vstack([X, future_X])
    all_pred = model.predict(all_X)
    plt.plot(range(len(sorted_days) + days_ahead), all_pred, '--', color='#6BCB77', linewidth=2, label='Tendencia')
    
    # Predicciones
    plt.scatter(range(len(sorted_days), len(sorted_days) + days_ahead), predictions, 
               c='#FF6B6B', alpha=0.8, s=50, marker='*', label=f'Predicción ({days_ahead} días)')
    
    plt.xlabel('Días', color='#B0B0C0', fontsize=12)
    plt.ylabel('Eventos por día', color='#B0B0C0', fontsize=12)
    plt.title('Regresión Lineal - Predicción de actividad', color='#FFFFFF', fontsize=14, fontweight='bold')
    plt.legend(facecolor='#1A1A2E', edgecolor='#2A2A3E', labelcolor='#FFFFFF')
    plt.grid(True, alpha=0.2, color='#FFFFFF')
    
    ax.spines['bottom'].set_color('#2A2A3E')
    ax.spines['top'].set_color('#2A2A3E')
    ax.spines['left'].set_color('#2A2A3E')
    ax.spines['right'].set_color('#2A2A3E')
    ax.tick_params(colors='#B0B0C0')
    
    buf = io.BytesIO()
    plt.savefig(buf, format='png', dpi=150, bbox_inches='tight', facecolor='#0F0F1A')
    plt.close()
    buf.seek(0)
    
    return {
        "chart_base64": base64.b64encode(buf.read()).decode('utf-8'),
        "trend": "Creciente" if model.coef_[0] > 0 else "Decreciente" if model.coef_[0] < 0 else "Estable",
        "r2_score": round(model.score(X, y), 3),
        "coefficient": round(model.coef_[0], 4),
        "intercept": round(model.intercept_, 2),
        "next_30_days_avg": round(predictions.mean(), 1)
    }


async def get_full_analytics(user_id: str) -> dict:
    """Obtiene todas las analíticas para el dashboard (solo Quantum)"""
    from app.services.ml_service import (
        get_user_events_for_ml, extract_features, calculate_elbow,
        apply_kmeans, apply_pca, get_smart_categories
    )
    
    events = await get_user_events_for_ml(user_id, days=90)
    
    if len(events) < 5:
        return {"message": "Necesito más datos para generar analíticas."}
    
    features = extract_features(events)
    elbow = calculate_elbow(features)
    clusters = apply_kmeans(features, elbow["optimal_k"])
    pca_result = apply_pca(features)
    categories = await get_smart_categories(user_id, days=90)
    
    # Generar gráficas
    elbow_chart = generate_elbow_chart(elbow["k_values"], elbow["inertias"], elbow["optimal_k"])
    pca_chart = generate_pca_chart(pca_result["components"], pca_result["variance_explained"], clusters["labels"])
    distribution_chart = generate_cluster_distribution_chart(categories["categories"])
    weekly_chart = generate_weekly_trend_chart(events)
    heatmap_chart = generate_hourly_heatmap_chart(events)
    regression = generate_regression_chart(events)
    
    return {
        "charts": {
            "elbow": elbow_chart,
            "pca": pca_chart,
            "distribution": distribution_chart,
            "weekly_trend": weekly_chart,
            "hourly_heatmap": heatmap_chart,
            "regression": regression["chart_base64"]
        },
        "metrics": {
            "optimal_k": elbow["optimal_k"],
            "silhouette": clusters["silhouette"],
            "davies_bouldin": clusters["davies_bouldin"],
            "calinski_harabasz": clusters["calinski_harabasz"],
            "pca_variance": pca_result["total_variance"],
            "r2_score": regression["r2_score"],
            "trend": regression["trend"],
            "prediction_30d_avg": regression["next_30_days_avg"]
        },
        "categories": categories["categories"],
        "confidence": clusters["quality"],
        "total_events": len(events),
        "days_analyzed": 90
    }