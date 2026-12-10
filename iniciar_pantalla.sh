#!/bin/bash
# ============================================================
# Abre la pantalla para el público en el monitor de la Raspberry,
# a pantalla completa (modo kiosko).
#
# Lo ejecuta solo el escritorio al encender (lo deja configurado
# instalar_inicio_automatico.sh). Se puede ejecutar a mano también:
#     ./iniciar_pantalla.sh
# Para salir del modo kiosko: Alt + F4
# ============================================================

URL="http://localhost:8000/pantalla"
CARPETA="$(cd "$(dirname "$0")" && pwd)"
REGISTRO="$CARPETA/registro_pantalla.log"
ESPERA_MAXIMA=600          # segundos esperando a que la app responda

echo "$(date '+%F %T') iniciar_pantalla.sh" >> "$REGISTRO"

# Si la pantalla ya está abierta, no abrir otra (solo se miran los procesos de Chromium)
if pgrep -a chromium | grep -q -- "--kiosk.*localhost:8000/pantalla"; then
    echo "  La pantalla ya estaba abierta" >> "$REGISTRO"
    exit 0
fi

# Esperar a que la app (el servicio estacion3) responda: al encender, la
# cámara y el modelo YOLO tardan unos segundos en cargar
for ((i = 0; i < ESPERA_MAXIMA; i++)); do
    if curl -sf -o /dev/null "$URL"; then
        break
    fi
    sleep 1
done
echo "  La app respondió después de ${i} s" >> "$REGISTRO"

# El navegador se llama distinto según la versión de Raspberry Pi OS
NAVEGADOR="$(command -v chromium-browser || command -v chromium)"
if [ -z "$NAVEGADOR" ]; then
    echo "  ERROR: no se encontró Chromium (sudo apt install chromium-browser)" >> "$REGISTRO"
    exit 1
fi

# --incognito y --password-store=basic: sin avisos de "restaurar páginas" ni de llavero
exec "$NAVEGADOR" --kiosk --incognito --noerrdialogs --disable-infobars \
    --disable-session-crashed-bubble --password-store=basic \
    --check-for-update-interval=31536000 --disable-features=Translate \
    "$URL" >> "$REGISTRO" 2>&1
