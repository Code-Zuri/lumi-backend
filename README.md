# 📚 API de Lumine - Documentación Completa

API REST para Lumine, el asistente personal inteligente. Construida con FastAPI, MongoDB y múltiples modelos de IA (OpenAI/Gemini).

---

## 🌐 URL Base
http://localhost:8000

text

---

## 🔐 Autenticación

La API usa **JWT (JSON Web Tokens)** para autenticación. Incluye el token en el header:
Authorization: Bearer <tu_token>

text

---

### `POST /auth/register`

Registra un nuevo usuario en Lumine.

**Request Body:**
```json
{
  "email": "usuario@email.com",
  "password": "contraseña123",
  "full_name": "Nombre Completo"
}
Response (201 Created):

json
{
  "id": "6a4b25f571d77a9a019fc109",
  "email": "usuario@email.com",
  "full_name": "Nombre Completo",
  "preferences": {}
}
Errores:

Código	Mensaje	Causa
400	El email ya está registrado	Email duplicado
422	Validation Error	Datos inválidos (email mal formado)
POST /auth/login
Inicia sesión y obtiene un token JWT.

Request Body:

json
{
  "email": "usuario@email.com",
  "password": "contraseña123"
}
Response (200 OK):

json
{
  "access_token": "eyJhbGciOiJIUzI1NiIs...",
  "token_type": "bearer"
}
Errores:

Código	Mensaje	Causa
401	Credenciales incorrectas	Email o contraseña incorrectos
422	Validation Error	JSON mal formado
💡 El token expira ACCESS_TOKEN_EXPIRE_MINUTES (por defecto 10080 min = 7 días)

📅 Eventos (CRUD)
Todos estos endpoints requieren autenticación.

GET /events
Obtiene los eventos del usuario autenticado.

Query Parameters (opcionales):

Parámetro	Tipo	Descripción	Ejemplo
start	string (ISO 8601)	Fecha inicio del rango	2024-01-15T00:00:00
end	string (ISO 8601)	Fecha fin del rango	2024-01-15T23:59:59
Ejemplos:

text
GET /events
GET /events?start=2024-01-15T00:00:00
GET /events?start=2024-01-15T00:00:00&end=2024-01-15T23:59:59
Response (200 OK):

json
[
  {
    "id": "6a4b2714ac042c65791ba132",
    "user_id": "6a4b25f571d77a9a019fc109",
    "title": "Reunión con el equipo",
    "description": "Sala 3",
    "start_datetime": "2024-01-15T09:00:00",
    "end_datetime": "2024-01-15T10:00:00",
    "all_day": false,
    "event_type": "event",
    "priority": "high",
    "location": "Oficina",
    "metadata": {},
    "created_by_lumine": true,
    "created_at": "2024-01-14T15:30:00"
  }
]
POST /events
Crea un nuevo evento manualmente.

Request Body:

json
{
  "title": "Ir al gimnasio",
  "description": "Pierna y espalda",
  "start_datetime": "2024-01-15T07:00:00",
  "end_datetime": "2024-01-15T08:30:00",
  "all_day": false,
  "event_type": "task",
  "priority": "medium",
  "location": "Gimnasio FitLife",
  "metadata": {}
}
Campo	Tipo	Requerido	Valores
title	string	✅ Sí	Cualquier texto
start_datetime	datetime (ISO)	✅ Sí	YYYY-MM-DDTHH:MM:SS
end_datetime	datetime (ISO)	❌ No	Por defecto: start + 1h
event_type	string	❌ No	"event" (cita) o "task" (tarea)
priority	string	❌ No	"low", "medium", "high"
location	string	❌ No	Ubicación física
all_day	boolean	❌ No	true/false
description	string	❌ No	Detalles adicionales
Response (201 Created):

json
{
  "id": "6a4b2714ac042c65791ba133",
  "user_id": "6a4b25f571d77a9a019fc109",
  "title": "Ir al gimnasio",
  "description": "Pierna y espalda",
  "start_datetime": "2024-01-15T07:00:00",
  "end_datetime": "2024-01-15T08:30:00",
  "all_day": false,
  "event_type": "task",
  "priority": "medium",
  "location": "Gimnasio FitLife",
  "metadata": {},
  "created_by_lumine": false,
  "created_at": "2024-01-14T16:00:00"
}
PUT /events/{event_id}
Actualiza un evento existente. Solo envía los campos que quieras cambiar.

Request Body (parcial):

json
{
  "title": "Gimnasio - Día de pierna",
  "priority": "high"
}
Response (200 OK): El evento actualizado completo.

Errores:

Código	Causa
404	Evento no encontrado o no pertenece al usuario
DELETE /events/{event_id}
Elimina un evento permanentemente.

Response (204 No Content): Sin cuerpo de respuesta.

Errores:

Código	Causa
404	Evento no encontrado o no pertenece al usuario
💬 Chat con IA
Requiere autenticación.

POST /chat
Habla con Lumine en lenguaje natural. Ella agendará eventos, consultará tu agenda o conversará contigo.

Request Body:

json
{
  "message": "Agendar reunión con el equipo el viernes a las 15:00",
  "conversation_id": null
}
Campo	Tipo	Requerido	Descripción
message	string	✅ Sí	Tu mensaje en lenguaje natural
conversation_id	string o null	❌ No	ID para mantener contexto. null = nueva conversación
Response (200 OK):

json
{
  "response": "✅ He agendado 'Reunión con el equipo' para el 19/01/2024 a las 15:00. ¿Necesitas algo más?",
  "conversation_id": "6a4b2714ac042c65791ba131"
}
💡 Guarda el conversation_id para mantener el contexto en mensajes futuros.

Ejemplos de mensajes que entiende Lumine
Mensaje	Acción
"Agendar cita con el doctor mañana a las 10"	Crea un evento
"Tengo reunión con Juan el lunes 9am"	Crea un evento
"Recordarme comprar leche el viernes"	Crea una tarea
"¿Qué tengo el miércoles?"	Consulta la agenda
"¿Cuál es mi próximo evento?"	Consulta la agenda
"Hola, ¿cómo estás?"	Respuesta conversacional
"Gracias"	Respuesta conversacional
Mantener una conversación
json
// Primer mensaje (nueva conversación)
{
  "message": "Agendar cita dentista el lunes 10am",
  "conversation_id": null
}
// Respuesta:
{
  "response": "✅ He agendado 'Cita dentista' para el 15/01/2024 a las 10:00.",
  "conversation_id": "abc123def456"
}

// Segundo mensaje (misma conversación)
{
  "message": "¿Qué tengo el lunes?",
  "conversation_id": "abc123def456"
}
// Lumine recordará el contexto de la conversación anterior
🧠 Sistema de IA Multi-Modelo
Lumine usa un sistema de fallback automático:

text
1. OpenAI (GPT-3.5-turbo)    ← Primero intenta
2. Gemini (gemini-2.0-flash)  ← Si OpenAI falla
3. Error                      ← Si ambos fallan
Configuración en variables de entorno:

env
OPENAI_API_KEY=sk-...    # API Key de OpenAI (opcional)
GEMINI_API_KEY=AIza...   # API Key de Gemini (opcional, gratis)
Si solo configuras una, Lumine usará esa. Si configuras ambas, intentará OpenAI primero.

🗄️ Modelo de Datos
Event
typescript
{
  _id: ObjectId,              // ID único de MongoDB
  user_id: ObjectId,          // Referencia al usuario dueño
  title: string,              // Título del evento/tarea
  description: string,        // Descripción opcional
  start_datetime: Date,       // Fecha y hora de inicio
  end_datetime: Date,         // Fecha y hora de fin
  all_day: boolean,           // ¿Es todo el día?
  event_type: "event"|"task", // Tipo de actividad
  priority: "low"|"medium"|"high", // Prioridad
  location: string,           // Ubicación física
  metadata: object,           // Datos extra (flexible)
  created_by_lumine: boolean, // ¿Creado por IA?
  created_at: Date            // Fecha de creación
}
Conversation
typescript
{
  _id: ObjectId,
  user_id: ObjectId,
  messages: [
    {
      role: "user" | "assistant",
      content: string,
      timestamp: Date
    }
  ],
  created_at: Date
}
Memory Episode
typescript
{
  _id: ObjectId,
  user_id: ObjectId,
  content: string,          // Contenido del recuerdo
  created_at: Date
}
🚀 Códigos de Estado HTTP
Código	Significado	Cuándo ocurre
200	OK	Petición exitosa (GET, PUT, login)
201	Created	Recurso creado (registro, nuevo evento)
204	No Content	Eliminado exitosamente (DELETE)
400	Bad Request	Datos duplicados o inválidos
401	Unauthorized	Token faltante, inválido o expirado
404	Not Found	Recurso no encontrado
422	Unprocessable Content	Error de validación de datos
500	Internal Server Error	Error del servidor o IA no disponible
🧪 Ejemplos con cURL
1. Registro de usuario
bash
curl -X POST http://localhost:8000/auth/register \
  -H "Content-Type: application/json" \
  -d '{
    "email": "test@email.com",
    "password": "123456",
    "full_name": "Test User"
  }'
2. Iniciar sesión (guarda el token)
bash
curl -X POST http://localhost:8000/auth/login \
  -H "Content-Type: application/json" \
  -d '{
    "email": "test@email.com",
    "password": "123456"
  }'
3. Crear evento manualmente
bash
curl -X POST http://localhost:8000/events \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer TU_TOKEN_AQUI" \
  -d '{
    "title": "Reunión importante",
    "start_datetime": "2024-01-15T14:00:00",
    "event_type": "event",
    "priority": "high",
    "location": "Sala 3"
  }'
4. Hablar con Lumine (agendar por chat)
bash
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer TU_TOKEN_AQUI" \
  -d '{
    "message": "Agendar gimnasio mañana a las 7 de la mañana",
    "conversation_id": null
  }'
5. Consultar eventos del día
bash
curl "http://localhost:8000/events?start=2024-01-15T00:00:00&end=2024-01-15T23:59:59" \
  -H "Authorization: Bearer TU_TOKEN_AQUI"
6. Actualizar un evento
bash
curl -X PUT http://localhost:8000/events/EVENT_ID_AQUI \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer TU_TOKEN_AQUI" \
  -d '{
    "priority": "high",
    "location": "Sala 5"
  }'
7. Eliminar un evento
bash
curl -X DELETE http://localhost:8000/events/EVENT_ID_AQUI \
  -H "Authorization: Bearer TU_TOKEN_AQUI"
📦 Variables de Entorno (.env)
Crea un archivo .env en la raíz del backend con estas variables:

env
# MongoDB Atlas
MONGODB_URI=mongodb+srv://usuario:contraseña@cluster.mongodb.net/lumine?retryWrites=true&w=majority

# JWT
SECRET_KEY=clave-super-secreta-y-larga-genera-una-propia
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=10080

# OpenAI (opcional - si no se configura, usa solo Gemini)
OPENAI_API_KEY=sk-...

# Google Gemini (opcional - si no se configura, usa solo OpenAI)
GEMINI_API_KEY=AIza...
🏗️ Estructura del Backend
text
backend/
├── app/
│   ├── main.py              # Punto de entrada FastAPI
│   ├── core/                # Configuración y seguridad
│   │   ├── config.py        # Variables de entorno (Settings)
│   │   ├── security.py      # JWT + hash de contraseñas (bcrypt)
│   │   └── dependencies.py  # Inyección de dependencias (get_current_user)
│   ├── db/
│   │   └── mongodb.py       # Conexión a MongoDB Atlas + helpers
│   ├── models/              # Esquemas Pydantic (validación)
│   │   ├── user.py          # UserRegister, UserLogin, UserOut, Token
│   │   ├── event.py         # EventBase, EventCreate, EventUpdate, EventOut
│   │   └── chat.py          # ChatMessage
│   ├── routers/             # Endpoints de la API
│   │   ├── auth.py          # /auth/register, /auth/login
│   │   ├── events.py        # /events CRUD
│   │   └── chat.py          # /chat (procesamiento IA)
│   └── services/            # Lógica de negocio
│       ├── nlp_service.py   # Motor de IA (OpenAI + Gemini + fallback)
│       └── memory_service.py # Memoria contextual y conversaciones
├── .env                     # Variables de entorno (NO SUBIR A GIT)
├── .env.example             # Plantilla de variables de entorno
├── requirements.txt         # Dependencias de Python
└── README.md                # Esta documentación
🔒 Seguridad
Aspecto	Implementación
Contraseñas	Hasheadas con bcrypt (nunca en texto plano)
Autenticación	JWT con expiración configurable
Autorización	Cada usuario solo accede a sus propios eventos
Conexión DB	MongoDB Atlas con TLS/SSL
CORS	Habilitado para desarrollo (restringir en producción)
Validación	Pydantic valida todos los datos de entrada
