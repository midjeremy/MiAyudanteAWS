#!/usr/bin/env bash
# CP-13: simulacro de restauración cronometrado (RTO ≤ 60 min, RPO ≤ 24 h), sin tocar producción.
#
# Se ejecuta en AWS CloudShell (us-east-1) con la sesión del Learner Lab:
#   bash simulacro_cp13.sh            # simulacro completo y limpieza al final
#   bash simulacro_cp13.sh --limpiar  # solo borra lo que haya quedado de un simulacro anterior
#
# Recupera el servicio en paralelo, como en un incidente real (procedimiento del CP-13):
#   1. RDS: restaura miayudante-db al último punto en el tiempo en una base nueva (miayudante-cp13).
#   2. EC2: lanza una instancia desde la última AMI miayudante-predeploy-* con la misma red, que apunta a esa base.
#      Al arrancar se le quitan los cron del ETL y del monitor, para que no escriba en producción ni en CloudWatch.
#   3. Verifica (a) a (e) contra la instancia nueva usando el dominio real (curl --resolve), así que también se
#      comprueba el certificado HTTPS.
# No mueve la IP elástica: producción sigue atendiendo. En un incidente real ese paso toma segundos
# (aws ec2 associate-address) y se suma al tiempo medido.
# Al final borra la instancia y la base del simulacro (la base sin snapshot final).
set -euo pipefail
export AWS_DEFAULT_REGION=us-east-1 AWS_PAGER=""

DB_PROD=miayudante-db
DB_SIM=miayudante-cp13
ETIQUETA=miayudante-cp13
DOMINIO=mi-ayudante.cl
EIP=13.216.6.45

ahora() { date -u +%s; }
hora() { local segundos=$1; date -u -d "@$segundos" '+%H:%M:%S UTC'; }
minutos() { local segundos=$1; awk -v s="$segundos" 'BEGIN { if (s >= 3600) printf "%d h %02d min", s / 3600, (s % 3600) / 60; else printf "%d min %02d s", s / 60, s % 60 }'; }
paso() { echo; echo "[$(date -u '+%H:%M:%S')] $*"; }

limpiar() {
  paso "Limpieza del simulacro"
  ids=$(aws ec2 describe-instances --filters "Name=tag:Name,Values=$ETIQUETA" \
        "Name=instance-state-name,Values=pending,running,stopping,stopped" \
        --query 'Reservations[].Instances[].InstanceId' --output text)
  if [[ -n "$ids" ]]; then
    aws ec2 terminate-instances --instance-ids $ids >/dev/null && echo "  Instancia(s) terminada(s): $ids"
  fi
  if aws rds describe-db-instances --db-instance-identifier "$DB_SIM" >/dev/null 2>&1; then
    aws rds delete-db-instance --db-instance-identifier "$DB_SIM" --skip-final-snapshot \
        --delete-automated-backups >/dev/null && echo "  Base $DB_SIM en eliminación (tarda unos minutos)"
  fi
  echo "  Listo. Producción no se modificó."
}

if [[ "${1:-}" = "--limpiar" ]]; then limpiar; exit 0; fi

# Si algo falla a mitad de camino, quedan recursos del simulacro: se avisa cómo borrarlos
trap 'echo; echo "El simulacro se detuvo antes de terminar. Para borrar lo creado: bash $0 --limpiar"' ERR

T0=$(ahora)
echo "CP-13 · simulacro de restauración · inicio (detección simulada): $(hora "$T0")"

# --- Datos de producción ------------------------------------------------------------------------------------
PROD=$(aws ec2 describe-addresses --public-ips "$EIP" --query 'Addresses[0].InstanceId' --output text)
read -r SUBRED SG CLAVE TIPO < <(aws ec2 describe-instances --instance-ids "$PROD" --query \
  'Reservations[0].Instances[0].[SubnetId, SecurityGroups[0].GroupId, KeyName, InstanceType]' --output text)
read -r CLASE GRUPO_SUBREDES SG_DB ENDPOINT_PROD ULTIMO_PUNTO < <(aws rds describe-db-instances \
  --db-instance-identifier "$DB_PROD" --query 'DBInstances[0].[DBInstanceClass, DBSubnetGroup.DBSubnetGroupName,
  VpcSecurityGroups[0].VpcSecurityGroupId, Endpoint.Address, LatestRestorableTime]' --output text)
read -r AMI AMI_NOMBRE < <(aws ec2 describe-images --owners self --filters 'Name=name,Values=miayudante-predeploy-*' \
  --query 'sort_by(Images, &CreationDate)[-1].[ImageId, Name]' --output text)
SNAP_FECHA=$(aws rds describe-db-snapshots --db-instance-identifier "$DB_PROD" --snapshot-type automated \
  --query 'sort_by(DBSnapshots, &SnapshotCreateTime)[-1].SnapshotCreateTime' --output text)
# El endpoint de la base nueva solo cambia el identificador: miayudante-db.xxxx → miayudante-cp13.xxxx
ENDPOINT_SIM="${DB_SIM}.${ENDPOINT_PROD#*.}"

echo "  Producción: $PROD ($TIPO) · base $DB_PROD ($CLASE)"
echo "  AMI más reciente: $AMI_NOMBRE ($AMI)"
echo "  Último punto restaurable de RDS: $ULTIMO_PUNTO · último snapshot automático: $SNAP_FECHA"

# --- 1. RDS: restaurar al último punto en el tiempo ----------------------------------------------------------
paso "1. Restaurando RDS en $DB_SIM (último punto en el tiempo)"
aws rds restore-db-instance-to-point-in-time --source-db-instance-identifier "$DB_PROD" \
  --target-db-instance-identifier "$DB_SIM" --use-latest-restorable-time --db-instance-class "$CLASE" \
  --db-subnet-group-name "$GRUPO_SUBREDES" --vpc-security-group-ids "$SG_DB" --no-publicly-accessible \
  --no-multi-az --no-deletion-protection --tags "Key=Name,Value=$ETIQUETA" >/dev/null

# --- 2. EC2: lanzar desde la AMI, en paralelo con la base ----------------------------------------------------
paso "2. Lanzando EC2 desde $AMI_NOMBRE"
DATOS_USUARIO=$(cat <<EOF
#!/bin/bash
# Simulacro CP-13: sin ETL ni monitor (no escribe en producción) y apuntando a la base restaurada
rm -f /etc/cron.d/miayudante-scraper /etc/cron.d/miayudante-monitor
systemctl stop gunicorn
sed -i "s|^DB_HOST=.*|DB_HOST=$ENDPOINT_SIM|" /home/ubuntu/MiAyudanteAWS/.env
until timeout 3 bash -c "</dev/tcp/$ENDPOINT_SIM/5432" 2>/dev/null; do sleep 10; done
systemctl restart gunicorn php8.5-fpm nginx
EOF
)
NUEVA=$(aws ec2 run-instances --image-id "$AMI" --instance-type "$TIPO" --subnet-id "$SUBRED" \
  --security-group-ids "$SG" --key-name "$CLAVE" --iam-instance-profile Name=LabInstanceProfile \
  --associate-public-ip-address --metadata-options HttpTokens=required \
  --user-data "$DATOS_USUARIO" --tag-specifications "ResourceType=instance,Tags=[{Key=Name,Value=$ETIQUETA}]" \
  --query 'Instances[0].InstanceId' --output text)
echo "  Instancia $NUEVA"
aws ec2 wait instance-running --instance-ids "$NUEVA"
IP=$(aws ec2 describe-instances --instance-ids "$NUEVA" --query 'Reservations[0].Instances[0].PublicIpAddress' --output text)
T_EC2=$(ahora); echo "  EC2 encendida en $(minutos $((T_EC2 - T0))) · IP temporal $IP"

paso "Esperando que la base restaurada esté disponible (suele tardar 10 a 20 min)"
# (el waiter de la CLI se rinde a los 30 min; aquí se espera hasta que el RTO ya no se pueda cumplir)
until [[ "$(aws rds describe-db-instances --db-instance-identifier "$DB_SIM" \
          --query 'DBInstances[0].DBInstanceStatus' --output text)" == available ]]; do
  [[ $(( $(ahora) - T0 )) -gt 5400 ]] && { echo "  La base no quedó disponible en 90 min"; exit 1; }
  sleep 30
done
T_RDS=$(ahora); echo "  RDS disponible en $(minutos $((T_RDS - T0)))"

# --- 3. Verificaciones del procedimiento ---------------------------------------------------------------------
URL="https://$DOMINIO"
C=(curl -s --max-time 60 --resolve "$DOMINIO:443:$IP")
paso "3. Verificaciones (contra $IP con el dominio $DOMINIO)"
until "${C[@]}" -o /dev/null "$URL/health/deep" -w '%{http_code}' | grep -q 200; do sleep 15; done
T_ARRIBA=$(ahora)

fallas=0
revisar() {
  local caso=$1 resultado=$2 detalle=$3
  if [[ $resultado == ok ]]; then echo "  OK    $caso · $detalle"; else echo "  FALLA $caso · $detalle"; fallas=$((fallas + 1)); fi
}

# (a) catálogo: ofertas por institución iguales a producción (el ETL no corre durante el simulacro)
for inst in inacap duoc; do
  sim=$("${C[@]}" "$URL/api/v1/ofertas/?page_size=1&institucion=$inst" | python3 -c 'import json,sys; print(json.load(sys.stdin)["count"])')
  prod=$(curl -s --max-time 30 "$URL/api/v1/ofertas/?page_size=1&institucion=$inst" | python3 -c 'import json,sys; print(json.load(sys.stdin)["count"])')
  [[ "$sim" = "$prod" ]] && r=ok || r=falla
  revisar "(a) catálogo $inst" $r "$sim ofertas restauradas, $prod en producción"
done

# (b) asistente: consulta sobre una carrera conocida (una llamada a OpenAI)
resp=$("${C[@]}" -X POST "$URL/templates/chat.php" -H 'Content-Type: application/json' \
  -d '{"mensaje":"¿Cuál es el arancel anual de Administración de Empresas en INACAP sede Antofagasta?","historial":[]}')
echo "$resp" | grep -q 'Antofagasta' && echo "$resp" | grep -q '\$' && r=ok || r=falla
revisar "(b) asistente" $r "$(echo "$resp" | cut -c1-140)"

# (c) comparador: /health/deep compara dos ofertas en menos de 2 s
salud=$("${C[@]}" "$URL/health/deep")
ms=$(echo "$salud" | python3 -c 'import json,sys; d=json.load(sys.stdin); print(d["milisegundos"] if d["estado"]=="ok" else 99999)')
[[ "$ms" -lt 2000 ]] && r=ok || r=falla
revisar "(c) comparador" $r "$salud"

# (d) HTTPS con certificado válido para el dominio (curl valida la cadena y el nombre)
"${C[@]}" -o /dev/null "$URL/" && r=ok || r=falla
fin_cert=$(echo | openssl s_client -connect "$IP:443" -servername "$DOMINIO" 2>/dev/null | openssl x509 -noout -enddate | cut -d= -f2)
revisar "(d) HTTPS" $r "certificado de $DOMINIO válido hasta $fin_cert"

# (e) inicio de sesión con JWT (cuenta temporal en la base del simulacro, que se borra al final)
correo="cp13-$(date +%s)@mi-ayudante.cl"; clave="Cp13-$(openssl rand -hex 6)!"
"${C[@]}" -o /dev/null -X POST "$URL/api/v1/auth/registro/" -H 'Content-Type: application/json' \
  -d "{\"correo\":\"$correo\",\"nombre\":\"Simulacro\",\"apellidos\":\"CP13\",\"password\":\"$clave\",\"acepta_privacidad\":true,\"mayor_14\":true}"
token=$("${C[@]}" -X POST "$URL/api/v1/auth/login/" -H 'Content-Type: application/json' \
  -d "{\"correo\":\"$correo\",\"password\":\"$clave\"}" | python3 -c 'import json,sys; print(json.load(sys.stdin).get("access",""))' 2>/dev/null || true)
perfil=$("${C[@]}" -o /dev/null -w '%{http_code}' "$URL/api/v1/auth/perfil/" -H "Authorization: Bearer $token")
[[ -n "$token" ]] && [[ "$perfil" = 200 ]] && r=ok || r=falla
revisar "(e) JWT" $r "login entrega token de acceso; /auth/perfil/ responde $perfil"

T_FIN=$(ahora)

# --- Resultado -----------------------------------------------------------------------------------------------
# --use-latest-restorable-time restaura al último punto leído al inicio (la base nueva informa None al crearse)
punto=$ULTIMO_PUNTO
rpo=$(( T0 - $(date -u -d "$punto" +%s) ))
rpo_snap=$(( T0 - $(date -u -d "$SNAP_FECHA" +%s) ))
rto=$(( T_FIN - T0 ))
echo
echo "=================== CP-13 · resultado ==================="
echo "Inicio (detección simulada) : $(hora "$T0")"
echo "EC2 desde AMI encendida     : +$(minutos $((T_EC2 - T0)))"
echo "RDS restaurada disponible   : +$(minutos $((T_RDS - T0)))"
echo "Sitio respondiendo          : +$(minutos $((T_ARRIBA - T0)))"
echo "Verificaciones terminadas   : +$(minutos "$rto")"
echo "RTO medido                  : $(minutos "$rto") (meta ≤ 60 min) → $([[ $rto -le 3600 ]] && echo CUMPLE || echo NO CUMPLE)"
echo "RPO punto en el tiempo      : $(minutos "$rpo") (restaurado a $punto) → $([[ $rpo -le 86400 ]] && echo CUMPLE || echo NO CUMPLE)"
echo "RPO con el snapshot diario  : $(minutos "$rpo_snap") (snapshot del $SNAP_FECHA) → $([[ $rpo_snap -le 86400 ]] && echo CUMPLE || echo NO CUMPLE)"
echo "Verificaciones con falla    : $fallas de 6"
echo "========================================================="

limpiar
