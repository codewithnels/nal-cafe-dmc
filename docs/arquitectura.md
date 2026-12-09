# Arquitectura de CaféDMC

Diagramas como código (C4 en Mermaid). Se ven en GitHub, en VS Code con la extensión
"Markdown Preview Mermaid Support" o en https://mermaid.live.

## 1. Contexto (C4 nivel 1)

```mermaid
flowchart LR
    cliente["Cliente de la cafetería"] -->|hace pedidos| sistema["Sistema CaféDMC"]
    dev["Desarrollador"] -->|pide cambios| agente["Agente IA"]
    agente -->|"lee, consulta y modifica (MCP + RAG)"| sistema
```

## 2. Contenedores (C4 nivel 2)

```mermaid
flowchart LR
    ui["Pantalla Streamlit"] -->|HTTP JSON| api["API FastAPI"]
    api --> cat["Contexto catálogo"]
    api --> ped["Contexto pedidos"]
    cat --> db[("SQLite cafe.db")]
    ped --> db
    agente["Agente IA"] -->|MCP| mcp["Servidores MCP"]
    mcp -->|solo lectura| db
    mcp -->|escrituras| api
    mcp -->|búsqueda semántica| idx[("Índice Chroma .chroma/")]
    mcp -->|lectura restringida| repo["Archivos del repo"]
```

## 3. Componentes de la API (C4 nivel 3)

```mermaid
flowchart LR
    subgraph API["API FastAPI (app/)"]
        main["main.py\nFastAPI + routers"]
        catalogo["catalogo.py\n/productos"]
        pedidos["pedidos.py\n/pedidos"]
        clientes["clientes.py\n/clientes"]
        modelos["modelos.py\ncontratos Pydantic"]
        dbpy["db.py\nconexión por petición"]
    end
    main --> catalogo
    main --> pedidos
    main --> clientes
    catalogo --> modelos
    pedidos --> modelos
    clientes --> modelos
    catalogo --> dbpy
    pedidos --> dbpy
    clientes --> dbpy
    dbpy --> sqlite[("SQLite cafe.db")]
```

## 4. Servidores MCP

```mermaid
flowchart LR
    agente["Agente IA"] --> fs["cafe-archivos\nfs_server.py"]
    agente --> dbs["cafe-db\ndb_server.py"]
    agente --> rag["cafe-contexto\nrag_server.py"]
    fs -->|"solo dentro del repo, sin .env/.git/data"| repo["Archivos"]
    dbs -->|"mode=ro + autorizador + 50 filas"| sqlite[("SQLite")]
    dbs -->|"crear_pedido / anular_pedido"| api["API FastAPI"]
    dbs --> audit["logs/auditoria.jsonl"]
    rag --> chroma[("Chroma .chroma/")]
```

## 5. Modelo de datos (entidad-relación)

```mermaid
erDiagram
    categorias ||--o{ productos : agrupa
    productos ||--o{ detalle_pedido : aparece_en
    clientes ||--o{ pedidos : hace
    pedidos ||--|{ detalle_pedido : contiene

    categorias {
        INTEGER id PK
        TEXT nombre UK
    }
    productos {
        INTEGER id PK
        TEXT nombre UK
        INTEGER categoria_id FK
        REAL precio "CHECK > 0"
        INTEGER stock "CHECK >= 0"
        INTEGER activo "0 o 1"
    }
    clientes {
        INTEGER id PK
        TEXT nombre
        TEXT email UK
    }
    pedidos {
        INTEGER id PK
        INTEGER cliente_id FK
        TEXT fecha
        TEXT estado "pendiente, pagado, entregado, anulado"
        REAL total
    }
    detalle_pedido {
        INTEGER id PK
        INTEGER pedido_id FK
        INTEGER producto_id FK
        INTEGER cantidad "CHECK > 0"
        REAL precio_unitario "precio del momento"
    }
```

- `detalle_pedido.precio_unitario` guarda el precio del momento de la compra (registro histórico).
- Índices en `productos(categoria_id)`, `pedidos(cliente_id)`, `pedidos(estado)` y `detalle_pedido(pedido_id)`.
