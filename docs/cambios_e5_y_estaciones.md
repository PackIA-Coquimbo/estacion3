# Integración de E3 con E5: cambios propuestos

Documento pedido por E5 y escrito por **E3 (Calibre)** el 2 de diciembre de 2026.
Vive en el repo de E3 (`docs/cambios_e5_y_estaciones.md`); E5 puede copiarlo a su
`docs/integracion/` si le sirve.
Resume cómo E3 ya envía sus datos a la API de E5 y qué cambios conviene hacer en
E5 y en las demás estaciones para que el `id_fruta` de cada mandarina quede bien
asignado en la línea real.

- **Código de E3:** [`envio_e5.py`](../envio_e5.py) y la sección *Comunicación con las
  estaciones 4 y 5* del [README](../README.md).
- **Repo de E5:** [PackIA-Coquimbo/estacion5](https://github.com/PackIA-Coquimbo/estacion5).
- **Estado de E3:** el envío con el contrato v3 está terminado y probado (43 pruebas
  automáticas y una prueba contra una copia local de la API de E5).
- Nada de este documento cambia el código de E5. Son propuestas para que cada equipo
  decida.

## 1. Cómo envía E3 hoy

Por cada mandarina que cruza la línea de decisión de la cámara, E3 envía un
`POST http://192.168.0.10:8000/api/v1/ingest/e3` con el contrato v3, sin campos extra:

```json
{
  "id_lote": "LOTE-2026-12-A",
  "id_fruta": "M-0007",
  "estacion": "E3",
  "timestamp": "2026-12-02T15:30:05-03:00",
  "datos": {"diametro_mm": 61.8, "tamano": "mediano"}
}
```

| Tema | Cómo lo resuelve E3 |
|---|---|
| `id_fruta` | E3 no lo inventa. Consulta `GET /api/v1/estaciones/estado` (lote actual) y `GET /api/v1/lotes/{id_lote}/frutas?limit=100`, y toma la mandarina **más antigua** (menor `ingreso`; si empatan, menor `id_fruta`) que **no tiene medida de E3** y que E3 no haya usado. Funciona porque la cinta lleva una mandarina a la vez y en orden. |
| `timestamp` | Hora local con zona (`-03:00`), al segundo, del momento en que la mandarina cruzó la línea. |
| Reintentos | Si E5 no responde, el mensaje espera en una cola y se reenvía **idéntico** (mismo `timestamp`), así E5 lo marca como duplicado y no lo cuenta dos veces. Los envíos salen en orden. |
| `revision` | Si E3 no pudo medir la mandarina (por ejemplo, venía pegada a otra), **no** la envía, porque el contrato no acepta `revision`. Igual descarta su `id_fruta` para que las siguientes no queden corridas un lugar. |
| E1 atrasada | Si 20 s después de que la mandarina cruzó la línea E1 todavía no la registró, E3 no envía esa medida y muestra el aviso *"esperando E1"*. |
| Desfase | Si quedan más de 5 mandarinas de E1 sin medida de E3, E3 muestra *"posible desfase"*: los `id_fruta` podrían estar corridos. |

**Prueba contra el código de E5** (copia local con base vacía, 2 de diciembre):

- E1 registró M-0001 a M-0003.
- E3 asignó cada medida a la mandarina correcta y los reenvíos respondieron `201` con
  `duplicado: true`.
- Un mensaje con `"tamano": "chico"` (nombre interno de E3) fue rechazado con `422`,
  como corresponde.

## 2. Respuesta a la pregunta abierta: rangos de tamaño

Los rangos los define E3 y **no son 60/70 mm**:

| Diámetro | `tamano` que envía E3 |
|---|---|
| menor que 58,5 mm | `pequeno` |
| desde 58,5 mm y menor que 65 mm | `mediano` |
| 65 mm o más | `grande` |

E5 guarda el tamaño tal como llega y no lo recalcula, tal como dice el contrato.

## 3. Cambios propuestos para E5

### Prioridad alta

**A1. Actualizar los rangos a 58,5 / 65 mm.** Hoy figuran como propuesta de 60/70 en el
repo de E5:

- `docs/formato_datos/README.md`: sección *E3* y la tabla de preguntas abiertas.
- `docs/integracion/guia-api-e5.md`: el párrafo de *diferencias por cerrar*.
- `docs/avance/pendientes.md`: la tabla de *Decisiones abiertas*.
- `frontend/sim.js`: `CORTE_MEDIANO = 60, CORTE_GRANDE = 70`.
- `tools/simulador.py`: el valor por defecto de `--rangos` (`60,70`).

**A2. Una ruta para pedir "la siguiente mandarina sin medida de una estación".** Por ejemplo:

```
GET /api/v1/frutas/pendiente?estacion=E3
→ 200 {"id_lote": "LOTE-2026-12-A", "id_fruta": "M-0007", "ingreso": "..."}
→ 404 si no hay ninguna
```

Debería devolver la mandarina del lote actual sin lectura de esa estación, ordenada por
`ingreso` y luego por `id_fruta` de forma ascendente. Hoy E3 lo arma por su cuenta y eso
tiene límites:

- `/lotes/{id}/frutas` solo entrega las **100 más nuevas** y no se puede pedir en orden
  ascendente ni paginar. Si hay más de 100 mandarinas nuevas que la pendiente, E3 no la ve.
- Con `ingreso` igual, la lista viene por `id_fruta` ascendente dentro del orden
  descendente. E3 tuvo que reordenar por su cuenta: en la primera prueba, con varias
  mandarinas en el mismo segundo, asignaba M-0003 antes que M-0001.
- Cada consulta hace dos llamadas y, en `_fruta_a_dict`, una consulta de alertas por
  mandarina (hasta 100 por llamada) en la Raspberry de E5.

La misma ruta sirve para E2 y E4 (`estacion=E2` o `estacion=E4`) si también necesitan
saber qué mandarina tienen delante.

**A3. Poder registrar "pasó por E3 pero no se pudo medir".** Hoy esa mandarina queda
para siempre sin datos de E3: el dashboard no puede mostrarla como anomalía y la
mandarina queda pendiente. Hay dos opciones; cualquiera le sirve a E3:

| Opción | Contrato E3 |
|---|---|
| a) Aceptar `revision` | `"tamano": "revision"` y `"diametro_mm": null` solo en ese caso |
| b) Campo nuevo | `"medido": false` y `diametro_mm` opcional |

Según el equipo de la línea, todas las mandarinas llegan buenas, así que es un caso
raro, pero la cámara puede fallar si dos mandarinas pasan pegadas. Mientras no exista,
E3 sigue sin enviarla.

### Prioridad media

**M1. Hora sincronizada en toda la línea.**

- Por qué importa:
  - `ingreso` es el `timestamp` de E1, y el orden de las mandarinas depende de esa hora.
  - Una Raspberry sin internet y sin batería de reloj puede partir con la hora del
    último apagado.
- Propuesta:
  - Que la Pi de E5 sea el servidor de hora de la red, con `chrony` (`allow 192.168.0.0/24`
    y `local stratum 10`).
  - Que las demás estaciones usen `192.168.0.10` como servidor NTP.
- Opcional: una alerta en E5 cuando el `timestamp` de una estación difiere más de unos
  segundos de su propia hora (`ahora`).

**M2. Regla para cambiar de lote.**

- El problema:
  - `estado.id_lote` es el último lote creado.
  - Si E1 abre un lote nuevo con mandarinas todavía en la cinta, las que van entre E1 y E3
    quedan en el lote anterior.
  - E3 buscaría en el lote nuevo y les daría ids corridos.
- Propuesta mínima: dejar escrito en la guía que **el lote se cambia con la cinta vacía**.
- Alternativa en la API:
  - Agregar `id_lote_anterior` a `/estaciones/estado`, o
  - Que la ruta A2 busque en todos los lotes abiertos.

**M3. Orden y paginación en `/lotes/{id}/frutas`** (`orden=asc`, `offset`). Solo hace
falta si no se hace A2.

### Prioridad baja

- **B1.** Actualizar la fila de `estacion3` en la tabla de repos de
  `docs/integracion/guia-api-e5.md`: E3 ya usa la ruta v3, `id_fruta` y la hora con zona.
- **B2.** Reservar en el router la IP `192.168.0.13` para la Pi de E3. E3 entrega la MAC
  el día de la conexión.
- **B3.** Contar las alertas en una sola consulta en `listar_frutas` (rendimiento en la Pi).

## 4. Cambios para las demás estaciones

### E1 — Recepción y captura

La asignación de `id_fruta` de toda la línea depende de E1:

1. **Registrar cada mandarina en E5 apenas la captura** (`POST /api/v1/ingest/e1`),
   antes de que llegue a E3 y en el mismo orden en que va en la cinta.
2. **Un solo `id_fruta` por mandarina física.**
   - Si una captura sale `repetir`, la nueva captura usa el **mismo** id.
   - Un id extra sin mandarina hace que todas las siguientes queden corridas en E3.
3. **Ids con ceros a la izquierda** (`M-0001`, no `M-1`) y únicos entre lotes (regla de
   E5). Con ceros, el orden alfabético coincide con el orden real.
4. `timestamp` con zona horaria y hora sincronizada (M1).
5. Cambiar de lote solo con la cinta vacía (M2).
6. Si se saca a mano una mandarina de la cinta entre E1 y E3, avisar a E3. La pantalla
   de E3 lo va a mostrar como *"posible desfase"*.

### E2 — Calidad visual

- Usar el `id_fruta` que asignó E1 (manifiesto E1→E2). Nunca crear ids propios: E5
  crea una mandarina nueva con cualquier id que reciba.
- `timestamp` con zona y hora sincronizada.

### E4 — Separación y decisión comercial

- Hoy E3 le envía a E4, de inmediato y aparte de E5, un `POST /fruta` con
  `{"estacion": 3, "id": 15, "calibre": "mediano", "diametro_mm": 61.8, "hora": "..."}`
  para mover el servo:
  - `id` es un contador interno de E3, no el `id_fruta`.
  - `calibre` usa los nombres de E3: `chico`, `mediano`, `grande` o `revision`.
- Para informar a E5 (`POST /api/v1/ingest/e4`, una vez por mandarina), E4 necesita el
  `id_fruta`. Propuesta: que lo pida a E5 con la ruta A2 (`estacion=E4`). Si prefieren
  que E3 lo agregue a su mensaje, hay que acordarlo: E3 manda el calibre al instante
  para no atrasar el servo, y el id llega un momento después.

### E6 — Estado de la cinta

- Implementar el JSON de E6 con heartbeat cada 10 s.
- Si E6 puede informar `id_fruta_en_cinta` en la posición de E3, sirve para verificar
  que E3 asignó el id correcto.

## 5. Prueba conjunta sugerida (fases 3 y 4 de conexiones)

1. E5 encendida en `192.168.0.10:8000` con la base vacía y la hora sincronizada.
2. E1 registra 5 mandarinas y E3 las mide. En el dashboard, cada mandarina debe tener su
   diámetro y su tamaño, y en E3 no debe aparecer *"posible desfase"*.
3. Desconectar el cable de E5 unos 30 s con mandarinas pasando. Al reconectar, E3
   envía las que quedaron en cola y no hay mandarinas duplicadas.
4. Cambiar de lote con la cinta vacía y repetir el paso 2.
5. Revisar `GET /api/v1/sistema/comunicaciones` para ver los últimos mensajes de E3.

Dudas o cambios en el contrato de E3: hablar con el equipo de E3 (Johann Cortés,
Martín Zepeda, Diego Cortés).
