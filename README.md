# Centro Jefatura · Colegio Santa María

Plugin independiente y aplicación de escritorio Windows (`.vbs` sin pantalla negra) para gestionar en un solo lugar los indicadores de tu jefatura desde Lirmi (**notas por asignatura, asistencia acumulada, anotaciones positivas/negativas/observaciones/entrevistas, atrasos y riesgo de repitencia**) y generar las dos presentaciones institucionales (**Equipo Interno** y **Familias y Apoderados**).

## Qué incluye

- **App de escritorio sin pantalla negra (`Centro_Jefatura.vbs`) + servidor local (`server/local_web_server.py`)**: ventana dedicada de Chrome/Edge con ícono del Colegio Santa María, acceso directo de escritorio y puerto local independiente (`8865–8885`).
- **Sincronización rápida estilo Centro Lirmi (`Abrir_Chrome_Lirmi.vbs` + `server/jefatura_cdp_sync.py`)**: descarga en paralelo en solo lectura las planillas oficiales de calificaciones, asistencia, registros/anotaciones, atrasos y riesgo de repitencia desde tu sesión abierta de Lirmi.
- **Panel interactivo (`ui/app.html`)**:
  - **1° Semestre, 2° Semestre y Año completo**: selector de período para analizar notas (`X1`, `X2`, `XF`), asistencia, convivencia y atrasos de cada etapa.
  - **Resumen**: promedios, asistencia, convivencia, atrasos, alertas de repitencia y mapa de diapositivas.
  - **Asistencia**: asistencia oficial vs simulación contando **licencias médicas** y **todos los días justificados** por curso y por estudiante, con desglose por motivo.
  - **Estudiantes**: vista integral por alumno con desglose de **notas por asignatura** e historial individual.
  - **Anotaciones**: bitácora filtrable por estudiante, tipo (`Positiva`, `Negativa`, `Observación`, `Entrevista`) y texto.
  - **Atrasos y Riesgo**: detalle de atrasos, justificaciones, tiempo acumulado y alertas tempranas.
  - **Rankings, Nómina (PPT) y Salidas**: top 10 con empates, editor y generación de `jefatura-interno.pptx` y `jefatura-apoderados.pptx` (`scripts/generar.cjs` con `pptxgenjs@4.0.1`).
- **Skill `lirmi-jefatura-ppt` y reglas (`rules/AGENTS.md`)**: resguardo de privacidad estudiantil, almacenamiento local privado en `%USERPROFILE%\.gemini\antigravity\plugin_data\lirmi-jefatura-ppt\` y operación en solo lectura en Lirmi.

## Instalación en Windows (.exe)

Puedes descargar el instalador `CentroJefatura-Setup-v*.exe` desde [GitHub Releases](https://github.com/Chyszer1/centro-jefatura/releases). Incluye Python, dependencias y Node.js embebido para sincronizar desde Lirmi y generar las presentaciones `.pptx` sin requerir Antigravity ni instalaciones previas.

## Desarrollo y compilación de la interfaz

- La interfaz distribuida [`ui/app.html`](ui/app.html) se compila desde [`ui/src/template.html`](ui/src/template.html) y [`ui/src/app.ts`](ui/src/app.ts) ejecutando:

```powershell
powershell -ExecutionPolicy Bypass -File packaging\build_ui.ps1
```

- Para ejecutar la suite de pruebas unitarias (solo datos sintéticos):

```powershell
python -m unittest discover -s tests -v
```

