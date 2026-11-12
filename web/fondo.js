// El fondo viaja de una página a otra. Al salir, cada página deja guardado el degradado con el que estaba; la página siguiente arranca con
// ese degradado (antes de pintar) y, una vez dibujada, pasa al suyo: el cambio se anima solo, porque los colores del fondo están registrados
// en comun.css. Debe cargarse después de las hojas de estilo, para leer el degradado propio de cada página.
(function () {
  const raiz = document.documentElement, claves = ["--c1", "--c2", "--c3", "--ang"], llave = "fondo-anterior";
  const estilo = getComputedStyle(raiz);
  const propio = Object.fromEntries(claves.map((n) => [n, estilo.getPropertyValue(n).trim()]));   // el que dicen las hojas de estilo de esta página
  let anterior = null;
  try { anterior = JSON.parse(sessionStorage.getItem(llave)); } catch (e) { /* sin almacenamiento: no hay viaje */ }
  if (anterior && !claves.every((n) => anterior[n])) anterior = null;

  let actual = propio, listo = !anterior;
  const poner = (v) => claves.forEach((n) => raiz.style.setProperty(n, v[n]));
  const guardar = () => { try { sessionStorage.setItem(llave, JSON.stringify(actual)); } catch (e) { /* nada */ } };

  // Las páginas con fondo cambiante (la de inicio, una vez por diapositiva) avisan con fondo({...}).
  window.fondo = (v) => { actual = v; guardar(); if (listo) poner(v); };

  if (anterior) {
    poner(anterior);                                           // se arranca con el fondo de la página anterior
    const soltar = () => { listo = true; poner(actual); };     // y ya dibujada la página, se pasa al propio: ahí se anima
    addEventListener("DOMContentLoaded", () => requestAnimationFrame(() => requestAnimationFrame(() => setTimeout(soltar, 60))));
  }
  guardar();
})();
