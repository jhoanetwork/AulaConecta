# Guía de despliegue en Azure (paso a paso)

Esta guía se hace **una sola vez**. Después, todo cambio que llegue a `main` se despliega solo con GitHub Actions.

## 0. Requisitos en tu PC
- Azure CLI (`az`), Terraform ≥ 1.9, GitHub CLI (`gh`) y Git.
- `az login` con la cuenta de **Azure for Students** y `gh auth login` con tu cuenta de GitHub.
- El repo es privado: los *environments* de GitHub en repos privados requieren GitHub Pro, que viene gratis con el
  GitHub Student Developer Pack. Si no lo tienes, activa el Student Pack o vuelve público el repo.

## 1. Elegir la región permitida
```bash
az account set --subscription "<nombre o id de la suscripción de estudiantes>"
bash scripts/check-allowed-regions.sh
```
Elige una región de la lista y confirma que tenga PostgreSQL Flexible Server:
```bash
az postgres flexible-server list-skus --location <region> -o table | head
```
En Windows, prueba de verdad las cuotas (App Service F1/B1 y PostgreSQL) de cada región con:
```powershell
powershell -ExecutionPolicy Bypass -File scripts\probe-regions.ps1
```
Escribe una región con todo en OK en `infra/environments/dev.tfvars` (`location = "..."`).
En esta suscripción quedó `brazilsouth`: eastus y southcentralus tienen PostgreSQL restringido, y en westus el SKU `Standard_B1ms` aparece en el catálogo pero falla con `SkuNotAvailable` al crearlo. Si te pasa algo así, prueba creando un servidor de verdad (ver historial del PR #19) o usa `postgres_location`.

## 2. Registrar los proveedores de recursos (una vez por suscripción)
```bash
for ns in Microsoft.Web Microsoft.DBforPostgreSQL Microsoft.KeyVault Microsoft.Storage \
          Microsoft.OperationalInsights Microsoft.Insights Microsoft.ManagedIdentity \
          Microsoft.SignalRService Microsoft.Consumption; do
  az provider register --namespace "$ns"
done
```

## 3. Bootstrap: estado remoto + identidad de GitHub
```bash
cd infra/bootstrap
cp terraform.tfvars.example terraform.tfvars   # completa subscription_id, location y owner_email
terraform init
terraform apply
```
Al final verás el output `gh_commands`. Cópialo y ejecútalo desde la raíz del repo para crear las variables
(son identificadores, no secretos):
```bash
terraform output -raw gh_commands | bash
gh variable set OWNER_EMAIL --body "tu-correo@ejemplo.com"
gh variable set OWNER_OBJECT_ID --body "$(az ad signed-in-user show --query id -o tsv)"
```
> El estado del bootstrap queda en `infra/bootstrap/terraform.tfstate` (ignorado por git). Guárdalo en un lugar
> seguro; si lo pierdes, la infraestructura sigue funcionando pero tendrías que importar esos recursos para cambiarlos.

## 4. Crear el environment `dev` en GitHub
```bash
gh api -X PUT repos/jhoanetwork/AulaConecta/environments/dev
```
Opcional: en *Settings → Environments → dev* agrega revisores obligatorios para aprobar cada despliegue.

## 5. Desplegar
1. Fusiona el PR a `main`.
2. **Infraestructura (Terraform)** crea los recursos (unos 10–15 minutos; PostgreSQL es el más lento).
3. Al terminar, **Aplicación (API + Web)** se dispara solo, despliega la app y prueba `/api/health`.
4. La URL queda en el resumen del workflow (`https://app-aulaconecta-dev-...azurewebsites.net`).

## 6. Usuarios de demostración
Con `seed_demo = true` la app crea usuarios de prueba la primera vez que arranca:

| Rol | Correo |
|---|---|
| Estudiante | `valentina.lopez@aulaconecta.edu.co` |
| Docente | `ana.torres@aulaconecta.edu.co` |
| Coordinación (admin) | `coordinacion@aulaconecta.edu.co` |

La contraseña es aleatoria y está en Key Vault:
```bash
az keyvault secret show --vault-name <kv-aulaconecta-dev-xxxxx> -n seed-password --query value -o tsv
```

## Cuidar el crédito
- El App Service B1 cobra por hora aunque nadie lo use. Para pausar: `az webapp stop -n <app> -g <rg>`
  (y `az postgres flexible-server stop -n <psql> -g <rg>`). Para volver: `start`.
- Para bajar a gratis: `app_service_sku = "F1"` en `dev.tfvars` (sin always_on ni health check).
- El presupuesto de 20 USD/mes te avisa al correo al 50 %, 80 % y 100 %.
- Para borrar todo al final del semestre: `terraform -chdir=infra destroy -var-file=environments/dev.tfvars`
  (con `backend.hcl` configurado) y luego el bootstrap.

## Problemas comunes
| Síntoma | Causa probable |
|---|---|
| `RequestDisallowedByPolicy` | La región no está en la lista permitida (paso 1). |
| `AuthorizationFailed` al crear role assignments | El bootstrap no se aplicó o falta `OWNER_OBJECT_ID`/`AZURE_*`. |
| `AADSTS700213: No matching federated identity` | El `sub` del token no coincide. GitHub usa el formato `repo:owner@id/repo@id:...` en repos nuevos: revisa `github_oidc_subject_repo` en el bootstrap. |
| La app responde 503 en `/api/health` | Mira *Log stream* de la Web App; suele ser la referencia a Key Vault aún sin permisos (espera 5 min y reinicia). |
| Error al crear el presupuesto (`budget`) | Algunas ofertas no permiten budgets por API: pon `enable_budget = false` y créalo desde el portal (Cost Management). |
