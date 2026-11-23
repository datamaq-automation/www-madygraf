# Propuesta de meta descripciones (para el dueño)

Estado: **propuesta, sin aplicar.** El texto público lo decide el dueño. Ninguna de estas frases está en el contenido ni en las plantillas hasta que se apruebe.

Criterio: máximo 155 caracteres, solo hechos que ya están en el texto de cada página o nota. Largos verificados.

## Páginas (`data/content/paginas/*.yml`, campo `descripcion`)

Hoy estas 13 páginas no tienen `descripcion`. Solo `politica-de-privacidad` la tiene. La portada (`home`) está incluida en la lista.

| Slug | Título actual | Propuesta | Largo |
|---|---|---|---|
| `/` (home) | Home Madygraf | Madygraf: casi 30 años imprimiendo catálogos, revistas, libros y diarios. Preimpresión, rotativas offset, encuadernación y logística. | 133 |
| `/almacenamiento-de-papel/` | Almacenamiento de papel | Gran superficie para almacenamiento y desconsolidado de papel: estibaje de bobinas y containers, con gran capacidad. | 116 |
| `/contactenos/` | Contactenos | Contacto Madygraf: llamá al 03327 443312/13/53 de 9 a 17, de lunes a viernes, o mandanos un mensaje. | 100 |
| `/control-de-calidad/` | Control de calidad | Control de calidad: muestreo y seguimiento del producto en proceso, medición de densidad de tinta bajo normas SWOP. | 115 |
| `/encuadernacion/` | Encuadernación | Encuadernación de lomo cuadrado, acaballada y coleccionable, con grandes tirajes para libros y revistas infantiles y escolares. | 127 |
| `/impresion/` | Soluciones de impresión | Impresión de catálogos comerciales, revistas, láminas, posters, libros, diarios y barnizados, con registro automático. | 118 |
| `/logistica/` | Despacho y logística | Despacho y logística de Madygraf: expedición de mercadería y playa de carga. | 76 |
| `/novedades/` | Novedades | Novedades de Madygraf: catálogo 2017/2018, la expropiación de la ex RR Donnelley y notas sobre la cooperativa. | 110 |
| `/preimpresion/` | Preimpresión | Preimpresión con tecnología CTP, premedia digital, plotter de prueba color y reveladora automática, para más rapidez y calidad. | 127 |
| `/quienes-somos/` | Quienes somos | Cooperativa gráfica con más de 23 años de experiencia. Los trabajadores la conforman desde el 12/08/2014, tras el cese de R.R. Donnelley. | 137 |
| `/servicios/` | Servicios de impresión | Servicios de Madygraf: preimpresión, soluciones de impresión, encuadernación, despacho y logística, almacenamiento de papel y control de calidad. | 145 |
| `/tecnologia/` | Tecnología | Prensas rotativas de formato americano y europeo, con dobladores, pegado Gluer y salida Sheeter, entre otros equipos. | 117 |
| `/trayectoria/` | Trayectoria | Trayectoria de Madygraf en impresión y soluciones gráficas: más de 62.000 m² de superficie y tecnología de preimpresión a logística. | 132 |

## Notas (`data/content/notas/*.yml`)

Las notas **no tienen** campo `descripcion` en el modelo (`src/domain/contenido.py`, clase `Nota`). Para usar estas frases hace falta agregar el campo: es un cambio chico en el modelo y en la plantilla, y se pide aparte.

| Slug | Título actual | Propuesta | Largo |
|---|---|---|---|
| `/catalogo-20172018/` | Catalogo 2017/2018 | Catálogo 2017/2018 de Madygraf, publicado para su consulta. | 59 |
| `/expropiacion-rr-donnelley-sesion-propiedad-cooperativa-madygraf-ltda/` | Expropiación de RR Donnelley y sesión de propiedad a Cooperativa Madygraf LTDA | La Ley Provincial 14.929 declara de utilidad pública la ex RR Donnelley y cede la propiedad a la Cooperativa Madygraf LTDA. | 123 |
| `/un-anticapitalismo-del-siglo-xxi/` | Un anticapitalismo del siglo XXI | Erik Olin Wright y la «utopía real»: economía social y trabajo cooperativo como alternativa al capitalismo, con las fábricas recuperadas. | 137 |
| `/wendy-goldman-detras-de-cada-trabajador-hay-una-familia/` | Wendy Goldman: “Detrás de cada trabajador hay una familia” | La historiadora Wendy Goldman visitó la fábrica Madygraf (ex Donnelley) durante su estadía en Buenos Aires. | 107 |

## Otros puntos para revisar con el dueño

- **Título de la home:** el `<title>` queda "Home Madygraf · Madygraf". Es texto público.
- **Typos en el contenido:** "Contactenos" (sin tilde), "Revsita El Gráfico" en `trayectoria` (y "Revista El Gráfico" en otra parte). Son cambios de contenido.
- **Nota de catálogo:** el cuerpo es solo "Publicamos nuestro catálogo 2017/2018. VER CATALOGO". Quizá convenga más contenido antes de indexarla.
