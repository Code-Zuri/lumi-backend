# 📚 LumineIA API - Manual Técnico

**Versión:** 1.0.0  
**Última actualización:** Julio 2026  
**Stack:** FastAPI + MongoDB + OpenAI + Gemini + ElevenLabs + Scikit-Learn

---

## 📖 Introducción

LumineIA es un asistente personal inteligente que combina **inteligencia artificial conversacional**, **gestión de agenda** y **machine learning no supervisado** para ayudar a los usuarios a organizar su tiempo, descubrir patrones de productividad y recibir sugerencias personalizadas.

La API está construida sobre **FastAPI** (Python 3.13), utiliza **MongoDB Atlas** como base de datos, y se apoya en múltiples modelos de IA con un sistema de **fallback automático**: OpenAI (GPT-3.5/4o) → Gemini (Google) → respuesta de respaldo.

El sistema incluye **tres planes** (One gratuito, Nexus intermedio, Quantum premium) que desbloquean funcionalidades progresivamente: desde gestión básica de eventos hasta machine learning predictivo con PCA, K-Means y método del codo.

---

## 🏗️ Estructura del Proyecto
backend/
├── app/
│ ├── main.py # Punto de entrada FastAPI
│ ├── core/
│ │ ├── config.py # Variables de entorno (Settings)
│ │ ├── security.py # JWT + hash de contraseñas (bcrypt)
│ │ └── dependencies.py # Inyección de dependencias
│ ├── db/
│ │ └── mongodb.py # Conexión MongoDB + helpers
│ ├── models/
│ │ ├── user.py # Esquemas de usuario
│ │ ├── event.py # Esquemas de eventos
│ │ ├── chat.py # Esquemas de chat
│ │ ├── voice.py # Esquemas de voz
│ │ └── plan.py # Esquemas de planes
│ ├── routers/
│ │ ├── auth.py # Autenticación (register/login)
│ │ ├── events.py # CRUD de eventos
│ │ ├── chat.py # Chat de texto
│ │ ├── voice.py # Chat de voz (Whisper + ElevenLabs)
│ │ ├── plans.py # Gestión de planes
│ │ └── insights.py # ML Insights (PCA, K-Means, Codo)
│ └── services/
│ ├── nlp_service.py # Motor de IA conversacional
│ ├── voice_service.py # Transcripción + síntesis de voz
│ ├── memory_service.py # Memoria contextual
│ ├── ml_service.py # Machine Learning no supervisado
│ └── usage_service.py # Control de límites por plan
├── .env # Variables de entorno
├── requirements.txt # Dependencias Python
└── README.md # Este manual

text

---

## 🔐 Autenticación

La API usa **JWT (JSON Web Tokens)**. Todas las rutas protegidas requieren:
Authorization: Bearer <access_token>

text

### Flujo de autenticación

1. El usuario se registra en `POST /auth/register`
2. Inicia sesión en `POST /auth/login` y recibe un `access_token`
3. El token se envía en el header de todas las peticiones protegidas
4. El token expira según `ACCESS_TOKEN_EXPIRE_MINUTES` (por defecto 10080 min = 7 días)

---

## 🌐 Todas las Rutas

### 1. Autenticación

| Método | Ruta | Auth | Body | Respuesta |
|--------|------|------|------|-----------|
| `POST` | `/auth/register` | ❌ | `{email, password, full_name, plan?}` | `201` Usuario creado |
| `POST` | `/auth/login` | ❌ | `{email, password}` | `200` `{access_token, token_type}` |

### 2. Planes

| Método | Ruta | Auth | Descripción |
|--------|------|------|-------------|
| `GET` | `/api/plans` | ❌ | Lista los 3 planes disponibles |
| `GET` | `/api/plans/me` | ✅ | Plan actual + uso + upgrades disponibles |
| `POST` | `/api/plans/change` | ✅ | Cambiar de plan `{plan: "lumine_nexus"}` |

### 3. Eventos (CRUD)

| Método | Ruta | Auth | Query/Body | Respuesta |
|--------|------|------|------------|-----------|
| `GET` | `/events/` | ✅ | `?start=ISO&end=ISO` | `200` Array de eventos |
| `POST` | `/events/` | ✅ | `{title, start_datetime, ...}` | `201` Evento creado |
| `PUT` | `/events/{id}` | ✅ | Campos a modificar | `200` Evento actualizado |
| `DELETE` | `/events/{id}` | ✅ | - | `204` Sin contenido |

### 4. Chat de Texto

| Método | Ruta | Auth | Body | Respuesta |
|--------|------|------|------|-----------|
| `POST` | `/chat/` | ✅ | `{message, conversation_id}` | `{response, conversation_id}` |

### 5. Chat de Voz

| Método | Ruta | Auth | Body | Respuesta |
|--------|------|------|------|-----------|
| `POST` | `/chat/voice` | ✅ | `{audio_base64, conversation_id}` | `{text, transcription, audio_base64, conversation_id}` |
| `POST` | `/chat/voice/upload` | ✅ | `FormData (audio)` | Idem |
| `POST` | `/chat/tts` | ✅ | `{text}` | `{audio_base64}` |
| `GET` | `/chat/voice/preview` | ❌ | - | Audio MP3 |

### 6. Insights (Machine Learning)

| Método | Ruta | Plan mínimo | Descripción |
|--------|------|-------------|-------------|
| `GET` | `/api/insights/summary` | One | Resumen básico semanal |
| `GET` | `/api/insights/categories` | Nexus | Categorías inteligentes (K-Means + Gemini) |
| `GET` | `/api/insights/productivity` | Nexus | Patrones de productividad |
| `GET` | `/api/insights/routine` | Quantum | Rutina diaria sugerida (PCA) |
| `GET` | `/api/insights/predictions` | Quantum | Predicciones de carga semanal |

---

## 🧠 Machine Learning No Supervisado

### ¿Cómo funciona?

LumineIA analiza los eventos del usuario en segundo plano usando técnicas de **machine learning no supervisado**. El usuario nunca ve términos técnicos; solo recibe sugerencias útiles en lenguaje natural.

### El Pipeline de ML
Extracción de características
↓

PCA (Análisis de Componentes Principales)
↓

Método del Codo (Elbow Method)
↓

K-Means (Clustering)
↓

Gemini/OpenAI nombra las categorías
↓

Generación de insights en lenguaje natural

text

### 1. Extracción de Características

De cada evento se extraen 5 características numéricas:

| Característica | Descripción | Rango |
|----------------|-------------|-------|
| `hour_of_day` | Hora del día (9.5 = 9:30 AM) | 0 - 23.99 |
| `day_of_week` | Día de la semana | 0 (Lunes) - 6 (Domingo) |
| `duration` | Duración en horas | 0 - 24 |
| `priority_num` | Prioridad numérica | 0 (baja), 1 (media), 2 (alta) |
| `is_task` | ¿Es tarea? | 0 (evento), 1 (tarea) |

### 2. PCA (Análisis de Componentes Principales)

**¿Qué hace?** Reduce las 5 dimensiones a 2-3 componentes principales que capturan la mayor variabilidad de los datos.

**¿Para qué sirve?** Encuentra correlaciones ocultas entre variables. Por ejemplo:
- "Los eventos matutinos suelen ser de alta prioridad"
- "Las tareas tienden a ser más cortas que los eventos"
- "Los fines de semana tienes eventos sociales largos"

**¿Qué ve el usuario?** "Eres más productivo los martes por la mañana"

### 3. Método del Codo (Elbow Method)

**¿Qué hace?** Determina automáticamente el número óptimo de grupos (K) para K-Means.

**¿Cómo funciona?**
1. Se entrena K-Means con K=1, 2, 3, ..., 10
2. Se calcula la inercia (WCSS) para cada K
3. Se grafica K vs Inercia
4. El "codo" (punto de máxima curvatura) indica el K óptimo
Inercia
|
| * K=1: 1000
| *
| * K=2: 400
| * K=3: 150 ← CODO (óptimo)
| __ K=4: 120
| ___ K=5: 110
|_____________ K
3 es el óptimo

text

**¿Qué ve el usuario?** "Tus actividades se agrupan naturalmente en 4 categorías"

### 4. K-Means (Clustering)

**¿Qué hace?** Agrupa los eventos en K categorías basándose en similitud de características.

**¿Cómo funciona?**
1. Inicializa K centroides aleatorios
2. Asigna cada evento al centroide más cercano
3. Recalcula los centroides como el promedio de los eventos asignados
4. Repite hasta convergencia

**¿Qué ve el usuario?** Categorías con nombres descriptivos, iconos y colores.

### 5. Nombrado de Categorías con IA

Los clusters se envían a Gemini (o GPT-3.5) que analiza los títulos reales y genera nombres descriptivos:

| Títulos del cluster | Nombre generado por IA |
|---------------------|------------------------|
| "Reunión equipo", "Presentación cliente", "Planificación" | "Trabajo" |
| "Gimnasio", "Correr 5K", "Yoga" | "Ejercicio y salud" |
| "Cena con amigos", "Café con Juan", "Cine" | "Vida social" |

Si la IA no está disponible, usa un sistema de palabras clave como fallback.

### 6. Métricas de Evaluación (internas, no visibles al usuario)

| Métrica | Descripción | Valor ideal |
|---------|-------------|-------------|
| **Silhouette Score** | Qué tan bien separados están los clusters | > 0.5 (Alta calidad) |
| **Davies-Bouldin Index** | Similitud entre clusters | < 0.5 (mejor) |
| **Calinski-Harabasz** | Dispersión entre clusters | Mayor es mejor |
| **Inercia (WCSS)** | Suma de distancias intra-cluster | Usada en el método del codo |

---

## 🎤 Sistema de Voz

### Flujo completo
Usuario habla → App graba audio (webm)
↓
POST /chat/voice { audio_base64 }
↓
Backend: Whisper (OpenAI) → texto
↓
Backend: LLM (GPT-3.5 → Gemini fallback) → respuesta
↓
Backend: ElevenLabs → audio MP3
↓
Respuesta: { text, transcription, audio_base64 }

text

### Sistema de Fallback

| Componente | Primario | Fallback | Si ambos fallan |
|-----------|----------|----------|-----------------|
| Transcripción | Whisper (OpenAI) | - | Error: "No pude entender" |
| LLM | GPT-3.5/4o (OpenAI) | Gemini (Google) | Error: "Fuera de servicio" |
| Voz | ElevenLabs | - | Solo texto |

---

## 💰 Sistema de Planes

### Lumine One (Gratis)
- 50 eventos/mes, 20 conversaciones/día
- Modelo IA estándar (Gemini)
- Sin voz, sin ML avanzado
- Historial de 7 días

### Lumine Nexus ($4.99/mes)
- 500 eventos/mes, 100 conversaciones/día
- Modelo IA avanzado (GPT-3.5 + Gemini)
- Voz: 30 min/mes (Whisper) + 20 min/mes (ElevenLabs)
- ML: Categorías inteligentes, patrones de productividad
- Historial de 30 días

### Lumine Quantum ($9.99/mes)
- Ilimitado
- Modelo IA premium (GPT-4o + Gemini)
- Voz ilimitada
- ML: PCA, K-Means, método del codo, rutinas, predicciones
- Exportar datos, API personal
- Historial de 12 meses

---

## 🔄 Flujo de Datos Completo
Usuario se registra (elige plan o usa gratis)
↓

Usuario agrega eventos (manual, chat texto, chat voz)
↓

Eventos se guardan en MongoDB
↓

Cada noche (o al acumular 10+ eventos):

Se extraen características numéricas

Se aplica PCA para reducción de dimensionalidad

Método del codo encuentra K óptimo

K-Means agrupa eventos en K categorías

IA nombra las categorías

Se generan insights en lenguaje natural
↓

Usuario ve insights en su Dashboard:

"Tus actividades se agrupan en 4 categorías"

"Eres más productivo los martes"

"Sugerimos esta rutina diaria"

text

---

## 🧪 Ejemplos de Uso

### Registrar usuario con plan Quantum

```bash
curl -X POST http://localhost:8000/auth/register \
  -H "Content-Type: application/json" \
  -d '{"email":"user@email.com","password":"123456","full_name":"Usuario","plan":"lumine_quantum"}'
Crear eventos para alimentar el ML
bash
for i in {1..10}; do
  curl -X POST http://localhost:8000/events/ \
    -H "Authorization: Bearer $TOKEN" \
    -H "Content-Type: application/json" \
    -d "{\"title\":\"Evento $i\",\"start_datetime\":\"2026-07-$(printf '%02d' $((RANDOM%30+1)))T$((RANDOM%24)):00:00\",\"event_type\":\"event\",\"priority\":\"medium\"}"
done
Obtener categorías inteligentes
bash
curl http://localhost:8000/api/insights/categories \
  -H "Authorization: Bearer $TOKEN"
Respuesta esperada
json
{
  "categories": [
    {
      "name": "Trabajo y proyectos",
      "icon": "briefcase",
      "color": "#6C63FF",
      "count": 5,
      "examples": ["Reunión equipo", "Entrega proyecto", "Presentación cliente"]
    },
    {
      "name": "Ejercicio y salud",
      "icon": "dumbbell",
      "color": "#FFD93D",
      "count": 3,
      "examples": ["Gimnasio", "Correr 5K", "Yoga"]
    }
  ],
  "confidence": "Alta",
  "message": "Encontré 2 tipos de actividades en tu agenda."
}
🔒 Seguridad
Aspecto	Implementación
Contraseñas	Hasheadas con bcrypt
Autenticación	JWT con expiración de 7 días
Autorización	Cada usuario solo accede a sus propios eventos
Conexión DB	MongoDB Atlas con TLS/SSL
Validación	Pydantic valida todos los datos de entrada
CORS	Configurado para desarrollo
📦 Variables de Entorno (.env)
env
MONGODB_URI=mongodb+srv://user:pass@cluster.mongodb.net/lumine
SECRET_KEY=clave-secreta-larga
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=10080
OPENAI_API_KEY=sk-...
GEMINI_API_KEY=AIza...
ELEVENLABS_API_KEY=...
LUMINEIA_VOICE_ID=HrR3HzLVohs1r0HwGZxD
🚀 Despliegue
bash
# 1. Clonar repositorio
git clone https://github.com/lumineia/backend.git
cd backend

# 2. Crear entorno virtual
python -m venv venv
source venv/bin/activate  # Linux/Mac
venv\Scripts\activate     # Windows

# 3. Instalar dependencias
pip install -r requirements.txt

# 4. Configurar .env
cp .env.example .env
# Editar .env con tus claves

# 5. Ejecutar
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
📞 Soporte
Para reportar bugs o sugerir funcionalidades, contacta al equipo de LumineIA.

Versión: 1.0.0 | Stack: FastAPI + MongoDB + OpenAI + Gemini + ElevenLabs + Scikit-Learn