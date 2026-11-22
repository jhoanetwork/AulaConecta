variable "subscription_id" {
  description = "ID de la suscripción de Azure."
  type        = string
}

variable "environment" {
  description = "Entorno: dev o prod."
  type        = string

  validation {
    condition     = contains(["dev", "prod"], var.environment)
    error_message = "environment debe ser dev o prod."
  }
}

variable "location" {
  description = "Región permitida por la policy de Azure for Students."
  type        = string
}

variable "owner_email" {
  description = "Correo del propietario (tag y destinatario de las alertas de presupuesto)."
  type        = string

  validation {
    condition     = can(regex("^[^@\\s]+@[^@\\s]+\\.[^@\\s]+$", var.owner_email))
    error_message = "owner_email debe ser un correo válido."
  }
}

variable "owner_object_id" {
  description = "Object ID de tu usuario en Entra ID (az ad signed-in-user show --query id -o tsv). Te da lectura de secretos en Key Vault."
  type        = string
  default     = ""
}

variable "seed_demo" {
  description = "Siembra datos de demostración al arrancar (solo si la base está vacía)."
  type        = bool
  default     = true
}

variable "repository_url" {
  description = "URL del repositorio (tag)."
  type        = string
  default     = "https://github.com/jhoanetwork/AulaConecta"
}

variable "app_service_sku" {
  description = "SKU del App Service Plan. B1 recomendado; F1 para ahorrar (sin always_on)."
  type        = string
  default     = "B1"

  validation {
    condition     = contains(["F1", "B1", "B2", "B3"], var.app_service_sku)
    error_message = "Use F1, B1, B2 o B3."
  }
}

variable "postgres_location" {
  description = "Región de PostgreSQL. Vacío = la misma de la app. Útil si la suscripción no permite el SKU en esa región."
  type        = string
  default     = ""
}

variable "postgres_sku" {
  description = "SKU de PostgreSQL Flexible Server."
  type        = string
  default     = "B_Standard_B1ms"
}

variable "postgres_storage_mb" {
  description = "Almacenamiento de PostgreSQL en MB (32768 = 32 GB, incluido en el beneficio)."
  type        = number
  default     = 32768
}

variable "postgres_allowed_ips" {
  description = "IPs públicas que pueden conectarse a PostgreSQL (por ejemplo la del desarrollador)."
  type        = map(string)
  default     = {}
}

variable "enable_signalr" {
  description = "Crea Azure SignalR Service (Free) para tiempo real."
  type        = bool
  default     = false
}

variable "enable_llm" {
  description = "Habilita la capa generativa de AulaBot. La API key se guarda a mano en Key Vault (gemini-api-key o anthropic-api-key)."
  type        = bool
  default     = true
}

variable "llm_provider" {
  description = "Proveedor de IA generativa: gemini o anthropic."
  type        = string
  default     = "gemini"

  validation {
    condition     = contains(["gemini", "anthropic"], var.llm_provider)
    error_message = "llm_provider debe ser gemini o anthropic."
  }
}

variable "llm_model" {
  description = "Modelo del proveedor. Vacío = el predeterminado (gemini-flash-latest o claude-haiku-5-5)."
  type        = string
  default     = ""
}

variable "enable_budget" {
  description = "Crea un presupuesto mensual con alertas."
  type        = bool
  default     = true
}

variable "monthly_budget_usd" {
  description = "Monto del presupuesto mensual en USD."
  type        = number
  default     = 20
}

variable "budget_start_date" {
  description = "Primer día del mes en que inicia el presupuesto (YYYY-MM-01T00:00:00Z)."
  type        = string
  default     = "2026-12-01T00:00:00Z"
}

variable "log_retention_days" {
  description = "Retención de Log Analytics en días."
  type        = number
  default     = 30
}

variable "region_short_names" {
  description = "Abreviaturas de región para nombres."
  type        = map(string)
  default = {
    eastus             = "eus"
    eastus2            = "eus2"
    centralus          = "cus"
    southcentralus     = "scus"
    westus             = "wus"
    westus2            = "wus2"
    westus3            = "wus3"
    northcentralus     = "ncus"
    canadacentral      = "cac"
    brazilsouth        = "brs"
    mexicocentral      = "mxc"
    chilecentral       = "clc"
    westeurope         = "weu"
    northeurope        = "neu"
    swedencentral      = "sec"
    spaincentral       = "spc"
    francecentral      = "frc"
    germanywestcentral = "gwc"
    polandcentral      = "plc"
    italynorth         = "itn"
    uksouth            = "uks"
    switzerlandnorth   = "szn"
    austriaeast        = "ate"
    israelcentral      = "ilc"
    uaenorth           = "uaen"
    koreacentral       = "krc"
    japaneast          = "jpe"
    southeastasia      = "sea"
    eastasia           = "ea"
    centralindia       = "inc"
    australiaeast      = "aue"
    malaysiawest       = "myw"
  }
}
