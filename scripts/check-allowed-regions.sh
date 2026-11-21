#!/usr/bin/env bash
# Muestra las regiones permitidas por la policy de Azure for Students.
# Uso: bash scripts/check-allowed-regions.sh
set -euo pipefail

echo "Suscripción activa:"
az account show --query "{nombre:name, id:id}" -o table
echo

echo "Regiones permitidas por policy:"
az policy assignment list --disable-scope-strict-match \
  --query "[].parameters.listOfAllowedLocations.value" -o tsv 2>/dev/null | tr '\t' '\n' | sort -u || true

echo
echo "Si la lista sale vacía, revisa en el portal: Policy > Assignments > 'Allowed resource deployment regions'."
echo "Elige una región de esa lista y ponla en infra/environments/dev.tfvars (location)."
