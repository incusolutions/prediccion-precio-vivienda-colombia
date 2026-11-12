# Secciones guardadas de la página del proyecto

Se quitaron de `web/index.html` (de «El resultado» hacia abajo) para volver a ponerlas por pedazos.
Cada archivo es un bloque listo para pegar dentro de `<main class="hoja">`, después de la portada:

| Archivo | Qué es | Lo dibuja `proyecto.js` en |
|---|---|---|
| 01-resultado.html | comparación con las reglas simples | `#comparacion`, `#t-prueba` |
| 02-como-se-hizo.html | los 6 pasos | `#pasos` |
| 03-que-pesa-mas.html | importancia de cada dato | `#importancia` |
| 04-casos-probandola.html | tres casos de Bucaramanga (texto fijo) | no usa JS |
| 05-precision-y-limites.html | tabla por precio y límites | `#por-rango`, `#limites`, `#t-hoy` |
| 06-boton-final.html | segundo botón «Probar la app» | no usa JS |
| 07-creditos.html | créditos y enlace a la API (`<footer>`, va fuera de las secciones) | no usa JS |

`_pagina-completa.html` es el `index.html` entero tal como estaba antes de quitar las secciones, y `_proyecto.js`
el JavaScript completo de ese momento. Los estilos siguen en `web/proyecto.css` y `web/comun.css`.
`web/proyecto.js` ignora las secciones que no estén en la página, así que se pueden volver a poner de una en una.

También se quitó de la portada el enlace «Documentación de la API» (`<a href="api/docs">`), que sigue en `_pagina-completa.html`. El enlace a GitHub (`#repo`) sigue en la portada, oculto hasta que exista el repositorio.

**Actualización:** estas secciones se volvieron a poner en `web/index.html` como diapositivas (versión adaptada: título arriba a la
izquierda, párrafo abajo, contenido a la derecha). Los archivos de esta carpeta son los originales, sin adaptar. Los tres casos van
uno por diapositiva, y las diapositivas «Precisión según el precio» y «Lo que el modelo no sabe» salieron de la sección 05.
El enlace «Documentación de la API» no se puso en la última diapositiva.

**Caso 1 (la casa de Cabecera) quitado de la página:** `caso-1-escala.html` es la diapositiva tal como estaba, con la escala de plano, el
intercambio y el sello «No adoptado». Sus estilos siguen en `web/proyecto.css` (`.caso-visual`, `.e-*`, `.bal-*`, `.sello`). Al quitarla, los dos
casos que quedan pasaron a decir «Caso 1 de 2» y «Caso 2 de 2».
