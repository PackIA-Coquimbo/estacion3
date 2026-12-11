// ============================================================
// Pantalla para el público: lee /api/estado 3 veces por segundo
// y muestra la última naranja, la fila reciente y las cajas.
// ============================================================

const $ = (id) => document.getElementById(id);
const NOMBRE = { chico: "Chica", mediano: "Mediana", grande: "Grande", revision: "En revisión" };
const EXPLICACION = {
  chico: "Pasa por el anillo de 58,5 mm, así que es chica.",
  mediano: "No pasa por el anillo de 58,5 mm, pero sí por el de 65 mm: es mediana.",
  grande: "No pasa por el anillo de 65 mm, así que es grande.",
  revision: "No se pudo medir completa (por ejemplo, venía pegada a otra). Queda para revisión.",
};

let ultimaVista = null;      // id + hora de la última naranja mostrada

// 61.8 -> "61,8"
const mm = (valor) => valor.toFixed(1).replace(".", ",");

function mostrarUltima(f, estado) {
  const clave = `${f.id}-${f.hora}`;
  const nueva = clave !== ultimaVista;
  ultimaVista = clave;

  $("titulo-ultima").textContent = f.id_fruta ? `Última naranja · ${f.id_fruta}` : "Última naranja";
  const fruta = $("fruta");
  const radio = f.diametro_mm ? f.diametro_mm / 2 : 0;     // sin medida: solo los anillos
  $("fruta-color").setAttribute("r", radio);
  $("fruta-luz").setAttribute("r", radio);
  fruta.setAttribute("class", `fruta ${f.calibre}`);
  if (nueva) {
    void fruta.getBoundingClientRect();          // reinicia la animación
    fruta.classList.add("nueva");
    const caja = $(`caja-${f.calibre}`);
    if (caja) {
      caja.classList.remove("recibe");
      void caja.offsetWidth;
      caja.classList.add("recibe");
    }
  }

  $("diametro").textContent = f.diametro_mm ? mm(f.diametro_mm) : "—";
  document.querySelector(".medida .unidad").classList.toggle("oculto", !f.diametro_mm);
  $("calibre").textContent = NOMBRE[f.calibre] || f.calibre;
  $("calibre").className = `calibre ${f.calibre}`;
  $("explicacion").textContent = EXPLICACION[f.calibre] || "";
  $("destino").textContent = destino(f, estado);
}

// A dónde se envió (solo a E5, que le avisa a E4). El id de E5 se muestra solo cuando ya es el de esta naranja.
function destino(f, estado) {
  if (!estado.envio_activo) return "El envío a las otras estaciones está en pausa.";
  if (f.calibre === "revision") return "Queda para revisión: no se envía a la Estación 5.";
  const e5 = estado.e5 && estado.e5.ultimo_envio;
  const deEsta = e5 && f.diametro_mm !== null && Math.abs(e5.datos.diametro_mm - f.diametro_mm) < 0.06;
  return deEsta
    ? `Enviada a la Estación 5, que la registra como ${e5.id_fruta} y le avisa a la Estación 4 para separarla.`
    : "Enviada a la Estación 5, que la registra y le avisa a la Estación 4 para separarla.";
}

function mostrarFila(ultimas) {
  const lista = $("fila");
  if (!ultimas.length) {
    lista.innerHTML = '<li class="sin-frutas">Aún no pasa ninguna</li>';
    return;
  }
  // ultimas viene de la más nueva a la más antigua; en pantalla avanzan de izquierda a derecha
  lista.innerHTML = ultimas.slice().reverse().map((f) => {
    const d = f.diametro_mm || 60;
    const texto = f.diametro_mm ? mm(f.diametro_mm) : "?";
    return `<li class="${f.calibre}" title="${NOMBRE[f.calibre] || f.calibre}"><i style="--mm:${d}"></i><span>${texto}</span></li>`;
  }).join("");
}

function mostrar(estado) {
  const detenida = estado.imagen_detenida || !!estado.mensaje_fuente;
  $("en-vivo").textContent = detenida
    ? "Cámara detenida"
    : `En vivo, ${String(estado.fps).replace(".", ",")} imágenes por segundo`;
  $("en-vivo").classList.toggle("detenida", detenida);
  $("demo").classList.toggle("oculto", !estado.simulador_activo);

  const c = estado.conteo;
  for (const k of ["chico", "mediano", "grande", "total"]) $(`n-${k}`).textContent = c[k];
  $("n-revision").textContent = c.revision ? `${c.revision} en revisión` : "";

  if (estado.ultimas.length) mostrarUltima(estado.ultimas[0], estado);
  mostrarFila(estado.ultimas);
}

async function actualizar() {
  try {
    const r = await fetch("/api/estado", { cache: "no-store" });
    mostrar(await r.json());
  } catch (e) {
    $("en-vivo").textContent = "Sin conexión con la estación";
    $("en-vivo").classList.add("detenida");
  }
}

// Si se corta el video (la app se reinició), se vuelve a pedir
$("video").addEventListener("error", () => setTimeout(() => { $("video").src = `/video/cinta?${Date.now()}`; }, 2000));

actualizar();
setInterval(actualizar, 333);
