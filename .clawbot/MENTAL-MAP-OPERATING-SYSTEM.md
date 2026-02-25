# Mapa Mental de tu Sistema (Referencia)

## Organigrama IA (versión práctica)

### CEO (Tú)
- Define visión, prioridades y criterio de negocio.
- Aprueba dirección general y cambios estratégicos.

### COO / Orquestador (Mantis)
- Traduce objetivos a tareas ejecutables.
- Decide secuencia, riesgos y reglas de calidad.
- Asigna trabajo a workers y gestiona bloqueos.

### PMO / Tablero Operativo
- `check-tasks.sh`
- `render-telegram-summary.py`
- `progress-journal.md`

Función:
- Visibilidad en tiempo real (running/blocked/done).
- Reportes accionables (no solo logs).

### Dispatcher / Intake + Priorización
- `update-triage.py`
- `queue/backlog.json`
- `queue/next-task.json`

Función:
- Prioriza tareas por valor/riesgo.
- Mantiene el flujo continuo (evita inactividad).

### Prompt Architect
- `build-prompt.py`
- `context/business-context.json`
- `done-checklist.md`

Función:
- Compila prompts deterministas por tarea.
- Inyecta contexto de negocio + restricciones + criterios de aceptación.

### Worker Fleet (obreros automáticos)
- `run-worker.sh`
- `workers/*.sh`
- worktrees aislados + logs por tarea

Función:
- Ejecutar cambios concretos (commit/push/PR).
- Aislar cada tarea para evitar interferencias.

### Supervisor de Ejecución
- `execution-supervisor.py`
- `retry-policy.json`
- `escalations.md`

Función:
- Detecta estancamiento.
- Aplica nudges/reintentos/escalación.
- Exige owner+ETA para salir de bloqueos.

### Orchestrator Cycle (Loop de Producción)
- `orchestrate-cycle.py`

Flujo v1:
1. Triage
2. Promoción de tarea
3. Ejecución worker
4. Supervisión
5. Checker + resumen

---

## Estado de madurez actual

- Lite: ✅
- Robust: ✅
- Production-grade v1: ✅

Logros clave:
- Loop autónomo funcional.
- PR automática comprobada (PR #1).
- Estado operativo estable (sin bloqueos activos al cierre).

---

## Siguiente salto (Production-grade v2)

1) Auto-close inteligente por PR+CI
- Cerrar tareas automáticamente cuando PR/CI cumplan gates.

2) Score de calidad por tarea
- Medir entrega: tiempo, retries, bloqueos, tasa de éxito.

3) Selección de worker/modelo por tipo de tarea
- Routing adaptativo (backend/frontend/ops/review).

4) Memoria de aprendizaje
- Registrar patrones de prompts efectivos y errores recurrentes.

5) Mayor hardening operativo
- Reglas anti-loop, límites por ciclo, guardrails de costo.

---

## Regla de oro

Si el tablero dice “running” pero no hay commits verificables, no hay progreso real.
Siempre priorizar evidencia ejecutable: commit hash, PR, CI, estado de gates.
