# Arquitectura de AulaConecta

```mermaid
flowchart LR
    U[Docentes y estudiantes<br/>navegador / celular] -->|HTTPS| APP

    subgraph RG["rg-aulaconecta-dev-&lt;región&gt;"]
        direction LR
        subgraph ASP["App Service Plan Linux B1"]
            APP["Web App<br/>FastAPI /api + React /"]
        end
        PG[("PostgreSQL Flexible<br/>B1ms · 32 GB")]
        ST[("Storage Account<br/>contenedor adjuntos")]
        KV["Key Vault (RBAC)<br/>DATABASE_URL · JWT_SECRET"]
        LOG["Log Analytics +<br/>Application Insights"]
        SIG["SignalR Free<br/>(opcional)"]
    end

    APP -->|SSL| PG
    APP -->|Managed Identity| ST
    APP -->|Key Vault references| KV
    APP -. telemetría .-> LOG
    APP -.-> SIG

    GH["GitHub Actions"] -->|OIDC · identidad federada| RG
```

## Decisiones

| Decisión | Motivo |
|---|---|
| Una sola Web App para API y frontend | Mismo origen: la cookie de sesión funciona sin CORS ni cookies de terceros; un solo recurso que pagar. |
| App Service en lugar de Static Web Apps | La policy de regiones de Azure for Students suele bloquear Static Web Apps. |
| PostgreSQL Flexible B1ms | Incluido 12 meses en el beneficio de estudiantes. |
| Key Vault con RBAC y Key Vault references | Ningún secreto en código, pipeline ni app settings en claro. |
| Storage sin claves compartidas | La app entra con su identidad administrada (`Storage Blob Data Contributor`). |
| GitHub → Azure con identidad administrada federada | Sin secretos en GitHub y sin App Registrations (el tenant universitario suele bloquearlas). |
| Rol de RBAC delegado con condición | La identidad de GitHub solo puede asignar 3 roles de datos; nunca Owner/Contributor. |
| Migraciones al arrancar (`startup.sh`) | El pipeline no necesita abrir el firewall de la BD a GitHub. |

## Mejoras para una fase siguiente
- VNet + acceso privado a PostgreSQL, Key Vault y Storage (Private Endpoints).
- SignalR para mensajes en tiempo real (hoy la app hace *polling* cada pocos segundos).
- Inicio de sesión con Google / Entra ID.
- Entorno `prod` con su propio `environments/prod.tfvars` y aprobación manual.
