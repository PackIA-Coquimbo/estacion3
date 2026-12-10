#!/bin/bash
# ============================================================
# Deja la Raspberry de la Estación 3 lista para partir sola al encenderla:
#   1. La app (cámara + clasificación + envío a E4 y E5) como servicio del
#      sistema: parte al encender, sin que nadie inicie sesión, y si se cae
#      vuelve a partir sola.
#   2. El monitor abre la pantalla para el público a pantalla completa.
#   3. El escritorio entra sin pedir contraseña y la pantalla no se apaga.
#
# Se ejecuta UNA vez, en la carpeta del proyecto, SIN sudo (lo pide cuando
# hace falta):
#     bash instalar_inicio_automatico.sh
# Para quitar el inicio automático (por ejemplo, para trabajar a mano):
#     bash instalar_inicio_automatico.sh --quitar
# ============================================================
set -e

CARPETA="$(cd "$(dirname "$0")" && pwd)"
USUARIO="$(id -un)"
SERVICIO="/etc/systemd/system/estacion3.service"
AUTOARRANQUE="$HOME/.config/autostart"
PANTALLA="$AUTOARRANQUE/estacion3-pantalla.desktop"

if [ "$(id -u)" -eq 0 ]; then
    echo "Ejecútenlo sin sudo:  bash instalar_inicio_automatico.sh"
    exit 1
fi

# ---------- Quitar ----------
if [ "$1" = "--quitar" ]; then
    sudo systemctl disable --now estacion3.service 2> /dev/null || true
    sudo rm -f "$SERVICIO"
    sudo systemctl daemon-reload
    rm -f "$PANTALLA"
    echo "Listo: la Estación 3 ya no parte sola al encender."
    echo "Para abrirla a mano:  ./iniciar_estacion3.sh"
    exit 0
fi

echo "== Estación 3: inicio automático =="
echo "Carpeta: $CARPETA   Usuario: $USUARIO"

if [ ! -x "$CARPETA/venv/bin/python3" ]; then
    echo "ERROR: falta el entorno de Python ($CARPETA/venv). Ver el paso 4 de GUIA_RASPBERRY_PI.md"
    exit 1
fi

# ---------- 1. Desactivar los autoarranques antiguos de la guía ----------
# (si quedan, la app se abriría dos veces y la segunda no podría usar el puerto 8000)
mkdir -p "$AUTOARRANQUE/desactivados"
for antiguo in estacion3.desktop pantalla-publico.desktop; do
    if [ -f "$AUTOARRANQUE/$antiguo" ]; then
        mv "$AUTOARRANQUE/$antiguo" "$AUTOARRANQUE/desactivados/"
        echo "  Autoarranque antiguo desactivado: $antiguo (quedó en $AUTOARRANQUE/desactivados)"
    fi
done
# Una app abierta a mano también ocuparía el puerto 8000
if pgrep -u "$USUARIO" -f "app_estacion3.py" > /dev/null; then
    echo "  Cerrando la app que estaba abierta a mano..."
    pkill -u "$USUARIO" -f "app_estacion3.py" || true
    sleep 2
fi

# ---------- 2. La app como servicio del sistema ----------
echo "  Creando el servicio estacion3 (pide la contraseña de la Raspberry)..."
sudo tee "$SERVICIO" > /dev/null << FIN
[Unit]
Description=Estacion 3 PackIA: camara, calibre y envio a E4 y E5
After=network.target

[Service]
User=$USUARIO
WorkingDirectory=$CARPETA
ExecStart=$CARPETA/venv/bin/python3 $CARPETA/app_estacion3.py
Environment=PYTHONUNBUFFERED=1
Restart=always
RestartSec=3
StandardOutput=append:$CARPETA/registro_ejecucion.log
StandardError=append:$CARPETA/registro_ejecucion.log

[Install]
WantedBy=multi-user.target
FIN
sudo systemctl daemon-reload
sudo systemctl enable estacion3.service > /dev/null 2>&1
sudo systemctl restart estacion3.service
echo "  Servicio estacion3 activado"

# ---------- 3. La pantalla para el público al entrar al escritorio ----------
chmod +x "$CARPETA/iniciar_pantalla.sh" "$CARPETA/iniciar_estacion3.sh"
cat > "$PANTALLA" << FIN
[Desktop Entry]
Type=Application
Name=Estacion 3 - pantalla para el publico
Exec=$CARPETA/iniciar_pantalla.sh
X-GNOME-Autostart-enabled=true
FIN
echo "  Pantalla para el público configurada ($PANTALLA)"

# ---------- 4. Escritorio sin contraseña y pantalla siempre encendida ----------
if command -v raspi-config > /dev/null; then
    sudo raspi-config nonint do_boot_behaviour B4   # entrar al escritorio sin contraseña
    sudo raspi-config nonint do_blanking 1          # no apagar la pantalla
    echo "  Escritorio sin contraseña y pantalla siempre encendida"
else
    echo "  AVISO: no hay raspi-config; activen a mano el inicio de sesión automático"
fi

# ---------- 5. Comprobar que la app responde ----------
echo -n "  Esperando a que la app responda"
for i in $(seq 1 60); do
    if curl -sf -o /dev/null http://localhost:8000/pantalla; then
        echo " ... OK (${i} s)"
        break
    fi
    echo -n "."
    sleep 1
done
if ! curl -sf -o /dev/null http://localhost:8000/pantalla; then
    echo
    echo "  AVISO: la app todavía no responde. Revisen:  tail -n 30 $CARPETA/registro_ejecucion.log"
fi

echo
echo "Listo. Al encender, la Raspberry abre sola la app y la pantalla para el público."
echo "  Probarlo ahora:          sudo reboot"
echo "  Ver si la app funciona:  systemctl status estacion3"
echo "  Ver lo que va pasando:   tail -f $CARPETA/registro_ejecucion.log"
echo "  Después de un git pull:  sudo systemctl restart estacion3"
echo "  Quitar el inicio solo:   bash instalar_inicio_automatico.sh --quitar"
