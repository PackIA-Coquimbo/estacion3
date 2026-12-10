# 🍓 Guía para dejar lista la Raspberry Pi — Estación 3

Guía paso a paso para instalar la Estación 3 en la Raspberry Pi, trabajando desde **dos computadores: uno con Windows y un Mac**. Donde los pasos cambian según el computador, aparecen las dos versiones.

> **Resumen:** la Raspberry hace el trabajo en la línea (cámara + app). Los computadores sirven para **grabar la microSD**, **conectarse a la Raspberry por la red** y **ver la app en el navegador**. El código se cambia en el computador, se sube a GitHub y la Raspberry lo baja con `git pull`.

## Índice

0. [Qué se necesita](#0-qué-se-necesita)
1. [Grabar el sistema en la microSD](#1-grabar-el-sistema-en-la-microsd)
2. [Primer encendido](#2-primer-encendido)
3. [Conectarse a la Raspberry desde Windows o Mac](#3-conectarse-a-la-raspberry-desde-windows-o-mac)
4. [Instalar el programa](#4-instalar-el-programa)
5. [Probar la app](#5-probar-la-app)
6. [Ajustar en la línea (zona, calibración, estaciones 4 y 5)](#6-ajustar-en-la-línea)
7. [Cómo trabajamos los tres con GitHub](#7-cómo-trabajamos-los-tres-con-github)
8. [Que parta sola al encender](#8-que-parta-sola-al-encender)
9. [Problemas comunes](#9-problemas-comunes)
10. [Resumen de comandos](#10-resumen-de-comandos)

---

## 0. Qué se necesita

| Artículo | Detalle |
|---|---|
| Raspberry Pi 5 | 4 u 8 GB de RAM |
| Fuente de poder | **Oficial de 27 W USB-C** (con un cargador de celular se pone lenta o se reinicia) |
| microSD | 32 o 64 GB, clase A2 |
| Ventilador | Active Cooler o carcasa con ventilador |
| Cable micro-HDMI a HDMI + monitor | Solo para el primer encendido y la presentación |
| Teclado y mouse USB | Solo para el primer encendido |
| Cámara LINK ON | La misma de siempre, por USB |
| Lector de microSD | Para grabar la tarjeta desde el computador (en el Mac, uno **USB-C**) |
| Red | El router del proyecto: cable de red o WiFi. **La Raspberry y los computadores deben estar en la misma red** |
| Marcador impreso | `marcador_calibracion.pdf` a tamaño real (para la autocalibración) |

Decidan entre los tres estos datos y anótenlos; se usan en varios pasos:

| Dato | Sugerencia |
|---|---|
| Nombre de la Raspberry (hostname) | `estacion3` |
| Usuario | `packia` |
| Contraseña | una que sepan los tres |
| Red WiFi y su contraseña | la del router del proyecto |

En esta guía se usa `packia` y `estacion3`; si eligen otros, cámbienlos en los comandos.

---

## 1. Grabar el sistema en la microSD

Se hace **una sola vez**, desde cualquiera de los dos computadores.

### 1.1 Instalar Raspberry Pi Imager

| Windows | Mac |
|---|---|
| Descargar el instalador para Windows desde **raspberrypi.com/software** e instalarlo como cualquier programa | Descargar la versión para macOS desde **raspberrypi.com/software**, abrir el `.dmg` y arrastrar **Raspberry Pi Imager** a **Aplicaciones** |
| Conectar la microSD con el lector | Conectar la microSD con el lector USB-C |

### 1.2 Elegir qué grabar

Abrir Raspberry Pi Imager y seguir sus pantallas:

1. **Dispositivo:** Raspberry Pi 5.
2. **Sistema operativo:** **Raspberry Pi OS (64-bit)** (la versión con escritorio).
3. **Almacenamiento:** la microSD. ⚠️ Revisen que sea la tarjeta y no otro disco: se borra completa.

### 1.3 Personalización (muy importante, no la salten)

El Imager pregunta por la configuración antes de grabar. Completar:

| Pantalla | Qué poner |
|---|---|
| Nombre del equipo (hostname) | `estacion3` |
| Localización | Zona horaria **America/Santiago**, teclado **es** (español) o **latam**, según el teclado que usen |
| Usuario y contraseña | `packia` y la contraseña acordada |
| WiFi | Nombre y contraseña de la red del router; país **CL** |
| Acceso remoto | **Activar SSH** con contraseña |
| Raspberry Pi Connect (opcional) | Actívenlo si quieren ver la pantalla de la Raspberry desde el navegador (ver paso 3.3) |

Al final aparece un resumen: revisarlo y presionar **Escribir / Write**. Tarda unos 10 minutos. Cuando termine, sacar la microSD.

> **Sin lector de microSD (solo Raspberry Pi 5):** se puede instalar por internet. Poner la microSD vacía, conectar la Raspberry al router **con cable de red**, monitor y teclado, y encenderla **manteniendo presionada la tecla Shift**. Aparece el mismo Imager en el monitor y se siguen los mismos pasos.

---

## 2. Primer encendido

1. Poner la microSD en la Raspberry.
2. Conectar: **ventilador**, **cámara LINK ON** (en un puerto USB azul), **monitor** (puerto micro-HDMI más cercano al USB-C), **teclado y mouse**, y el **cable de red** si usan cable.
3. **Al final**, conectar la fuente de poder. La Raspberry enciende sola.
4. El primer arranque tarda unos minutos; puede reiniciarse una vez sola. Debe aparecer el escritorio.
5. Abrir la **Terminal** (ícono de pantalla negra arriba a la izquierda) y escribir:

```bash
hostname -I
```

Anoten la primera dirección que aparece (por ejemplo `192.168.1.45`): es la **IP de la Raspberry**.

---

## 3. Conectarse a la Raspberry desde Windows o Mac

Con esto ya no hacen falta el monitor ni el teclado en la Raspberry: se maneja desde cualquiera de los computadores, por la red.

### 3.1 Terminal remota (SSH)

| Windows | Mac |
|---|---|
| Abrir **PowerShell** (botón Inicio → escribir "PowerShell") | Abrir **Terminal** (Cmd + Espacio → "Terminal") |
| `ssh packia@estacion3.local` | `ssh packia@estacion3.local` |

- La primera vez pregunta *"Are you sure you want to continue connecting?"*: escribir `yes` y Enter.
- Luego pide la contraseña de la Raspberry (no se ve mientras se escribe; es normal).
- Si `estacion3.local` no funciona, usar la IP: `ssh packia@192.168.1.45` (la del paso 2).
- Para salir de la Raspberry: `exit`.

Todo lo que se escriba después de conectarse **se ejecuta en la Raspberry**, no en el computador.

### 3.2 Entrar sin escribir la contraseña cada vez (opcional, recomendado)

| Windows (PowerShell) | Mac (Terminal) |
|---|---|
| `ssh-keygen -t ed25519` (Enter a todo) | `ssh-keygen -t ed25519` (Enter a todo) |
| `type $env:USERPROFILE\.ssh\id_ed25519.pub \| ssh packia@estacion3.local "mkdir -p ~/.ssh && cat >> ~/.ssh/authorized_keys"` | `ssh-copy-id packia@estacion3.local` |

Piden la contraseña una última vez. Después `ssh packia@estacion3.local` entra directo.

### 3.3 Ver la pantalla de la Raspberry (opcional)

Si activaron **Raspberry Pi Connect** en el paso 1.3: entrar a **connect.raspberrypi.com** desde el navegador de cualquier computador, iniciar sesión con la misma cuenta y abrir el escritorio de `estacion3`. Si no lo activaron, se puede activar después en la Raspberry con `rpi-connect on` y luego `rpi-connect signin` (muestra un enlace para iniciar sesión).

### 3.4 Editar código directo en la Raspberry (opcional)

**Visual Studio Code** (Windows y Mac) con la extensión **Remote - SSH** abre la carpeta de la Raspberry como si fuera local: *Remote-SSH: Connect to Host…* → `packia@estacion3.local` → abrir `/home/packia/estacion3`. Igual, lo recomendado es cambiar el código en el computador y subirlo con GitHub (paso 7).

---

## 4. Instalar el programa

Conectados por SSH (paso 3.1) o en la Terminal de la Raspberry:

```bash
# 1. Actualizar el sistema (unos 10 minutos)
sudo apt update && sudo apt full-upgrade -y

# 2. Herramientas necesarias
sudo apt install -y git python3-venv

# 3. Bajar el proyecto desde GitHub
cd ~
git clone https://github.com/PackIA-Coquimbo/estacion3.git
cd estacion3

# 4. Crear el entorno de Python e instalar las librerías (15 a 30 minutos: descarga PyTorch)
python3 -m venv venv
source venv/bin/activate
pip install -r requirements-raspberry.txt

# 5. Permiso para el script de inicio
chmod +x iniciar_estacion3.sh
```

> Si la instalación se corta (por la red), volver a ejecutar el mismo `pip install`: sigue donde quedó.

---

## 5. Probar la app

### 5.1 Con un video (sin cinta)

En la Raspberry (por SSH):

```bash
cd ~/estacion3
source venv/bin/activate
python3 app_estacion3.py resultados/videos_cinta/cinta_real_27nov_1.mp4
```

En el navegador del **Windows o del Mac** (Chrome, Edge o Safari):

```
http://estacion3.local:8000
```

(o `http://IP_DE_LA_RASPBERRY:8000`). Debe verse la app con sus 3 pestañas. En **Simulador**, encender *Simular estaciones 4 y 5*: deben llegar 3 naranjas (mediana, chica, grande).

Para cerrar la app: **Ctrl + C** en la terminal.

### 5.2 Con la cámara

```bash
python3 app_estacion3.py
```

Mirar arriba a la derecha de la página el número de **img/s** y anotarlo:

| img/s | Qué hacer |
|---|---|
| 5 o más | Funciona bien. No cambiar nada |
| Entre 2 y 5 | Usar el modelo optimizado: en `clasificador_naranjas.py` cambiar `MODELO_YOLO = "best.pt"` por `MODELO_YOLO = "best_ncnn_model"` |
| Menos de 2 | Usar el detector por color: `USAR_YOLO = False` |

Para cambiar esas líneas en la Raspberry: `nano clasificador_naranjas.py`, editar, guardar con **Ctrl + O** y Enter, salir con **Ctrl + X**. Luego volver a abrir la app.

También se puede medir directamente con:

```bash
python3 medir_velocidad.py
```

(necesita fotos en la carpeta `fotos/`: sacar algunas con el botón **Guardar foto** de la app).

---

## 6. Ajustar en la línea

Con la cámara montada en su posición definitiva sobre la cinta y la app abierta en el navegador:

1. **Zona** — pestaña *Clasificador* → **Elegir zona** → arrastrar un rectángulo que encierre **solo la cinta**, sin tubos naranjos.
2. **Calibración** — dos formas:
   - **Con el marcador (recomendado para la presentación):** pegar `marcador_calibracion.pdf` impreso a tamaño real **al costado de la cinta, a la misma altura que la superficie de la cinta**, visible para la cámara. Arriba debe aparecer *"Autocalibrado"* en verde.
   - **Con la naranja mediana:** dejar solo la mediana (62 mm) en la zona y presionar **Calibrar con la mediana**.
3. **Dirección y línea** — pestaña *Estación cinta* → flecha según hacia dónde avanzan las naranjas en la imagen, y clic en la imagen donde va la línea de decisión.
4. **Estaciones 4 y 5** — en *Estación cinta* → **Estaciones 4 y 5**, escribir sus direcciones y **Guardar direcciones**:
   - **Estación 4:** la ruta completa que les den, por ejemplo `http://192.168.0.11:5004/fruta`.
   - **Estación 5:** solo la base de su API, **`http://192.168.0.10:8000`** (sin `/api/...` al final; la app agrega `/api/v1/ingest/e3`). Para comprobar que se ve, abrir `http://192.168.0.10:8000/docs` en el navegador.
   - Debajo aparece el estado de E5: *enviadas*, *en cola* y la última `id_fruta`. Si dice *"E1 no ha registrado ninguna mandarina pendiente"*, la Estación 1 no está registrando las mandarinas en E5 y E3 no sabe qué `id_fruta` ponerles.
   - **No pausar el envío con la cinta andando:** las naranjas que pasan en pausa no consumen su `id_fruta` y las siguientes quedarían corridas (la app avisa *"posible desfase"*).
5. **Apagar el simulador** — en la pestaña *Simulador*. Arriba **no** debe decir *"Simulador encendido"*; si no, las naranjas no llegan a las estaciones reales.

Todo queda guardado en `configuracion.json` y `configuracion_cinta.json`.

> **IP fijas:** pidan en el router una **reserva de IP (DHCP)** para la Raspberry de cada estación. Así las direcciones del paso 4 no cambian entre un día y otro.

---

## 7. Cómo trabajamos los tres con GitHub

```
 Windows / Mac  ── git push ──►  GitHub  ── git pull ──►  Raspberry Pi
 (cambiar código,                (PackIA-Coquimbo/        (solo corre
  entrenar YOLO)                  estacion3)               la estación)
```

**En el computador (Windows o Mac)**, después de cambiar código: hacer commit y push, con **GitHub Desktop** o con la terminal:

```bash
git add -A
git commit -m "Qué cambié"
git push
```

**En la Raspberry**, para traer los cambios:

```bash
cd ~/estacion3
git pull
```

Si `git pull` dice que hay cambios locales que se sobrescribirían (pasa cuando se calibró o se movió la zona en la Raspberry), conservar la configuración de la Raspberry así:

```bash
git stash
git pull
git stash pop
```

Reglas para no pisarse:
- **El código se cambia en los computadores**, no en la Raspberry.
- **La calibración y la zona se ajustan en la Raspberry**, porque dependen de dónde quedó la cámara.
- Antes de empezar a trabajar en un computador, hacer siempre `git pull` (o *Fetch / Pull* en GitHub Desktop).

### Preparar el proyecto en cada computador (una vez)

| Windows | Mac |
|---|---|
| Instalar **Python 3.11** desde python.org (marcar *Add python.exe to PATH*) y **Git** desde git-scm.com, o usar **GitHub Desktop** | Python y Git ya vienen (o con Xcode Command Line Tools) |
| `git clone https://github.com/PackIA-Coquimbo/estacion3.git` | `git clone https://github.com/PackIA-Coquimbo/estacion3.git` |
| `cd estacion3` | `cd estacion3` |
| `py -m venv venv` | `python3 -m venv venv` |
| `venv\Scripts\activate` | `source venv/bin/activate` |
| `pip install -r requirements.txt` | `pip install -r requirements.txt` |
| `python app_estacion3.py` | `python3 app_estacion3.py` |

Así cualquiera de los dos computadores también puede probar la app con su propia cámara o con los videos de `resultados/videos_cinta/`.

---

## 8. Que parta sola al encender

Para la presentación, la Raspberry debe quedar funcionando sin que nadie escriba comandos. Antes de encenderla, dejen conectados el **cable de red**, la **cámara** y el **monitor**.

Se configura **una sola vez**, con la app ya probada (paso 5). En la Raspberry:

```bash
cd ~/estacion3
git pull
bash instalar_inicio_automatico.sh
```

Pide la contraseña de la Raspberry una vez. El script ([`instalar_inicio_automatico.sh`](instalar_inicio_automatico.sh)) deja:

| Qué | Cómo |
|---|---|
| **La app** (cámara, calibre, envío a E4 y E5) | Servicio del sistema `estacion3`: parte al encender, aunque no haya nadie, y si se cae vuelve a partir a los 3 s. Si la cámara todavía no está lista, la app la espera |
| **La pantalla para el público** | Al entrar al escritorio, [`iniciar_pantalla.sh`](iniciar_pantalla.sh) espera a que la app responda y abre `http://localhost:8000/pantalla` a pantalla completa |
| **El escritorio** | Entra sin pedir contraseña y la pantalla no se apaga |

También desactiva los autoarranques antiguos de esta guía (`estacion3.desktop` y `pantalla-publico.desktop`, que quedan en `~/.config/autostart/desactivados`), para que la app no se abra dos veces.

Pruébenlo con `sudo reboot`: en uno o dos minutos el monitor debe mostrar la pantalla del público con la cámara en vivo.

| Para… | Comando |
|---|---|
| Ver si la app está funcionando | `systemctl status estacion3` |
| Ver lo que va pasando | `tail -f ~/estacion3/registro_ejecucion.log` |
| Reiniciar la app después de un `git pull` | `sudo systemctl restart estacion3` |
| Volver a abrir la pantalla del público | `~/estacion3/iniciar_pantalla.sh &` |
| Salir del modo pantalla completa | **Alt + F4** |
| Trabajar a mano (por ejemplo, con un video) | `sudo systemctl stop estacion3` y después `./iniciar_estacion3.sh` |
| Quitar el inicio automático | `bash instalar_inicio_automatico.sh --quitar` |

Para ajustar la estación, abran la app normal desde un notebook en `http://192.168.0.13:8000`: así el público no ve los botones.

> Mientras el servicio está activo, la app usa el puerto 8000. Si abren otra a mano sin detenerlo, la segunda no parte.

---

## 9. Problemas comunes

| Problema | Solución |
|---|---|
| `ssh: Could not resolve hostname estacion3.local` | Usar la IP en vez del nombre (`hostname -I` en la Raspberry). Revisar que el computador y la Raspberry estén en la **misma red** |
| `Connection refused` o `timed out` al hacer SSH | SSH no quedó activado: en la Raspberry, `sudo raspi-config` → *Interface Options* → *SSH* → *Yes* |
| `Permission denied` al hacer SSH | Usuario o contraseña equivocados. El usuario va antes de la `@` |
| La página `:8000` no abre | Revisar que la app esté corriendo en la Raspberry y usar `http://` (no `https://`). Probar con la IP |
| En la app dice *"No se pudo abrir la cámara"* | Revisar el cable USB y que ningún otro programa la use. Ver el número de la cámara con `v4l2-ctl --list-devices`; si no es 0, cambiar `CAMARA` en `clasificador_naranjas.py` |
| Aviso rojo *"Imagen detenida"* | La cámara se desconectó o el procesamiento falló: el mensaje dice cuál. Revisar `registro_ejecucion.log` |
| Muy pocas **img/s** | Ver la tabla del paso 5.2. Revisar que el ventilador esté conectado y que la fuente sea la oficial de 27 W |
| La Raspberry se reinicia sola o aparece un rayo amarillo | Fuente de poder insuficiente: usar la **oficial de 27 W** |
| `git pull` no deja actualizar | Ver el paso 7 (`git stash`, `git pull`, `git stash pop`) |
| Arriba dice *"Simulador encendido"* el día de la presentación | Apagarlo en la pestaña *Simulador* |
| E5: *"sin conexión con E5"* o *"en cola"* crece | Revisar que la Raspberry de E5 esté encendida y que `http://192.168.0.10:8000/docs` abra desde el computador. Los envíos esperan en la cola y salen solos cuando E5 vuelve |
| E5: *"E5 rechazó el mensaje (409)"* | Ese `id_fruta` pertenece a otro lote: avisar a E1/E5 que revisen el lote actual |
| E5: *"posible desfase"* | Hay más mandarinas registradas por E1 que naranjas medidas por E3, así que los `id_fruta` podrían estar corridos. Pasa si se pausa el envío con la cinta andando o si E3 no vio alguna naranja. Avisar a E5 y partir un lote nuevo |
| E5: *"esperando E1"* | E3 midió una naranja que E1 todavía no registró en E5. Revisar que E1 esté enviando a E5 |
| La app no parte sola al encender | `systemctl status estacion3` y `tail -n 30 ~/estacion3/registro_ejecucion.log`. Si nunca se instaló, ver el paso 8 |
| El monitor no muestra la pantalla del público | Revisar `~/estacion3/registro_pantalla.log`; abrirla a mano con `~/estacion3/iniciar_pantalla.sh &` |

---

## 10. Resumen de comandos

| Para… | Comando |
|---|---|
| Conectarse desde Windows o Mac | `ssh packia@estacion3.local` |
| Ver la IP de la Raspberry | `hostname -I` |
| Entrar al proyecto | `cd ~/estacion3 && source venv/bin/activate` |
| Abrir la app (cámara) | `python3 app_estacion3.py` |
| Abrir la app (video) | `python3 app_estacion3.py resultados/videos_cinta/cinta_real_27nov_1.mp4` |
| Ver la app | `http://estacion3.local:8000` |
| Traer cambios de GitHub | `git pull` |
| Medir la velocidad | `python3 medir_velocidad.py` |
| Probar el marcador | `python3 autocalibracion.py probar` |
| Reiniciar / apagar la Raspberry | `sudo reboot` / `sudo shutdown now` |

> **Antes de desconectar la corriente**, apagar con `sudo shutdown now` y esperar a que la luz verde deje de parpadear: cortar la luz de golpe puede dañar la microSD.
