// La página del proyecto. Las cifras se leen de la API (api/modelo, relativa a esta página): no hay números del modelo
// escritos a mano. Los tres casos de Bucaramanga sí están en el HTML: son hechos del desarrollo, no métricas.
"use strict";

const API = "api";
const REPO = "";                                       // la dirección del repositorio en GitHub, cuando esté publicado
const $ = (id) => document.getElementById(id);
const numero = (v, decimales = 0) => v.toLocaleString("es-CO", { maximumFractionDigits: decimales, minimumFractionDigits: decimales });

function cajetin(m) {
  const a = m.ajuste, mayus = (x) => x.replace(/^./, (c) => c.toUpperCase());
  const cifra = (c, unidad) => `<span class="cifra">${c}</span>` + (unidad ? `<span class="unidad">${unidad}</span>` : "");
  $("c-error").innerHTML = cifra(`${numero(m.prueba.error_pct_mediano, 1)}\u00a0%`);
  $("c-rango").innerHTML = m.cobertura_rango ? cifra(numero(m.cobertura_rango * 100, 0), "de cada 100 veces") : "—";
  $("c-datos").innerHTML = cifra(numero(m.datos.ventas), "ventas de Properati");
  $("c-periodo").textContent = a ? mayus(a.periodo_datos) : "2019 y 2020";
  $("c-modelo").textContent = "Promedio de un bosque aleatorio y un boosting que obedece «más área y más baños nunca bajan el precio»";
  $("c-hoy").innerHTML = a ? cifra(mayus(a.fecha_indice_texto), `+${numero(a.variacion_pct, 1)}\u00a0% desde los anuncios`) : "—";
  if ($("t-prueba")) $("t-prueba").textContent = numero(m.datos.prueba);
}

function comparacion(m) {
  if (!$("comparacion")) return;
  const lista = m.comparacion, errores = lista.map((c) => c.error_pct_mediano), peor = Math.max(...errores);
  $("comparacion").innerHTML = "";
  lista.forEach((c, i) => {
    const esModelo = i === lista.length - 1, card = document.createElement("div");
    card.className = "metodo-card" + (esModelo ? " modelo-card" : "");
    card.innerHTML = `<div class="m-cabeza"><span class="nombre"></span><b class="error">${numero(c.error_pct_mediano, 1)}\u00a0%</b></div>` +
      `<div class="barra"><i style="width:${(c.error_pct_mediano / peor * 100).toFixed(1)}%"></i></div>` +
      `<span class="dentro">${numero(c.dentro_20_pct, 0)}\u00a0% de las estimaciones queda a menos de 20\u00a0% del precio real</span>`;
    card.querySelector(".nombre").textContent = esModelo ? "Este modelo" : c.metodo;
    $("comparacion").appendChild(card);
  });
  if ($("r-regla")) $("r-regla").textContent = `${numero(Math.min(...errores.slice(0, -1)), 1)}\u00a0%`;
  if ($("r-modelo")) $("r-modelo").textContent = `${numero(errores[errores.length - 1], 1)}\u00a0%`;
}

// Qué pesa más: cada dato se escribe con el tamaño de su peso. Al pasar el cursor (o enfocar con el teclado, o tocar) se ve
// cuánto empeoraría el error mediano si ese dato llegara desordenado.
function importancia(lista, base) {
  const raiz = $("importancia");
  if (!raiz || !lista.length) return;
  const ordenada = [...lista].sort((a, b) => b.aumento_error_pct_mediano - a.aumento_error_pct_mediano);
  const mayor = ordenada[0].aumento_error_pct_mediano;
  const tamano = (v) => 26 + Math.pow(v / mayor, 0.7) * 78;           // de 26 px (casi nada) a 104 px (lo que más pesa)
  const pct = (v) => `${numero(v, 1)}\u00a0%`;

  const ul = document.createElement("ul"), detalle = document.createElement("div");
  ul.className = "pesos-lista"; detalle.className = "pesos-detalle"; detalle.setAttribute("aria-live", "polite");
  const inicio = "Pase el cursor por un dato para ver cuánto empeoraría el error si llegara desordenado.";
  const poner = (i) => {
    detalle.innerHTML = i
      ? `<span class="pd-cifras">${pct(base)} → ${pct(base + i.aumento_error_pct_mediano)}</span><span class="pd-texto"></span>`
      : `<span class="pd-texto"></span>`;
    detalle.querySelector(".pd-texto").textContent = i
      ? `Si se desordena «${i.variable.toLowerCase()}» en las ventas de prueba, el error mediano sube ${numero(i.aumento_error_pct_mediano, 1)} puntos.`
      : inicio;
  };
  ordenada.forEach((i) => {
    const li = document.createElement("li"), b = document.createElement("button");
    b.type = "button"; b.className = "peso";
    b.innerHTML = `<span class="peso-palabra"></span><span class="peso-cifra">+${numero(i.aumento_error_pct_mediano, 1)} puntos</span>`;
    const palabra = b.querySelector(".peso-palabra");
    palabra.textContent = i.variable; palabra.style.fontSize = `${tamano(i.aumento_error_pct_mediano).toFixed(0)}px`;
    for (const ev of ["mouseenter", "focus"]) b.addEventListener(ev, () => poner(i));
    for (const ev of ["mouseleave", "blur"]) b.addEventListener(ev, () => poner(null));
    li.appendChild(b); ul.appendChild(li);
  });
  poner(null);
  raiz.innerHTML = "";
  raiz.append(ul, detalle);
}

// Del anuncio crudo al modelo: 100 puntos que representan los anuncios originales. Cada filtro de la limpieza apaga los suyos
// (las cifras vienen de la API) y los que quedan se reparten entre entrenar y la prueba (la que el modelo nunca vio).
function pasos(m) {
  if (!$("pasos")) return;
  const e = m.embudo || [], d = m.datos || {};
  if (e.length < 2 || !d.entrenamiento || !d.prueba) return;
  const raiz = e[0].filas;
  const motivos = ["no eran ventas en pesos, o les faltaba precio, área, ciudad o tipo útil", "con área o precio fuera de rango", "anuncios repetidos", "sin coordenadas"];
  const grupos = [];
  for (let i = 1; i < e.length; i++) grupos.push({ clase: `d${Math.min(i, 4)}`, filas: e[i - 1].filas - e[i].filas, texto: motivos[i - 1] || e[i].paso });
  grupos.push({ clase: "entrena", filas: d.entrenamiento, texto: "para entrenar" }, { clase: "prueba", filas: d.prueba, texto: "apartadas para la prueba" });

  // 100 puntos repartidos con el método del mayor resto, para que sumen exactamente 100
  const cuotas = grupos.map((g) => g.filas / raiz * 100), puntos = cuotas.map(Math.floor);
  let faltan = 100 - puntos.reduce((x, y) => x + y, 0);
  cuotas.map((c, i) => [c - Math.floor(c), i]).sort((x, y) => y[0] - x[0]).slice(0, faltan).forEach(([, i]) => { puntos[i] += 1; });

  const rejilla = document.createElement("div");
  rejilla.className = "puntos-grid"; rejilla.setAttribute("aria-hidden", "true");
  grupos.forEach((g, gi) => {
    for (let k = 0; k < puntos[gi]; k++) {
      const p = document.createElement("span");
      p.className = `punto ${g.clase}`;
      p.style.setProperty("--retraso", `${(0.9 + gi * 0.4 + k * Math.min(0.012, 0.6 / puntos[gi])).toFixed(2)}s`);
      rejilla.appendChild(p);
    }
  });

  const leyenda = document.createElement("ol");
  leyenda.className = "leyenda";
  grupos.forEach((g) => {
    const li = document.createElement("li");
    li.innerHTML = `<span class="punto mini ${g.clase}"></span><b class="p-cifra">${numero(g.filas)}</b><span class="p-texto"></span>`;
    li.querySelector(".p-texto").textContent = g.texto;
    leyenda.appendChild(li);
  });
  const nota = document.createElement("p");
  nota.className = "p-nota";
  nota.textContent = `Cada punto son unos ${numero(Math.round(raiz / 100 / 100) * 100)} de los ${numero(raiz)} anuncios originales.`;
  const derecha = document.createElement("div");
  derecha.className = "derecha"; derecha.append(leyenda, nota);

  $("pasos").innerHTML = "";
  $("pasos").append(rejilla, derecha);
  if ($("t-como")) $("t-como").textContent =
    `De ${numero(raiz)} anuncios quedaron ${numero(e[e.length - 1].filas)} ventas útiles. Con ${numero(d.entrenamiento)} se compararon bosques aleatorios y boosting con validación cruzada; las otras ${numero(d.prueba)} se guardaron para la prueba final.`;
}

function precisionYLimites(m) {
  if (!$("por-rango")) return;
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
    importancia(m.importancia || [], m.prueba.error_pct_mediano);
    precisionYLimites(m);
  } catch (e) {
    if ($("comparacion")) $("comparacion").innerHTML = `<p class="nota">No se pudieron cargar las cifras del modelo (${e.message}).</p>`;
    else console.error("No se pudieron cargar las cifras del modelo:", e);
  }
}

// El escenario: una sola pantalla fija con varias diapositivas. Un empujón del scroll, una flecha, un deslizamiento o un
// punto cambian de diapositiva: la actual se va y la otra llega en el mismo lugar, sin mover la página.
// (En pantallas pequeñas el CSS las deja una debajo de otra, con scroll normal.)
function escenario() {
  const diapositivas = [...document.querySelectorAll(".diapositiva")];
  if (diapositivas.length < 2) return;
  const grande = matchMedia("(min-width: 861px) and (min-height: 600px)");
  let actual = 0, ocupado = false;

  const puntos = document.createElement("nav");
  puntos.className = "puntos"; puntos.setAttribute("aria-label", "Pantallas");
  diapositivas.forEach((d, i) => {
    const b = document.createElement("button");
    b.type = "button"; b.setAttribute("aria-label", `Ir a la pantalla ${i + 1}`);
    b.addEventListener("click", () => ir(i));
    puntos.appendChild(b);
  });
  document.body.appendChild(puntos);

  // Cada diapositiva tiene su propio tono de fondo: el matiz y el ángulo del degradado cambian un poco (la primera es el fondo original)
  function tono(n) {
    const matiz = 222 + 22 * Math.sin(n * 1.25), angulo = 165 + 14 * (Math.cos(n * 0.9) - 1), claro = 17 + 2.5 * Math.sin(n * 0.8);
    const colores = {
      "--c1": `hsl(${matiz.toFixed(0)} 67% 2%)`, "--c2": `hsl(${(matiz + 4).toFixed(0)} 62% 7%)`,
      "--c3": `hsl(${(matiz - 2).toFixed(0)} 75% ${claro.toFixed(1)}%)`, "--ang": `${angulo.toFixed(0)}deg`,
    };
    if (window.fondo) window.fondo(colores);                       // fondo.js lo aplica y lo guarda para la página siguiente
    else Object.entries(colores).forEach(([k, v]) => document.body.style.setProperty(k, v));
  }
  function mostrar(n) {
    actual = n;
    tono(n);
    diapositivas.forEach((d, i) => { d.dataset.estado = i < n ? "antes" : i > n ? "despues" : "activa"; });
    [...puntos.children].forEach((b, i) => b.setAttribute("aria-current", String(i === n)));
  }
  function ir(n) {
    if (!grande.matches || ocupado || n < 0 || n >= diapositivas.length || n === actual) return;
    mostrar(n);
    ocupado = true;
    setTimeout(() => { ocupado = false; }, 1300);              // mientras anima se ignoran los empujones que sobran
  }

  addEventListener("wheel", (e) => {
    if (!grande.matches || e.ctrlKey) return;
    e.preventDefault();
    if (Math.abs(e.deltaY) >= 4) ir(actual + (e.deltaY > 0 ? 1 : -1));
  }, { passive: false });

  addEventListener("keydown", (e) => {
    if (!grande.matches || e.altKey || e.ctrlKey || e.metaKey || /input|select|textarea/i.test(e.target.tagName)) return;
    const abajo = ["ArrowDown", "PageDown"].includes(e.key) || (e.key === " " && !e.shiftKey);
    const arriba = ["ArrowUp", "PageUp"].includes(e.key) || (e.key === " " && e.shiftKey);
    if (!abajo && !arriba) return;
    e.preventDefault();
    ir(actual + (abajo ? 1 : -1));
  });

  let toqueY = null;
  addEventListener("touchstart", (e) => { toqueY = e.touches[0].clientY; }, { passive: true });
  addEventListener("touchend", (e) => {
    if (toqueY === null) return;
    const dy = toqueY - e.changedTouches[0].clientY; toqueY = null;
    if (Math.abs(dy) > 50) ir(actual + (dy > 0 ? 1 : -1));
  }, { passive: true });

  const inicial = diapositivas.findIndex((d) => "#" + d.id === location.hash);
  mostrar(grande.matches && inicial > 0 ? inicial : 0);
}

document.addEventListener("DOMContentLoaded", () => { escenario(); iniciar(); });
