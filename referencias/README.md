# Referencias externas

## `ipvu_banrep.csv`: índice de precios de la vivienda usada (IPVU)

- **Fuente:** Banco de la República, serie «IPVU_Índice de precios de la vivienda usada», trimestral, total nacional
  ([portal de estadísticas](https://suameca.banrep.gov.co/estadisticas-economicas/informacionSerie/100004/indice_precios_vivienda_usada_ipvu)).
- **Columnas:** fin del trimestre, índice nominal y real (base 1990 = 100).
- **Consultado:** 12 de noviembre de 2026, desde la tabla del portal. Solo se copiaron los trimestres desde 2019.
- **Qué mide:** precios de vivienda usada a partir de los avalúos de créditos hipotecarios de varios bancos, en las
  principales ciudades (Bogotá, Medellín, Cali, Barranquilla, Bucaramanga, Cúcuta, Manizales, Neiva, Villavicencio y su
  área metropolitana).
- **Para qué se usa:** llevar los precios del modelo (anuncios de marzo de 2019 a marzo de 2020) a precios de hoy con un
  ajuste general (`src/precio_vivienda/ajuste.py`). Es un promedio nacional: cada ciudad y cada zona cambió distinto.

Para actualizarlo, agregue las filas de los trimestres nuevos con los valores del portal y vuelva a correr
`scripts/entrenar.py`.
