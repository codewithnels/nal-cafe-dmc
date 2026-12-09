# ADR-0002: Monolito modular en lugar de microservicios

- Estado: Aceptada
- Fecha: 2026-12-09

## Contexto
CaféDMC tiene dos contextos de negocio: catálogo (categorías, productos, precio, stock) y pedidos
(clientes, pedidos, detalle). Crear un pedido debe validar y descontar stock en la misma operación.
El equipo es de una persona y el dominio todavía se está descubriendo. El agente de IA trabaja mejor
con un solo repositorio, un solo comando de pruebas y contratos explícitos.

## Decisión
Empezar como monolito modular: un proceso FastAPI con un módulo (router) por contexto
(`app/catalogo.py`, `app/pedidos.py`, `app/clientes.py`) y contratos Pydantic en `app/modelos.py`.
Cada contexto es dueño de sus tablas; pedidos solo lee precio y stock del catálogo.

## Consecuencias
- (+) La transacción pedido + stock es local (`with con:`): todo o nada, sin sagas ni eventos.
- (+) Un despliegue, un `pytest`, un AGENTS.md: menos contexto que el agente debe cargar.
- (+) Los límites ya existen en el código: separar un servicio después es mover un router.
- (−) No se puede escalar el catálogo por separado.
- (−) La disciplina de "no tocar tablas de otro contexto" depende de revisión y pruebas, no del despliegue.

## Alternativas consideradas
- Microservicios (un proceso por contexto): escalado independiente, pero la transacción pedido +
  stock se vuelve distribuida (consistencia eventual, compensaciones) y se multiplican despliegues,
  monitoreo y contratos entre servicios. No se justifica con un equipo pequeño.

## Condición de revisión
Reevaluar si: (a) hay equipos distintos con ritmos de cambio diferentes para catálogo y pedidos,
(b) el catálogo necesita escalar por separado (p. ej. consultas públicas masivas), o (c) migramos a
una base que permita varios escritores y aparece la necesidad de desplegar por separado.
