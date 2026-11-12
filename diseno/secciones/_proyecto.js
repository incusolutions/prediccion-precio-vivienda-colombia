// La página del proyecto. Las cifras se leen de la API (api/modelo, relativa a esta página): no hay números del modelo
// escritos a mano. Los tres casos de Bucaramanga sí están en el HTML: son hechos del desarrollo, no métricas.
"use strict";

const API = "api";
const REPO = "";                                       // la dirección del repositorio en GitHub, cuando esté publicado
const NS = "http://www.w3.org/2000/svg";
const $ = (id) => document.getElementById(id);
const numero = (v, decimales = 0) => v.toLocaleString("es-CO", { maximumFractionDigits: decimales, minimumFractionDigits: decimales });

function svg(padre, etiqueta, atributos = {}, texto) {
  const el = document.createElementNS(NS, etiqueta);
  for (const [k, v] of Object.entries(atributos)) el.setAttribute(k, v);
  if (texto !== undefined) el.textContent = texto;
  padre.appendChild(el);
  return el;
}

// una fila de cotas: nombre a la izquierda, línea con topes y su rótulo
function cota(contenedor, nombre, proporcion, rotulo, resaltada = false) {
  const fila = document.createElement("div");
  fila.className = "metodo" + (resaltada ? " modelo" : "");
  fila.innerHTML = `<span class="nombre">${nombre}</span>`;
  const s = svg(fila, "svg", { viewBox: "0 0 560 24" });
  const largo = 8 + proporcion * 300;
  svg(s, "line", { x1: 4, y1: 12, x2: largo, y2: 12, stroke: resaltada ? "var(--amarillo)" : "var(--cota)", "stroke-width": resaltada ? 5 : 1.6 });
  for (const xi of [4, largo]) svg(s, "line", { x1: xi, y1: 5, x2: xi, y2: 19, stroke: resaltada ? "var(--tinta)" : "var(--cota)", "stroke-width": 1.2 });
  svg(s, "text", { x: largo + 10, y: 16.5, "font-size": 13, "font-weight": resaltada ? 700 : 400 }, rotulo);
  contenedor.appendChild(fila);
}

function cajetin(m) {
  const a = m.ajuste;
  $("c-datos").textContent = `${numero(m.datos.ventas)} ventas de Properati`;
  $("c-periodo").textContent = a ? a.periodo_datos.replace(/^./, (c) => c.toUpperCase()) : "2019 y 2020";
  $("c-error").textContent = `${numero(m.prueba.error_pct_mediano, 1)} %`;
  $("c-rango").textContent = m.cobertura_rango ? `${numero(m.cobertura_rango * 100, 0)} de cada 100 veces` : "—";
  $("c-modelo").textContent = "Promedio de un bosque aleatorio y un boosting que obedece «más área y más baños nunca bajan el precio»";
  $("c-hoy").textContent = a ? `${a.fecha_indice_texto.replace(/^./, (c) => c.toUpperCase())} (+${numero(a.variacion_pct, 1)}\u00a0%)` : "—";
  $("t-prueba").textContent = numero(m.datos.prueba);
}

function comparacion(m) {
  const peor = Math.max(...m.comparacion.map((c) => c.error_pct_mediano));
  m.comparacion.forEach((c, i) => {
    const esModelo = i === m.comparacion.length - 1;
    cota($("comparacion"), esModelo ? "Este modelo" : c.metodo, c.error_pct_mediano / peor,
      `${numero(c.error_pct_mediano, 1)} % de error, ${numero(c.dentro_20_pct, 0)} % dentro del 20 %`, esModelo);
  });
}

function importancia(lista) {
  const ordenada = [...lista].sort((a, b) => b.aumento_error_pct_mediano - a.aumento_error_pct_mediano);
  const mayor = Math.max(...ordenada.map((i) => i.aumento_error_pct_mediano), 1);
  const palabra = (r) => (r >= 0.75 ? "muchísimo" : r >= 0.4 ? "mucho" : r >= 0.18 ? "bastante" : "algo");
  for (const i of ordenada) {
    const r = i.aumento_error_pct_mediano / mayor;
    cota($("importancia"), i.variable, r, `${palabra(r)}: si se desordena, el error sube ${numero(i.aumento_error_pct_mediano, 1)} puntos`);
  }
}

function pasos(m) {
  const e = m.embudo || [], a = m.ajuste, d = m.datos || {};
  const reglas = m.comparacion.slice(0, -1).map((c) => c.error_pct_mediano);
  const lista = [];
  if (e.length) lista.push(`<b>${numero(e[0].filas)} anuncios</b> de Properati${a ? `, publicados de ${a.periodo_datos}` : ""}.`);
  if (e.length) lista.push(`<b>${numero(e[e.length - 1].filas)} ventas útiles</b> tras la limpieza: solo ventas en pesos de apartamentos, casas, oficinas y locales, sin áreas ni precios absurdos, sin anuncios repetidos y con coordenadas.`);
  if (d.prueba) lista.push(`Se apartaron <b>${numero(d.prueba)} ventas</b> para la prueba final. Con las otras ${numero(d.entrenamiento)} se compararon bosques aleatorios, boosting y otros modelos con validación cruzada.`);
  lista.push(`En las ventas que nunca vio se equivoca un <b>${numero(m.prueba.error_pct_mediano, 1)} %</b> (error mediano), contra ${numero(Math.min(...reglas), 1)} % de la mejor regla simple.`);
  if (m.cobertura_rango) lista.push(`Cada precio va con un rango que contiene el precio real <b>${numero(m.cobertura_rango * 100, 0)} % de las veces</b>.`);
  if (a) lista.push(`Los precios se llevan a ${a.fecha_indice_texto} con el índice de vivienda usada del Banco de la República (<b>+${numero(a.variacion_pct, 1)} %</b>).`);
  $("pasos").innerHTML = lista.map((p) => `<li>${p}</li>`).join("");
}

function precisionYLimites(m) {
  const nombres = { "<150M": "Menos de 150 millones", "150-250": "150 a 250 millones", "250-400": "250 a 400 millones",
    "400-700": "400 a 700 millones", "700-1500": "700 a 1.500 millones", ">1500": "Más de 1.500 millones" };
  $("por-rango").querySelector("tbody").innerHTML = Object.entries(m.error_por_rango_de_precio || {})
    .map(([k, v]) => `<tr><td>${nombres[k] || k}</td><td>${numero(v, 1)} %</td></tr>`).join("");
  $("limites").innerHTML = m.limites.map((l) => `<li>${l}</li>`).join("");
  const a = m.ajuste;
  if (a) $("t-hoy").textContent = `Sobre el precio de hoy: según el Banco de la República, la vivienda usada subió ${numero(a.variacion_pct, 1)}\u00a0% desde que se publicaron los anuncios, pero descontando la inflación apenas ${numero(a.variacion_real_pct, 1)}\u00a0%. Casi todo es inflación.`;
}

async function iniciar() {
  if (REPO) { $("repo").hidden = false; $("repo").href = REPO; }
  try {
    const r = await fetch(`${API}/modelo`);
    if (!r.ok) throw new Error(`la API respondió ${r.status}`);
    const m = await r.json();
    cajetin(m);
    comparacion(m);
    pasos(m);
    importancia(m.importancia || []);
    precisionYLimites(m);
  } catch (e) {
    $("comparacion").innerHTML = `<p class="nota">No se pudieron cargar las cifras del modelo (${e.message}).</p>`;
  }
}

document.addEventListener("DOMContentLoaded", iniciar);
