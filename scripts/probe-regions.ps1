# Prueba en cada región permitida si se puede crear App Service (F1/B1) y PostgreSQL Flexible.
# Crea planes de prueba en un RG temporal y los borra enseguida (costo: centavos).
# Uso:  powershell -ExecutionPolicy Bypass -File scripts\probe-regions.ps1
$regions = "southcentralus","westus","brazilsouth","chilecentral","eastus"
$rg = "rg-aulaconecta-probe"
az group create -n $rg -l southcentralus -o none

$result = foreach ($r in $regions) {
    Write-Host "Probando $r..." -ForegroundColor Cyan

    # PostgreSQL: motivo de restricción y versiones disponibles
    $pgJson = az postgres flexible-server list-skus -l $r -o json 2>$null
    $pg = $pgJson | ConvertFrom-Json
    $reason = if ($pg) { $pg[0].reason } else { "sin datos" }
    $v16 = ($pgJson | Select-String -Pattern '"name": "16"' -AllMatches).Matches.Count

    # App Service: intentar crear un plan F1 y uno B1 (y borrarlos)
    $plans = @{}
    foreach ($sku in "F1","B1") {
        $name = "probe-$($sku.ToLower())-$r"
        az appservice plan create -g $rg -n $name -l $r --sku $sku --is-linux -o none 2>$null
        $plans[$sku] = if ($LASTEXITCODE -eq 0) { "OK" } else { "NO" }
        if ($plans[$sku] -eq "OK") { az appservice plan delete -g $rg -n $name --yes -o none }
    }

    [pscustomobject]@{
        Region       = $r
        AppService_F1 = $plans["F1"]
        AppService_B1 = $plans["B1"]
        Postgres_v16 = if ($v16 -gt 0) { "SI ($v16)" } else { "NO" }
        Postgres_bloqueo = if ($reason) { $reason.Substring(0, [Math]::Min(60, $reason.Length)) } else { "-" }
    }
}

az group delete -n $rg --yes --no-wait
$result | Format-Table -AutoSize
