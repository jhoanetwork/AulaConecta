# Componente de IA: AulaBot y consultas inteligentes

## Qué es
Un componente de **procesamiento de lenguaje natural (NLP)** que corre dentro de la API de AulaConecta
(`apps/api/app/ai/`), con scikit-learn. No usa servicios externos: el texto nunca sale de la plataforma.

| Función | Dónde se ve | Para qué |
|---|---|---|
| **Asistente de consultas** | Consultas académicas → *Nueva consulta* | Mientras el estudiante escribe, sugiere la asignatura, estima la urgencia y muestra consultas ya resueltas o anuncios parecidos. |
| **Priorización por urgencia** | Bandeja del docente + notificaciones | Cada consulta nueva se clasifica como alta/media/baja; las urgentes llegan con 🔴 y aparecen primero. |
| **AulaBot (chatbot)** | Botón flotante en todas las pantallas | Entiende la intención del mensaje y responde con datos reales del usuario: entregas, tutorías, anuncios, mensajes, progreso o respuestas a dudas. |
| **Panel de IA** | Menú → *Inteligencia artificial* | Ficha técnica de los modelos y métricas de impacto (para docentes). |

## Análisis técnico

### Entradas
- Texto libre: título y descripción de la consulta, o el mensaje a AulaBot.
- Contexto del usuario: cursos en los que está (para restringir la sugerencia y la búsqueda).
- Base de conocimiento: consultas con respuesta del docente y anuncios que el usuario **ya puede ver**.
- Datos de entrenamiento: `app/ai/data/consultas_entrenamiento.csv` (80 consultas etiquetadas por curso y
  urgencia) y `app/ai/data/intenciones_aulabot.csv` (61 frases etiquetadas en 9 intenciones). El modelo de
  curso además **aprende de las consultas reales** que se van creando en la plataforma.

### Procesamiento
1. **Normalización:** minúsculas, sin tildes ni signos (`"¿Mañana el PARCIAL?"` → `"manana el parcial"`), sin palabras vacías.
2. **Vectorización TF-IDF** con dos vistas del texto: palabras (1–2 gramas, para el tema) y n-gramas de
   caracteres (3–5, para tolerar errores de digitación como “derivda” o “javscript”).
3. **Clasificación:** regresión logística multiclase (una por tarea: curso, urgencia, intención), con pesos
   balanceados. Devuelve probabilidades → la clase más probable es la predicción y su probabilidad es la confianza.
4. **Modelo híbrido de urgencia:** si el texto trae señales de plazo inmediato (*hoy, mañana, urgente, vence,
   en una hora…*) y el modelo no dijo “alta”, una regla lo corrige. Así se combina aprendizaje con conocimiento del dominio.
5. **Explicabilidad:** se muestran las palabras que más empujaron la decisión (peso del modelo × TF-IDF).
6. **Recomendación:** similitud coseno entre el texto y cada documento de la base de conocimiento; se muestran
   los 3 más parecidos por encima de un umbral (0,12).
7. **AulaBot:** si la intención tiene confianza < 35 %, se trata como duda académica y se busca en la base de conocimiento.

### Salidas
- Asignatura sugerida + confianza + palabras clave + alternativas.
- Urgencia (alta/media/baja) + confianza + señales detectadas + método (`modelo` o `hibrido`).
- Lista de consultas/anuncios similares con su respuesta y porcentaje de similitud.
- Respuesta de AulaBot con accesos directos (entregas, tutorías, anuncios…).
- Métricas de uso sin texto (tabla `ai_events`): intención, confianza, sugerencias útiles.

### Calidad (validación cruzada estratificada, 5 particiones)
| Modelo | Ejemplos | Precisión aprox. |
|---|---|---|
| Asignatura | 80 (+ consultas reales) | ~63–68 % |
| Urgencia | 80 | ~73 % (más la regla de plazos) |
| Intención de AulaBot | 61 | ~64 % |

Son valores honestos para un dataset pequeño. Mejoran a medida que se crean consultas reales (el modelo de
asignatura se reentrena con ellas) y ampliando los CSV de entrenamiento.

### Cómo mejora la solución
- Dudas repetidas se resuelven al instante con respuestas que ya dio un docente (**autoservicio**).
- El docente atiende primero lo urgente (consultas con plazo inmediato).
- Menos consultas mal clasificadas en la asignatura equivocada.
- Un solo punto de entrada (AulaBot) para saber “qué tengo pendiente”.

## Ventajas y limitaciones
**Ventajas:** sin costo de API, sin enviar datos a terceros, respuesta en milisegundos, explicable, funciona
igual en local y en Azure.

**Limitaciones:** no “genera” texto como un LLM (responde con información existente); dataset pequeño, así que
puede equivocarse con preguntas ambiguas; solo español; la urgencia es una estimación, no reemplaza el criterio del docente.

## Consideraciones éticas
- **Privacidad:** el texto no sale de AulaConecta; las sugerencias solo usan información que el usuario ya
  puede ver (las consultas privadas de otros nunca se recomiendan — hay prueba automática de esto).
- **Minimización de datos:** de cada uso solo se guarda intención y confianza, nunca el mensaje.
- **Transparencia:** se muestra la confianza, las palabras clave y un aviso de que la IA puede equivocarse.
- **Humano en el centro:** la IA sugiere; el estudiante decide la asignatura y el docente decide la prioridad final.
- **Sesgos:** el dataset es pequeño y escrito por el equipo; puede favorecer ciertas formas de preguntar.
  Se mitiga con pesos balanceados y con datos reales de uso.

## Pruebas
`apps/api/tests/test_ai.py` (8 pruebas): normalización, entrenamiento y métricas, urgencia híbrida,
asistente (curso + urgencia + similares), privacidad, intenciones del chatbot, permisos del panel y
notificación de urgencias al docente.
