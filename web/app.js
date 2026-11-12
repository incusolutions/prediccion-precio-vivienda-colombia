// Página del estimador. Todo el contenido (ciudades, comparación, límites) sale de la API; aquí no hay cifras escritas.
"use strict";

const API = "";                                        // misma dirección que la página (FastAPI sirve las dos cosas)
const INICIO = { tipo: "Apartamento", ciudad: "Bogotá D.C", lat: 4.676, lon: -74.048, area: 80, banos: 2 };
const PLURAL = { "Apartamento": "apartamentos", "Casa": "casas", "Oficina": "oficinas", "Local comercial": "locales" };
const CON_ARTICULO = { "Apartamento": "los apartamentos", "Casa": "las casas", "Oficina": "las oficinas", "Local comercial": "los locales" };
const NS = "http://www.w3.org/2000/svg";
const REPO = "";                                       // la dirección del repositorio en GitHub, cuando esté publicado

const estado = { ...INICIO, ciudades: [], curva: null, resultado: null, areaManual: false, hoy: true, banosComunes: {} };
const $ = (id) => document.getElementById(id);

// ------------------------------------------------------------------------------------------- formatos
const numero = (v, decimales = 0) => v.toLocaleString("es-CO", { maximumFractionDigits: decimales, minimumFractionDigits: decimales });
// Todos los valores en pesos se muestran en la «época» elegida: precios de hoy (ajuste del IPVU) o los del modelo
const escala = () => (estado.hoy && estado.resultado && estado.resultado.ajuste ? estado.resultado.ajuste.factor : 1);
const millones = (pesos, ajustar = true) => {
  const v = pesos * (ajustar ? escala() : 1);
  return `${numero(v / 1e6, v < 1e7 ? 1 : 0)} millones`;
};
const corto = (pesos, ajustar = true) => `${numero((pesos * (ajustar ? escala() : 1)) / 1e6)} M`;
const porM2 = (pesos) => `${numero((pesos * escala()) / 1e6, 1)} millones por m²`;

// ------------------------------------------------------------------------------------------- API
async function pedir(ruta, cuerpo) {
  const r = await fetch(API + ruta, cuerpo ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(cuerpo) } : {});
  const datos = await r.json();
  if (!r.ok) throw new Error(datos.detail || "La API respondió con un error.");
  return datos;
}
const inmueble = () => ({ tipo: estado.tipo, ciudad: estado.ciudad, lat: estado.lat, lon: estado.lon, area_m2: estado.area, banos: estado.banos });

// ------------------------------------------------------------------------------------------- SVG
function svg(padre, etiqueta, atributos = {}, texto) {
  const el = document.createElementNS(NS, etiqueta);
  for (const [k, v] of Object.entries(atributos)) el.setAttribute(k, v);
  if (texto !== undefined) el.textContent = texto;
  padre.appendChild(el);
  return el;
}
function limpiar(el) { [...el.childNodes].forEach((n) => { if (n.nodeName !== "title") n.remove(); }); }
function rombo(padre, x, y, tam = 7) {
  return svg(padre, "rect", { x: x - tam, y: y - tam, width: tam * 2, height: tam * 2, transform: `rotate(45 ${x} ${y})`,
    fill: "var(--amarillo)", stroke: "var(--tinta)", "stroke-width": 1.6 });
}

// ------------------------------------------------------------------------------------------- formulario
function opciones(contenedor, nombre, valores, actual, alCambiar) {
  contenedor.innerHTML = "";
  for (const v of valores) {
    const l = document.createElement("label");
    l.className = "opcion";
    l.innerHTML = `<input type="radio" name="${nombre}" value="${v}"${String(v) === String(actual) ? " checked" : ""}><span>${v}</span>`;
    l.querySelector("input").addEventListener("change", () => alCambiar(v));
    contenedor.appendChild(l);
  }
}
function mostrarUbicacion() {
  $("ubicacion").innerHTML = `Ubicación: <strong>${numero(estado.lat, 4)}, ${numero(estado.lon, 4)}</strong>. Haga clic en el mapa para moverla.`;
}
function mostrarError(texto) {
  $("error").hidden = !texto;
  $("error").textContent = texto || "";
}

// Área típica: al cambiar el tipo (o el lugar, si el área no se escribió a mano) se propone el área mediana de ese tipo
// a menos de 1,5 km. Una casa de la zona no mide lo mismo que un apartamento.
async function proponerArea() {
  const nota = $("nota-area");
  try {
    const z = await pedir(`/zona?lat=${estado.lat}&lon=${estado.lon}&tipo=${encodeURIComponent(estado.tipo)}`);
    const tipos = PLURAL[estado.tipo] || "inmuebles";
    if (z && z.area_tipica) {
      estado.area = Math.min(1000, Math.max(15, Math.round(z.area_tipica / 5) * 5));
      $("area").value = estado.area;
      nota.textContent = `Área ajustada a la típica de ${CON_ARTICULO[estado.tipo]} a menos de ${numero(z.radio_km, 1)} km: ${numero(estado.area)} m² (según ${numero(z.ventas_tipo)} ventas). Puede cambiarla.`;
    } else {
      nota.textContent = `Cerca hay pocas ventas de ${tipos} (${z ? z.ventas_tipo : 0}): se deja el área que tenía.`;
    }
    nota.hidden = false;
  } catch (e) {
    nota.hidden = true;
  }
}
// Baños según el área: más de los que son comunes para ese tipo y tamaño casi no aparece en los datos, y ahí el modelo
// adivina (un apartamento de 53 m² con 3 baños llegaba a valer el doble). Esos botones se desactivan.
function maximoBanos() {
  const fila = (estado.banosComunes[estado.tipo] || []).find((f) => f.desde <= estado.area && estado.area <= f.hasta);
  return fila && fila.maximo ? fila.maximo : null;
}
function actualizarBanos() {
  const maximo = maximoBanos(), nota = $("nota-banos");
  document.querySelectorAll("#banos input").forEach((i) => {
    const bloqueado = maximo !== null && Number(i.value) > maximo;
    i.disabled = bloqueado;
    i.parentElement.title = bloqueado ? `En los datos casi no hay ${PLURAL[estado.tipo]} de ${numero(estado.area)} m² con ${i.value} baños` : "";
  });
  if (maximo !== null && estado.banos > maximo) {
    nota.textContent = `Se bajó a ${maximo} ${maximo === 1 ? "baño" : "baños"}: ${CON_ARTICULO[estado.tipo]} de ${numero(estado.area)} m² casi nunca tienen más en los datos, y con más el modelo no tendría en qué apoyarse.`;
    nota.hidden = false;
    estado.banos = maximo;
    document.querySelectorAll("#banos input").forEach((i) => { i.checked = Number(i.value) === maximo; });
  } else if (maximo !== null && maximo < 5) {
    nota.textContent = `Para ${CON_ARTICULO[estado.tipo]} de ${numero(estado.area)} m², los datos tienen hasta ${maximo} ${maximo === 1 ? "baño" : "baños"}.`;
    nota.hidden = false;
  } else {
    nota.hidden = true;
  }
}

function areaEscritaAMano() { estado.areaManual = true; $("nota-area").hidden = true; }

// ------------------------------------------------------------------------------------------- mapa
let mapa, marca;
function iniciarMapa() {
  mapa = L.map("mapa", { zoomControl: true }).setView([estado.lat, estado.lon], 13);
  // OpenStreetMap (abierto, con atribución); en estilos.css se pasa a gris para que combine con el plano
  L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">colaboradores de OpenStreetMap</a>', maxZoom: 19,
  }).addTo(mapa);
  const icono = L.divIcon({ className: "marca-inmueble", html: "<div></div>", iconSize: [22, 22], iconAnchor: [11, 11] });
  marca = L.marker([estado.lat, estado.lon], { icon: icono, keyboard: false }).addTo(mapa);
  mapa.on("click", async (e) => {
    estado.lat = +e.latlng.lat.toFixed(5);
    estado.lon = +e.latlng.lng.toFixed(5);
    marca.setLatLng(e.latlng);
    const cercana = ciudadCercana(estado.lat, estado.lon);
    if (cercana) { estado.ciudad = cercana; $("ciudad").value = cercana; }
    mostrarUbicacion();
    if (!estado.areaManual) { await proponerArea(); actualizarBanos(); }
    estimar(true);
  });
}
function ciudadCercana(lat, lon) {
  // la ciudad (de las que tienen datos) cuyo centro esté a menos de ~25 km
  let mejor = null, distancia = Infinity;
  for (const c of estado.ciudades) {
    const d = Math.hypot(c.lat - lat, (c.lon - lon) * Math.cos(lat * Math.PI / 180)) * 111;
    if (d < distancia) { mejor = c.ciudad; distancia = d; }
  }
  return distancia < 25 ? mejor : null;
}

// ------------------------------------------------------------------------------------------- resultado
async function estimar(conCurva) {
  mostrarError("");
  $("estimar").disabled = true;
  try {
    const peticiones = [pedir("/estimar", inmueble())];
    if (conCurva) peticiones.push(pedir("/curva", inmueble()));
    const [r, curva] = await Promise.all(peticiones);
    estado.resultado = r;
    if (curva) estado.curva = curva;
    mostrarResultado(r);
    ajustarDeslizador();
    dibujarCurva();
  } catch (e) {
    mostrarError(e.message);
  } finally {
    $("estimar").disabled = false;
  }
}

function mostrarResultado(r) {
  $("resultado").hidden = false;
  const a = r.ajuste, enHoy = estado.hoy && a;
  $("precio").innerHTML = `${numero((r.estimado * escala()) / 1e6)}<small>millones de pesos, ${enHoy
    ? `llevado a ${a.fecha_indice_texto}` : `precio de oferta de ${a ? a.periodo_datos : "2019 y 2020"}`}</small>`;
  $("nota-ajuste").innerHTML = !a ? "" : enHoy
    ? `El modelo dice <b>${millones(r.estimado, false)}</b> en precios de ${a.periodo_datos}. Desde entonces la vivienda usada subió ${numero(a.variacion_pct, 1)} % según el Banco de la República; descontando la inflación, ${numero(a.variacion_real_pct, 1)} %. Es un ajuste nacional: cada ciudad y cada zona cambió distinto.`
    : `Llevado a ${a.fecha_indice_texto} serían unos <b>${millones(r.estimado * a.factor, false)}</b> (+${numero(a.variacion_pct, 1)} % según el índice de vivienda usada del Banco de la República).`;
  $("confianza").textContent = `${Math.round(r.rango.confianza * 10)} de cada 10 ventas reales de este tipo caen en este rango (medido con ventas que el modelo no vio).`;
  // el aviso de «pocas ventas parecidas» lo cuenta el bloque de la zona, con sus números: no se repite
  $("avisos").innerHTML = r.avisos.filter((a) => !(r.zona && a.includes("de un tamaño parecido"))).map((a) => `<li>${a}</li>`).join("");
  dibujarCota(r);
  mostrarZona(r.zona);
  explicar(r);
}

function dibujarCota(r) {
  const s = $("cota");
  limpiar(s);
  const ref = r.explicacion ? r.explicacion.precio_referencia : r.estimado;
  const lo = Math.min(r.rango.bajo, ref) * 0.92, hi = Math.max(r.rango.alto, ref) * 1.04;
  const x = (v) => 16 + ((v - lo) / (hi - lo)) * 368;
  const y = 34, xb = x(r.rango.bajo), xa = x(r.rango.alto), xe = x(r.estimado), xr = x(ref);
  // la línea de cota, con sus topes y las marcas a 45° de los planos
  svg(s, "line", { x1: xb, y1: y, x2: xa, y2: y, stroke: "var(--cota)", "stroke-width": 1.6, class: "trazo" });
  for (const xi of [xb, xa]) {
    svg(s, "line", { x1: xi, y1: y - 12, x2: xi, y2: y + 12, stroke: "var(--cota)", "stroke-width": 1.2 });
    svg(s, "line", { x1: xi - 5, y1: y + 5, x2: xi + 5, y2: y - 5, stroke: "var(--cota)", "stroke-width": 1.6 });
  }
  svg(s, "text", { x: xb, y: y + 28, "text-anchor": "start", "font-size": 13 }, corto(r.rango.bajo));
  svg(s, "text", { x: xa, y: y + 28, "text-anchor": "end", "font-size": 13 }, corto(r.rango.alto));
  if (r.explicacion) {                                              // dónde quedaría la regla simple
    svg(s, "line", { x1: xr, y1: y - 16, x2: xr, y2: y + 46, stroke: "var(--tinta-suave)", "stroke-width": 1.2, "stroke-dasharray": "3 3" });
    svg(s, "text", { x: xr, y: y + 60, "text-anchor": xr < 200 ? "start" : "end", "font-size": 12.5, fill: "var(--tinta-suave)" },
      `${corto(ref)}: regla de ${r.explicacion.nivel === "zona" ? "la zona" : r.explicacion.nivel === "ciudad" ? "la ciudad" : "todo el país"}`);
  }
  rombo(s, xe, y);
  svg(s, "text", { x: xe, y: y - 16, "text-anchor": "middle", "font-size": 13.5, "font-weight": 700 }, corto(r.estimado));
}

const POCAS = 20;                                                 // igual que en la API
function mostrarZona(z) {
  $("zona").hidden = !z;
  if (!z) return;
  const tipos = PLURAL[estado.tipo] || "inmuebles", radio = numero(z.radio_km, 1);
  const m2 = porM2;
  $("zona-propio").innerHTML = z.ventas_tipo === 0
    ? `A menos de ${radio} km no hay ${tipos} en los datos.`
    : `A menos de ${radio} km hay <b>${numero(z.ventas_tipo)} ${tipos}</b> en los datos` +
      (z.area_tipica ? `, típicamente de <b>${numero(z.area_tipica)} m²</b>` : "") +
      (z.precio_m2_tipico ? ` y a unos <b>${m2(z.precio_m2_tipico)}</b>` : "") + ".";
  const p = $("zona-parecidas");
  if (z.parecidas === null || z.parecidas === undefined) { p.hidden = true; } else {
    p.hidden = false;
    const cuantas = z.parecidas === 0 ? "no hay ninguna" : z.parecidas < POCAS ? `hay solo <b>${numero(z.parecidas)}</b>` : `hay <b>${numero(z.parecidas)}</b>`;
    p.innerHTML = `De un tamaño parecido al suyo (${numero(z.area_parecida[0])} a ${numero(z.area_parecida[1])} m²) ${cuantas}` +
      (z.parecidas < POCAS ? `: son pocas, así que la estimación se apoya en ${tipos} de otras zonas y puede desviarse.` : ".");
    p.classList.toggle("pocas", z.parecidas < POCAS);
  }
  $("zona-otros").innerHTML = z.otros.map((o) => {
    const nombre = (PLURAL[o.tipo] || o.tipo).replace(/^./, (c) => c.toUpperCase());
    if (!o.ventas) return `<li>${nombre}: ninguno en los datos</li>`;
    return `<li>${nombre}: ${numero(o.ventas)}` + (o.area_tipica ? `, típicamente de ${numero(o.area_tipica)} m²` : "") +
      (o.precio_m2_tipico ? `, a unos ${m2(o.precio_m2_tipico)}` : "") + `</li>`;
  }).join("");
}

function explicar(r) {
  const e = r.explicacion;
  $("explicacion").hidden = !e;
  if (!e) return;
  const tipos = PLURAL[estado.tipo] || "inmuebles";
  const m2 = porM2(e.precio_m2_referencia);
  const base = `Con ${numero(estado.area)} m² serían <b>${millones(e.precio_referencia)}</b>.`;
  const regla = {
    zona: `La regla simple usa el cuadrante de ~1 km donde cae el punto (más chico que el círculo de arriba): ahí ${CON_ARTICULO[estado.tipo]} se ofrecen a <b>${m2}</b>, según ${numero(e.ventas_referencia)} ventas. ${base}`,
    ciudad: `Esta zona tiene pocas ventas de ${tipos}, así que la referencia es el promedio de ${estado.ciudad}: <b>${m2}</b>, según ${numero(e.ventas_referencia)} ventas. ${base}`,
    tipo: `Hay pocas ventas de ${tipos} en ${estado.ciudad}, así que la referencia es el promedio del país: <b>${m2}</b>, según ${numero(e.ventas_referencia)} ventas. ${base}`,
    todo: `Hay pocas ventas parecidas, así que la referencia es el promedio de todas: <b>${m2}</b>. ${base}`,
  }[e.nivel];
  const ajuste = Math.abs(e.ajuste_modelo_pct);
  const modelo = ajuste < 2
    ? `El modelo casi coincide: <b>${millones(r.estimado)}</b>. Al mirar la ubicación exacta, el área, los baños y el tipo, llega a lo mismo.`
    : `El modelo lo ${e.ajuste_modelo_pct > 0 ? "sube" : "baja"} un <b>${numero(ajuste)} %</b>, a <b>${millones(r.estimado)}</b>, porque además de la zona mira la ubicación exacta, el área, los baños y el tipo, y aprendió de miles de ventas cómo se combinan.`;
  $("paso-regla").innerHTML = regla;
  $("paso-modelo").innerHTML = modelo;
}

// ------------------------------------------------------------------------------------------- ¿y si...?
function ajustarDeslizador() {
  if (!estado.curva) return;
  const d = $("area-rango");
  d.min = estado.curva[0].area_m2;
  d.max = estado.curva[estado.curva.length - 1].area_m2;
  d.value = estado.area;
  $("area-valor").textContent = `${numero(estado.area)} m²`;
}

function marcasRedondas(lo, hi) {
  // 3 o 4 valores «redondos» (múltiplos de 1, 2, 2,5 o 5 por una potencia de 10) dentro del eje
  const bruto = (hi - lo) / 4, potencia = 10 ** Math.floor(Math.log10(bruto));        // apunta a 3 o 4 marcas
  const paso = [1, 2, 2.5, 5, 10].map((m) => m * potencia).find((v) => v >= bruto);
  const marcas = [];
  for (let v = Math.ceil(lo / paso) * paso; v <= hi; v += paso) marcas.push(v);
  return marcas;
}

function dibujarCurva() {
  const s = $("curva"), p = estado.curva;
  if (!p) return;
  limpiar(s);
  const M = { izq: 50, der: 12, arr: 14, aba: 32 }, W = 400, H = 230;
  const a0 = Math.log(p[0].area_m2), a1 = Math.log(p[p.length - 1].area_m2);
  // el eje se ajusta al ESTIMADO (no a la punta del rango, que en los inmuebles grandes es muy ancha): la banda se recorta
  const est = p.map((q) => q.estimado);
  const ymin = Math.max(0, Math.min(...p.map((q) => q.bajo), Math.min(...est) * 0.8));
  const ymax = Math.max(...est) * 1.25;
  const x = (a) => M.izq + ((Math.log(a) - a0) / (a1 - a0)) * (W - M.izq - M.der);
  const y = (v) => H - M.aba - ((Math.min(Math.max(v, ymin), ymax) - ymin) / (ymax - ymin)) * (H - M.arr - M.aba);
  // banda del rango (90 %) y la línea en escalones del estimado
  const arriba = p.map((q) => `${x(q.area_m2)},${y(q.alto)}`), abajo = [...p].reverse().map((q) => `${x(q.area_m2)},${y(q.bajo)}`);
  svg(s, "polygon", { points: [...arriba, ...abajo].join(" "), fill: "var(--cota-tenue)" });
  let d = `M${x(p[0].area_m2)},${y(p[0].estimado)}`;
  for (let i = 1; i < p.length; i++) d += ` H${x(p[i].area_m2)} V${y(p[i].estimado)}`;
  svg(s, "path", { d, fill: "none", stroke: "var(--tinta)", "stroke-width": 1.7 });
  // ejes como líneas de cota
  svg(s, "line", { x1: M.izq, y1: H - M.aba, x2: W - M.der, y2: H - M.aba, stroke: "var(--cota)", "stroke-width": 1 });
  for (const v of marcasRedondas(ymin * escala(), ymax * escala()).map((t) => t / escala())) {
    svg(s, "line", { x1: M.izq - 4, y1: y(v), x2: W - M.der, y2: y(v), stroke: "var(--linea)", "stroke-width": 0.8 });
    svg(s, "text", { x: M.izq - 8, y: y(v) + 4, "text-anchor": "end", "font-size": 11.5, fill: "var(--tinta-suave)" }, corto(v));
  }
  for (const a of [p[0].area_m2, p[p.length - 1].area_m2]) {
    svg(s, "text", { x: x(a), y: H - 12, "text-anchor": a === p[0].area_m2 ? "start" : "end", "font-size": 11.5, fill: "var(--tinta-suave)" }, `${numero(a)} m²`);
  }
  // su inmueble
  if (estado.resultado) {
    const xa = x(estado.area), ya = y(estado.resultado.estimado);
    svg(s, "line", { x1: xa, y1: ya, x2: xa, y2: H - M.aba, stroke: "var(--tinta-suave)", "stroke-width": 1, "stroke-dasharray": "3 3" });
    rombo(s, xa, ya, 6);
    svg(s, "text", { x: xa, y: H - 12, "text-anchor": "middle", "font-size": 11.5, "font-weight": 700 }, `${numero(estado.area)} m²`);
  }
  // al pasar el puntero: el precio de cada área
  const guia = svg(s, "line", { y1: M.arr, y2: H - M.aba, stroke: "var(--cota)", "stroke-width": 1, visibility: "hidden" });
  const rotulo = svg(s, "text", { y: M.arr + 10, "font-size": 12.5, "font-weight": 700, visibility: "hidden" });
  const zona = svg(s, "rect", { x: M.izq, y: M.arr, width: W - M.izq - M.der, height: H - M.arr - M.aba, fill: "transparent" });
  zona.addEventListener("pointermove", (ev) => {
    const caja = s.getBoundingClientRect(), px = ((ev.clientX - caja.left) / caja.width) * W;
    const area = Math.exp(a0 + ((px - M.izq) / (W - M.izq - M.der)) * (a1 - a0));
    const q = p.reduce((b, c) => (Math.abs(c.area_m2 - area) < Math.abs(b.area_m2 - area) ? c : b));
    const xq = x(q.area_m2);
    guia.setAttribute("x1", xq); guia.setAttribute("x2", xq); guia.setAttribute("visibility", "visible");
    rotulo.setAttribute("x", xq < W / 2 ? xq + 6 : xq - 6);
    rotulo.setAttribute("text-anchor", xq < W / 2 ? "start" : "end");
    rotulo.textContent = `${numero(q.area_m2)} m²: ${corto(q.estimado)}`;
    rotulo.setAttribute("visibility", "visible");
  });
  zona.addEventListener("pointerleave", () => { guia.setAttribute("visibility", "hidden"); rotulo.setAttribute("visibility", "hidden"); });
}

// ------------------------------------------------------------------------------------------- ¿qué tan confiable es?
function mostrarModelo(m) {
  const peor = Math.max(...m.comparacion.map((c) => c.error_pct_mediano));
  $("comparacion").innerHTML = "";
  for (const c of m.comparacion) {
    const esModelo = c === m.comparacion[m.comparacion.length - 1];
    const fila = document.createElement("div");
    fila.className = "metodo" + (esModelo ? " modelo" : "");
    fila.innerHTML = `<span class="nombre">${esModelo ? "Este modelo" : c.metodo}</span>`;
    const s = svg(fila, "svg", { viewBox: "0 0 560 24" });
    const largo = 8 + (c.error_pct_mediano / peor) * 300;
    svg(s, "line", { x1: 4, y1: 12, x2: largo, y2: 12, stroke: esModelo ? "var(--amarillo)" : "var(--cota)", "stroke-width": esModelo ? 5 : 1.6 });
    for (const xi of [4, largo]) svg(s, "line", { x1: xi, y1: 5, x2: xi, y2: 19, stroke: esModelo ? "var(--tinta)" : "var(--cota)", "stroke-width": 1.2 });
    svg(s, "text", { x: largo + 10, y: 16.5, "font-size": 13, "font-weight": esModelo ? 700 : 400 },
      `${numero(c.error_pct_mediano, 1)} % de error · ${numero(c.dentro_20_pct, 0)} % dentro del 20 %`.replace(" · ", ", "));
    $("comparacion").appendChild(fila);
  }
  const nombres = { "<150M": "Menos de 150 millones", "150-250": "150 a 250 millones", "250-400": "250 a 400 millones",
    "400-700": "400 a 700 millones", "700-1500": "700 a 1.500 millones", ">1500": "Más de 1.500 millones" };
  $("por-rango").querySelector("tbody").innerHTML = Object.entries(m.error_por_rango_de_precio || {})
    .map(([k, v]) => `<tr><td>${nombres[k] || k}</td><td>${numero(v, 1)} %</td></tr>`).join("");
  $("limites").innerHTML = m.limites.map((l) => `<li>${l}</li>`).join("");
  mostrarImportancia(m.importancia || []);
  mostrarPasos(m);
}

function mostrarImportancia(lista) {
  // en palabras y con la misma medida del resto de la página: cuántos puntos sube el error mediano al desordenar el dato
  const ordenada = [...lista].sort((a, b) => b.aumento_error_pct_mediano - a.aumento_error_pct_mediano);
  const mayor = Math.max(...ordenada.map((i) => i.aumento_error_pct_mediano), 1);
  const palabra = (r) => (r >= 0.75 ? "muchísimo" : r >= 0.4 ? "mucho" : r >= 0.18 ? "bastante" : "algo");
  $("importancia").innerHTML = "";
  for (const i of ordenada) {
    const r = i.aumento_error_pct_mediano / mayor, fila = document.createElement("div");
    fila.className = "metodo";
    fila.innerHTML = `<span class="nombre">${i.variable}</span>`;
    const s = svg(fila, "svg", { viewBox: "0 0 560 24" });
    const largo = 8 + r * 300;
    svg(s, "line", { x1: 4, y1: 12, x2: largo, y2: 12, stroke: "var(--cota)", "stroke-width": 1.6 });
    for (const xi of [4, largo]) svg(s, "line", { x1: xi, y1: 5, x2: xi, y2: 19, stroke: "var(--cota)", "stroke-width": 1.2 });
    svg(s, "text", { x: largo + 10, y: 16.5, "font-size": 13 },
      `${palabra(r)}: si se desordena, el error sube ${numero(i.aumento_error_pct_mediano, 1)} puntos`);
    $("importancia").appendChild(fila);
  }
}

function mostrarPasos(m) {
  const e = m.embudo || [], a = m.ajuste, d = m.datos || {};
  const reglas = m.comparacion.slice(0, -1).map((c) => c.error_pct_mediano);
  const pasos = [];
  if (e.length) pasos.push(`<b>${numero(e[0].filas)} anuncios</b> de Properati${a ? `, publicados de ${a.periodo_datos}` : ""}.`);
  if (e.length) pasos.push(`<b>${numero(e[e.length - 1].filas)} ventas útiles</b> tras la limpieza: solo ventas en pesos de apartamentos, casas, oficinas y locales, sin áreas ni precios absurdos, sin anuncios repetidos y con coordenadas.`);
  if (d.prueba) pasos.push(`Se apartaron <b>${numero(d.prueba)} ventas</b> para la prueba final. Con las otras ${numero(d.entrenamiento)} se compararon bosques aleatorios, boosting y otros modelos con validación cruzada. El modelo final <b>promedia un bosque aleatorio con un boosting que obedece la regla «más área y más baños nunca bajan el precio»</b>.`);
  pasos.push(`En las ventas que nunca vio se equivoca un <b>${numero(m.prueba.error_pct_mediano, 1)} %</b> (error mediano), contra ${numero(Math.min(...reglas), 1)} % de la mejor regla simple.`);
  if (m.cobertura_rango) pasos.push(`El rango que acompaña cada precio contiene el precio real <b>${numero(m.cobertura_rango * 100, 0)} % de las veces</b>.`);
  if (a) pasos.push(`Los precios se llevan a ${a.fecha_indice_texto} con el índice de vivienda usada del Banco de la República (<b>+${numero(a.variacion_pct, 1)} %</b>).`);
  $("pasos").innerHTML = pasos.map((p) => `<li>${p}</li>`).join("");
  if (REPO) { $("repo").hidden = false; $("repo-enlace").href = REPO; }
}

// ------------------------------------------------------------------------------------------- arranque
async function iniciar() {
  iniciarMapa();
  mostrarUbicacion();
  try {
    const [o, m] = await Promise.all([pedir("/opciones"), pedir("/modelo")]);
    estado.ciudades = o.ciudades;
    estado.banosComunes = o.banos_comunes || {};
    $("area").min = o.area_m2.minima;
    $("area").max = o.area_m2.maxima;
    $("ciudad").innerHTML = o.ciudades.map((c) => `<option value="${c.ciudad}">${c.ciudad}</option>`).join("");
    $("ciudad").value = estado.ciudad;
    opciones($("tipos"), "tipo", o.tipos, estado.tipo, async (v) => {
      estado.tipo = v;
      estado.areaManual = false;                                     // al cambiar el tipo, se propone su área típica
      await proponerArea();
      actualizarBanos();
      estimar(true);
    });
    opciones($("banos"), "banos", [1, 2, 3, 4, 5], estado.banos, (v) => { estado.banos = v; estimar(true); });
    mostrarModelo(m);
    actualizarBanos();
  } catch (e) {
    mostrarError("No se pudo conectar con la API. ¿Está corriendo el servidor? " + e.message);
    return;
  }
  $("ciudad").addEventListener("change", async () => {
    const c = estado.ciudades.find((x) => x.ciudad === $("ciudad").value);
    estado.ciudad = c.ciudad; estado.lat = c.lat; estado.lon = c.lon;
    marca.setLatLng([c.lat, c.lon]);
    mapa.flyTo([c.lat, c.lon], 13, { duration: 0.8 });
    mostrarUbicacion();
    if (!estado.areaManual) { await proponerArea(); actualizarBanos(); }
    estimar(true);
  });
  document.querySelectorAll(".epoca button").forEach((b) => b.addEventListener("click", () => {
    estado.hoy = b.dataset.epoca === "hoy";
    document.querySelectorAll(".epoca button").forEach((x) => x.setAttribute("aria-pressed", String(x === b)));
    if (estado.resultado) { mostrarResultado(estado.resultado); dibujarCurva(); }   // mismo resultado, otros pesos
  }));
  $("formulario").addEventListener("submit", (ev) => {
    ev.preventDefault();
    const area = Number($("area").value);
    if (!(area >= 15 && area <= 1000)) { mostrarError("El área debe estar entre 15 y 1.000 m²."); return; }
    estado.area = area;
    actualizarBanos();
    estimar(true);
  });
  $("area").addEventListener("input", areaEscritaAMano);
  let espera;
  $("area-rango").addEventListener("input", () => {
    areaEscritaAMano();
    estado.area = Number($("area-rango").value);
    $("area").value = estado.area;
    $("area-valor").textContent = `${numero(estado.area)} m²`;
    const antes = estado.banos;
    actualizarBanos();
    clearTimeout(espera);
    if (estado.banos !== antes) { espera = setTimeout(() => estimar(true), 120); return; }   // cambió los baños: otra curva
    espera = setTimeout(() => estimar(false), 120);                 // la curva ya está: solo se recalcula el punto
  });
  estimar(true);
}

document.addEventListener("DOMContentLoaded", iniciar);
