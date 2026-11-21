variable "subscription_id" {
  description = "ID de la suscripción Azure for Students (az account show --query id -o tsv)."
  type        = string
}

variable "location" {
  description = "Región PERMITIDA por la policy de la suscripción (ver scripts/check-allowed-regions.sh)."
  type        = string
}

variable "owner_email" {
  description = "Correo del propietario, usado en el tag 'propietario'."
  type        = string

  validation {
    condition     = can(regex("^[^@\\s]+@[^@\\s]+\\.[^@\\s]+$", var.owner_email))
    error_message = "owner_email debe ser un correo válido."
  }
}

variable "github_repository" {
  description = "Repositorio en formato owner/repo."
  type        = string
  default     = "jhoanetwork/AulaConecta"
}

variable "github_oidc_subject_repo" {
  description = <<-EOT
    Cómo aparece el repo en el "sub" del token OIDC de GitHub. Los repos nuevos usan el formato
    inmutable owner@<id>/repo@<id>. Obtén los IDs con:
      gh api repos/<owner>/<repo> --jq '"\(.owner.login)@\(.owner.id)/\(.name)@\(.id)"'
  EOT
  type        = string
  default     = "jhoanetwork@151594483/AulaConecta@1466870859"
}

variable "github_environments" {
  description = "Environments de GitHub que pueden desplegar (deben existir en Settings > Environments)."
  type        = list(string)
  default     = ["dev"]
}

variable "region_short_names" {
  description = "Abreviaturas de región para los nombres de los recursos."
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
