---
name: lirmi-jefatura-ppt
description: Genera dos PowerPoint institucionales del Colegio Santa María, para equipo interno y apoderados, desde las notas, asistencia, anotaciones y reconocimientos del curso de jefatura en Lirmi.
---

# Informe de jefatura (Antigravity · Centro Jefatura)

Cuando se pida el informe o abrir el panel visual, confirmar curso de jefatura, año escolar, período y fecha de corte si faltan. Si Fernando ya identificó su curso, verificarlo directamente en Lirmi antes de extraer datos. Obtener solo los registros de esa jefatura; no inferir el curso a partir del último visitado. Generar dos PPTX locales distintos; no enviar, publicar ni modificar Lirmi.

- Si el usuario pide abrir o revisar el panel interactivo, invocar la herramienta MCP `open_jefatura_panel` del servidor `lirmi-jefatura-ppt_jefatura` (o iniciar Chrome dedicado con `launch_lirmi_cdp`, sincronizar en paralelo con `sync_jefatura_fast_cdp`, importar exportaciones locales con `sync_from_lirmi_exports`, cargar JSON con `load_jefatura_json`, y generar desde allí con `generate_jefatura_ppts`). También puede lanzarse la aplicación de escritorio sin consola mediante `Centro_Jefatura.vbs`.

## Obtener y conciliar

Usar el subagente integrado `browser` de Antigravity (`Model: "flash"`, salvo indicación contraria) coordinando con la skill `lirmi-auto` si hace falta consultar rutas y `grupo_id` del Colegio Santa María. Abrir `https://inicio.lirmi.com/` o el acceso institucional verificado (`https://login.lirmi.com/login`). Indicarle al subagente que se detenga (`AUTH_REQUIRED`) si aparece pantalla de inicio de sesión; ceder el control a Fernando para que ingrese sus credenciales directamente en el navegador. Nunca pedir contraseñas o códigos en el chat, leer cookies, ni reutilizar perfiles de depuración.

Apenas Fernando confirme el ingreso, retomar la misma sesión mediante `send_message` al mismo `conversationId` (no abrir otro subagente `browser` ni hacer `kill` al finalizar; dejarlo inactivo). Contrastar siempre los orígenes y capturas reportados contra `BROWSER_HOST_FACTS`. Navegar la interfaz **solo en lectura**; no usar endpoints privados, no instalar plugins externos ni usar archivos históricos de Centro Lirmi.

Comprobar visualmente establecimiento (`COLEGIO SANTA MARIA`), curso, año, período y fecha en cada reporte. Encontrar por su etiqueta visible las vistas de promedios, resumen de asistencia y anotaciones/hoja de vida (distinguir la pantalla de pasar lista de un reporte de asistencia acumulada, y verificar que los filtros elegidos realmente se reflejen en resultados o exportaciones). Revisar paginación y cantidad de estudiantes activos (separando estudiantes retirados/trasladados). Usar el promedio general oficial del período y la asistencia acumulada oficial del mismo intervalo; no promediar semestres, porcentajes mensuales o asignaturas a falta del indicador correcto. Recoger el indicador grupal directamente de Lirmi; si no existe dejarlo nulo, no inventar ponderaciones. Si no se puede acceder o falta una fuente tras revisar las vistas autorizadas, solicitar al usuario exportación institucional del mismo curso y corte. No afirmar que se leyó el portal si se usó una exportación. Si falta un reporte completo, detenerse y ofrecer un borrador únicamente si el usuario acepta, con ese bloque marcado como no disponible.

Cruzar listados por identificador interno solo durante la conciliación; resolver homónimos, cambios de matrícula y duplicados. No llevar identificadores al archivo JSON de entrada. Registrar notas 1–7 y porcentajes 0–100 con la precisión visible; cero de asistencia es válido y una celda vacía es nula, nunca cero. Contar anotaciones únicas por categoría explícita de la fuente; no clasificar por sentimiento ni contar neutrales como negativas. No copiar textos, autores ni fechas de incidentes.

## Preparar y diseñar

Aplicar la skill instalada `pptx` (guías de estilo, revisión estructural y validación) manteniendo el generador incluido (`scripts/generar.cjs`) para conservar el diseño institucional. El recurso de identidad es el logo incluido (`assets/colegio-santa-maria-logo.png`); azul `#202060` y dorado `#E0C020` son aproximaciones muestreadas del escudo, no un manual oficial. Ambas versiones abren con la diapositiva titulada «Oración»: oración original breve y la acuarela original de la Virgen María creada con Canva: `assets/virgen-maria-canva.png` (PNG de 1824 × 2272 px; [original en Canva](https://www.canva.com/M/MAHdV-DCdnE)). Insertarla sin deformar ni recortar su halo o sus manos. La copia local sirve sin conexión y sin subir datos a Canva.

A continuación, indicadores del curso, anotaciones grupales y reconocimientos con nombre, puesto y valor. En los dos rankings ordenar por valor oficial descendente, compartir puesto entre iguales e incluir todos los empatados en el corte de diez. Si hay menos de diez registros válidos, mostrar solo los válidos.

El equipo interno recibe además cobertura y controles para la revisión pedagógica; para apoderados usar lenguaje familiar y propuestas colectivas. **En ambos archivos solo mostrar nombres en los dos rankings.** No incluir nombres ni casos individuales en anotaciones, notas del orador, texto alternativo, gráficos embebidos o metadatos. No adjuntar las exportaciones a las presentaciones. No guardar datos reales en la memoria persistente (incluido Engram), en la skill ni en repositorios.

## Generación reproducible

En una carpeta de trabajo local, privada y no sincronizada (por ejemplo, fuera de OneDrive compartido o en carpeta privada indicada por Fernando), preparar un JSON UTF-8 como el siguiente (valores de ejemplo; fechas y cifras se reemplazan). Usar números con punto decimal, o `null` si falta el valor. Registros en `students` ya conciliados, exactamente uno por alumno. No incluir ningún otro campo.

```json
{"course":"6° básico","period":"Primer semestre 2026","cutoff":"30-06-2026","classGrade":5.8,"classAttendance":94.2,"positive":18,"negative":7,"students":[{"name":"Ejemplo ficticio","grade":6.1,"attendance":95.5}]}
```

Ejecutar desde la carpeta de la skill:

```powershell
node scripts/generar.cjs <entrada.json> <directorio-privado-de-salida>
```

Requiere `pptxgenjs` (instalado localmente en `node_modules` de esta skill, con respaldo a la caché local si falta). No sobrescribe archivos: usar un directorio nuevo para cada informe.

Antes de entregar, verificar el paquete `.pptx` (por ejemplo, ejecutando la validación de la skill `pptx` si las dependencias Python están disponibles) y revisar cada diapositiva generada, particularmente empates extensos, nombres largos, legibilidad y marca. Comparar con Lirmi el total de matrícula activa, ambas primeras posiciones, valores de corte, totales y ausencias de datos. Entregar ambos archivos por separado señalando destinatarios, período y limitaciones; eliminar insumos temporales identificados si ya no son necesarios y no dejar archivos reales en carpetas compartidas.
