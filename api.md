📚 API de Lumine - Documentación para Frontend
Base URL: http://192.168.1.2:8000

🔐 Autenticación
POST /auth/register
Registra un nuevo usuario.

typescript
const res = await fetch('http://192.168.1.2:8000/auth/register', {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({
    email: "usuario@email.com",
    password: "123456",
    full_name: "Nombre Completo"
  })
});
// Respuesta: { id, email, full_name, preferences }
POST /auth/login
Inicia sesión, devuelve token JWT.

typescript
const res = await fetch('http://192.168.1.2:8000/auth/login', {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({
    email: "usuario@email.com",
    password: "123456"
  })
});
// Respuesta: { access_token: "eyJ...", token_type: "bearer" }
// GUARDA EL TOKEN en localStorage
📅 Eventos (requieren token)
Todos requieren header: Authorization: Bearer <token>

GET /events
Obtiene eventos del usuario.

Query Param	Tipo	Ejemplo
start	ISO datetime	2026-01-01T00:00:00
end	ISO datetime	2026-01-31T23:59:59
typescript
// Todos los eventos
const res = await fetch('http://192.168.1.2:8000/events', {
  headers: { Authorization: `Bearer ${token}` }
});

// Eventos de enero 2026
const res = await fetch(
  'http://192.168.1.2:8000/events?start=2026-01-01T00:00:00&end=2026-01-31T23:59:59',
  { headers: { Authorization: `Bearer ${token}` } }
);
// Respuesta: Event[]
Tipo Event:

typescript
interface Event {
  id: string;
  user_id: string;
  title: string;
  description: string;
  start_datetime: string;  // "2026-01-15T09:00:00"
  end_datetime: string;
  all_day: boolean;
  event_type: "event" | "task";
  priority: "low" | "medium" | "high";
  location: string;
  metadata: {};
  created_by_lumine: boolean;
  created_at: string;
}
POST /events
Crea un evento manualmente.

typescript
const res = await fetch('http://192.168.1.2:8000/events', {
  method: 'POST',
  headers: {
    'Content-Type': 'application/json',
    Authorization: `Bearer ${token}`
  },
  body: JSON.stringify({
    title: "Reunión equipo",
    start_datetime: "2026-01-15T14:00:00",
    event_type: "event",
    priority: "high",
    location: "Sala 3"
  })
});
// Respuesta: Event creado
PUT /events/{id}
Actualiza un evento.

typescript
const res = await fetch(`http://192.168.1.2:8000/events/${eventId}`, {
  method: 'PUT',
  headers: {
    'Content-Type': 'application/json',
    Authorization: `Bearer ${token}`
  },
  body: JSON.stringify({ title: "Nuevo título" }) // Solo campos a cambiar
});
DELETE /events/{id}
Elimina un evento.

typescript
await fetch(`http://192.168.1.2:8000/events/${eventId}`, {
  method: 'DELETE',
  headers: { Authorization: `Bearer ${token}` }
});
// Respuesta: 204 No Content
💬 Chat de Texto
POST /chat
Hablar con Lumine por texto.

typescript
// Nueva conversación
const res = await fetch('http://192.168.1.2:8000/chat', {
  method: 'POST',
  headers: {
    'Content-Type': 'application/json',
    Authorization: `Bearer ${token}`
  },
  body: JSON.stringify({
    message: "Agendar cita dentista el lunes 10am",
    conversation_id: null
  })
});
// Respuesta: { response: "✅ He agendado...", conversation_id: "abc123" }

// Continuar conversación (mantiene contexto)
const res = await fetch('http://192.168.1.2:8000/chat', {
  method: 'POST',
  headers: {
    'Content-Type': 'application/json',
    Authorization: `Bearer ${token}`
  },
  body: JSON.stringify({
    message: "¿Qué tengo el lunes?",
    conversation_id: "abc123"  // ← Mismo ID para contexto
  })
});
🎤 Chat de Voz
POST /chat/voice
Enviar audio, recibe texto + audio de respuesta.

typescript
// Grabar audio → convertir a base64 → enviar
const res = await fetch('http://192.168.1.2:8000/chat/voice', {
  method: 'POST',
  headers: {
    'Content-Type': 'application/json',
    Authorization: `Bearer ${token}`
  },
  body: JSON.stringify({
    audio_base64: "base64delaudio...",
    conversation_id: null
  })
});
// Respuesta:
// {
//   text: "✅ He agendado...",
//   transcription: "agendar cita dentista...",
//   audio_base64: "base64delaudiorespuesta...",
//   conversation_id: "abc123"
// }
POST /chat/voice/upload
Igual pero enviando archivo en lugar de base64.

typescript
const formData = new FormData();
formData.append('audio', audioBlob, 'audio.webm');
formData.append('conversation_id', conversationId || '');

const res = await fetch('http://192.168.1.2:8000/chat/voice/upload', {
  method: 'POST',
  headers: { Authorization: `Bearer ${token}` },
  body: formData
});
POST /chat/tts
Convierte texto a voz (para escuchar respuestas del chat).

typescript
const res = await fetch('http://192.168.1.2:8000/chat/tts', {
  method: 'POST',
  headers: {
    'Content-Type': 'application/json',
    Authorization: `Bearer ${token}`
  },
  body: JSON.stringify({ text: "Hola, ¿cómo estás?" })
});
// Respuesta: { audio_base64: "base64delmp3..." }
GET /chat/voice/preview
Muestra de voz de Lumine (sin autenticación).

typescript
// Abrir directamente en navegador:
window.open('http://192.168.1.2:8000/chat/voice/preview');
// O descargar:
const res = await fetch('http://192.168.1.2:8000/chat/voice/preview');
const blob = await res.blob();
const url = URL.createObjectURL(blob);
const audio = new Audio(url);
audio.play();
📊 Tabla Resumen
Método	Ruta	Auth	Body	Respuesta
POST	/auth/register	❌	{email, password, full_name}	User
POST	/auth/login	❌	{email, password}	{access_token, token_type}
GET	/events	✅	Query: ?start=&end=	Event[]
POST	/events	✅	Event (sin id)	Event
PUT	/events/{id}	✅	Partial<Event>	Event
DELETE	/events/{id}	✅	-	204
POST	/chat	✅	{message, conversation_id}	{response, conversation_id}
POST	/chat/voice	✅	{audio_base64, conversation_id}	{text, transcription, audio_base64, conversation_id}
POST	/chat/voice/upload	✅	FormData	{text, transcription, audio_base64, conversation_id}
POST	/chat/tts	✅	{text}	{audio_base64}
GET	/chat/voice/preview	❌	-	Audio MP3
🎯 Flujos Completos
Flujo de Chat de Texto
text
Login → Obtener token
         ↓
POST /chat { message: "agendar reunión mañana 3pm" }
         ↓
Recibir { response: "✅ agendado", conversation_id: "abc" }
         ↓
POST /chat { message: "¿qué tengo mañana?", conversation_id: "abc" }
         ↓
Recibir { response: "Tienes: reunión 3pm" }
Flujo de Chat de Voz
text
Login → Obtener token
         ↓
Grabar audio (MediaRecorder API)
         ↓
Convertir a base64
         ↓
POST /chat/voice { audio_base64, conversation_id: null }
         ↓
Recibir { text, transcription, audio_base64, conversation_id }
         ↓
Mostrar texto + reproducir audio (new Audio())
Flujo de Agenda
text
Login → Obtener token
         ↓
GET /events?start=2026-07-01T00:00:00&end=2026-07-31T23:59:59
         ↓
Recibir Event[]
         ↓
Mostrar en calendario
         ↓
Click en día → filtrar eventos de esa fecha
🛠️ Archivo API completo para React
typescript
// src/api/lumineApi.ts

const BASE_URL = 'http://192.168.1.2:8000';

// ===== TIPOS =====
export interface User {
  id: string;
  email: string;
  full_name: string;
  preferences: Record<string, any>;
}

export interface Event {
  id: string;
  user_id: string;
  title: string;
  description: string;
  start_datetime: string;
  end_datetime: string;
  all_day: boolean;
  event_type: 'event' | 'task';
  priority: 'low' | 'medium' | 'high';
  location: string;
  metadata: Record<string, any>;
  created_by_lumine: boolean;
  created_at: string;
}

export interface ChatResponse {
  response: string;
  conversation_id: string;
}

export interface VoiceChatResponse {
  text: string;
  transcription: string;
  audio_base64: string | null;
  conversation_id: string | null;
  error: string | null;
}

// ===== HELPERS =====
function getToken(): string | null {
  return localStorage.getItem('access_token');
}

async function request<T>(endpoint: string, options: RequestInit = {}): Promise<T> {
  const token = getToken();
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...(options.headers as Record<string, string> || {}),
  };
  if (token) headers['Authorization'] = `Bearer ${token}`;

  const res = await fetch(`${BASE_URL}${endpoint}`, { ...options, headers });
  if (!res.ok) {
    const error = await res.json().catch(() => ({}));
    throw new Error(error.detail || `Error ${res.status}`);
  }
  if (res.status === 204) return {} as T;
  return res.json();
}

// ===== API =====
export const lumineApi = {
  // Auth
  register: (email: string, password: string, fullName: string) =>
    request<User>('/auth/register', {
      method: 'POST',
      body: JSON.stringify({ email, password, full_name: fullName }),
    }),

  login: async (email: string, password: string) => {
    const data = await request<{ access_token: string }>('/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    });
    if (data.access_token) localStorage.setItem('access_token', data.access_token);
    return data;
  },

  logout: () => localStorage.removeItem('access_token'),
  isAuthenticated: () => !!localStorage.getItem('access_token'),

  // Events
  getEvents: (start?: string, end?: string) => {
    const params = new URLSearchParams();
    if (start) params.append('start', start);
    if (end) params.append('end', end);
    const query = params.toString() ? `?${params}` : '';
    return request<Event[]>(`/events${query}`);
  },

  createEvent: (event: Partial<Event>) =>
    request<Event>('/events', { method: 'POST', body: JSON.stringify(event) }),

  updateEvent: (id: string, event: Partial<Event>) =>
    request<Event>(`/events/${id}`, { method: 'PUT', body: JSON.stringify(event) }),

  deleteEvent: (id: string) =>
    request<void>(`/events/${id}`, { method: 'DELETE' }),

  // Chat
  chat: (message: string, conversationId: string | null = null) =>
    request<ChatResponse>('/chat', {
      method: 'POST',
      body: JSON.stringify({ message, conversation_id: conversationId }),
    }),

  // Voz
  voiceChat: (audioBase64: string, conversationId: string | null = null) =>
    request<VoiceChatResponse>('/chat/voice', {
      method: 'POST',
      body: JSON.stringify({ audio_base64: audioBase64, conversation_id: conversationId }),
    }),

  textToSpeech: (text: string) =>
    request<{ audio_base64: string }>('/chat/tts', {
      method: 'POST',
      body: JSON.stringify({ text }),
    }),

  getVoicePreview: () => `${BASE_URL}/chat/voice/preview`,
};
🎨 Páginas que puedes diseñar
Página	Endpoints que usa	Funcionalidad
Login	POST /auth/login	Formulario email + contraseña
Register	POST /auth/register	Formulario nombre + email + contraseña
Dashboard	GET /events	Resumen del día, próximas tareas
Chat	POST /chat	Conversación con Lumine
Chat de Voz	POST /chat/voice	Grabar audio, recibir respuesta hablada
Calendario	GET /events	Vista mensual/semanal con eventos
Perfil	GET /events (stats)	Datos del usuario, cerrar sesión