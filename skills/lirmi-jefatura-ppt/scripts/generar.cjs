'use strict';

const fs = require('fs');
const path = require('path');
const os = require('os');

let PPT;
try {
  PPT = require('pptxgenjs');
} catch {
  PPT = require(
    path.join(os.homedir(), '.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/pptxgenjs')
  );
}

const NAVY = '202060';
const GOLD = 'E0C020';
const PAPER = 'FCFAF5';
const INK = '22243C';
const LOGO_PATH = path.join(__dirname, '../assets/colegio-santa-maria-logo.png');
const MARY_PATH = path.join(__dirname, '../assets/virgen-maria-canva.png');

/**
 * Formatea un valor numérico para es-CL eliminando ruido de coma flotante IEEE-754.
 */
function digits(v, maxDecimals = 2) {
  if (v === null) return 'Sin dato';
  const clean = Number(v.toFixed(maxDecimals));
  return new Intl.NumberFormat('es-CL', { maximumFractionDigits: maxDecimals }).format(clean);
}

function getContainBox(pngPath, boxX, boxY, maxW, maxH) {
  const raw = fs.readFileSync(pngPath);
  const ratio = raw.readUInt32BE(16) / raw.readUInt32BE(20);
  const w = Math.min(maxW, maxH * ratio);
  const h = w / ratio;
  return { x: boxX + (maxW - w) / 2, y: boxY + (maxH - h) / 2, w, h };
}

function check(d) {
  const keys = (o, ks) =>
    o &&
    typeof o === 'object' &&
    !Array.isArray(o) &&
    Object.keys(o).length === ks.length &&
    ks.every((k) => Object.hasOwn(o, k));
  const str = (v) => typeof v === 'string' && v.trim().length > 0 && v.length < 140;
  const num = (v, min, max) => v === null || (Number.isFinite(v) && v >= min && v <= max);
  const count = (v) => v === null || (Number.isSafeInteger(v) && v >= 0);

  if (
    !keys(d, ['course', 'period', 'cutoff', 'classGrade', 'classAttendance', 'positive', 'negative', 'students']) ||
    ![d.course, d.period, d.cutoff].every(str) ||
    !num(d.classGrade, 1, 7) ||
    !num(d.classAttendance, 0, 100) ||
    ![d.positive, d.negative].every(count) ||
    !Array.isArray(d.students) ||
    !d.students.every(
      (s) => keys(s, ['name', 'grade', 'attendance']) && str(s.name) && num(s.grade, 1, 7) && num(s.attendance, 0, 100)
    )
  ) {
    throw Error('Entrada no válida; revise esquema, rangos, nulos y campos permitidos.');
  }
}

function top(rows, k) {
  const sorted = rows
    .filter((r) => r[k] !== null)
    .sort((a, b) => b[k] - a[k] || a.name.localeCompare(b.name, 'es'));
  let rank = 0;
  return sorted
    .map((r, i) => {
      if (!i || r[k] !== sorted[i - 1][k]) rank = i + 1;
      return { rank, name: r.name, value: r[k] };
    })
    .filter((x) => x.rank <= 10);
}

async function make(d, internal, file, anonymous = false) {
  const p = new PPT();
  p.layout = 'LAYOUT_WIDE';
  p.author = 'Colegio Santa María';
  p.subject = 'Resumen de jefatura';
  p.title = anonymous ? 'Informe anónimo de jefatura' : 'Informe de jefatura';
  p.company = 'Colegio Santa María';
  p.theme = { headFontFace: 'Aptos Display', bodyFontFace: 'Aptos', lang: 'es-CL' };

  const audience = anonymous ? 'Vista anónima (solo agregados)' : internal ? 'Equipo interno' : 'Familias y apoderados';
  const containLogo = getContainBox(LOGO_PATH, 12.08, 0.17, 0.70, 0.70);
  const footerText = `${d.course}   ·   ${d.period}   ·   Corte: ${d.cutoff}`;

  // El logo, encabezado, línea y pie viven en el layout maestro para no duplicar la imagen en cada diapositiva.
  p.defineSlideMaster({
    title: 'INSTITUCIONAL',
    background: { color: PAPER },
    objects: [
      {
        text: {
          text: 'COLEGIO SANTA MARÍA   /   ' + audience.toUpperCase(),
          options: {
            x: 0.6,
            y: 0.26,
            w: 10,
            h: 0.34,
            fontFace: 'Aptos',
            fontSize: 12,
            color: NAVY,
            bold: true,
            margin: 0,
            valign: 'mid',
          },
        },
      },
      { image: { path: LOGO_PATH, ...containLogo } },
      { line: { x: 0.62, y: 1.94, w: 12.05, h: 0, line: { color: GOLD, width: 2 } } },
      {
        text: {
          text: footerText,
          options: {
            x: 0.62,
            y: 6.97,
            w: 12.05,
            h: 0.28,
            fontFace: 'Aptos',
            fontSize: 13,
            color: NAVY,
            margin: 0,
            valign: 'mid',
          },
        },
      },
    ],
  });

  const txt = (s, v, x, y, w, h, size, opt = {}) =>
    s.addText(String(v), {
      x,
      y,
      w,
      h,
      fontFace: 'Aptos',
      fontSize: size,
      color: INK,
      margin: 0,
      breakLine: false,
      valign: 'mid',
      fit: 'shrink',
      isTextBox: true,
      ...opt,
    });

  const line = (s, x, y, w) => s.addShape(p.ShapeType.line, { x, y, w, h: 0, line: { color: GOLD, width: 2 } });

  function slide(title) {
    const s = p.addSlide({ masterName: 'INSTITUCIONAL' });
    txt(s, title, 0.6, 0.95, 11.6, 0.86, 36, { bold: true, color: NAVY });
    return s;
  }

  function stat(s, x, label, val, desc) {
    txt(s, label, x, 2.58, 5.65, 0.55, 22, { color: NAVY, bold: true });
    txt(s, val, x, 3.2, 5.6, 1.45, 57, { color: NAVY, bold: true });
    line(s, x, 4.85, 4.96);
    txt(s, desc, x, 5.14, 5.65, 0.91, 18);
  }

  // 1. Oración
  let s = slide('Oración');
  txt(s, 'Virgen María,', 0.85, 2.52, 7.2, 0.75, 36, { color: NAVY, bold: true });
  txt(
    s,
    'acompaña a nuestra comunidad. Ayúdanos a reconocer el esfuerzo de cada estudiante y a cuidar con cariño a quienes más nos necesitan.',
    0.87,
    3.33,
    7.15,
    2.0,
    25
  );
  txt(s, 'Amén.', 0.87, 5.53, 6, 0.57, 24, { color: NAVY, bold: true });
  const marianWidth = (4.34 * 1824) / 2272;
  s.addImage({
    path: MARY_PATH,
    x: 8.65 + (3.62 - marianWidth) / 2,
    y: 2.05,
    w: marianWidth,
    h: 4.34,
    altText: 'Virgen María en oración, con manto azul y halo dorado. Acuarela creada en Canva.',
  });

  // 2. Aprendizaje y asistencia del curso
  s = slide('Aprendizaje y asistencia del curso');
  stat(s, 0.83, 'Promedio general', digits(d.classGrade), 'Calificación oficial del curso en el período.');
  stat(
    s,
    7.02,
    'Asistencia',
    digits(d.classAttendance) + (d.classAttendance === null ? '' : ' %'),
    'Porcentaje oficial de asistencia del curso.'
  );

  // 3. Anotaciones del período
  s = slide('Anotaciones del período');
  stat(s, 0.83, 'Positivas', digits(d.positive), 'Reconocimientos registrados para el curso.');
  stat(s, 7.02, 'Negativas', digits(d.negative), 'Registros que invitan a reforzar los acuerdos de convivencia.');

  // 4-5. Rankings (o distribución agregada en modo anónimo, cero nombres)
  if (anonymous) {
    const withGrade = d.students.filter((r) => r.grade !== null);
    s = slide('Distribución de promedios (modo anónimo)');
    const gBands = [
      ['Destacado (6,0 a 7,0)', withGrade.filter((r) => r.grade >= 6.0).length],
      ['Adecuado / medio (5,0 a 5,9)', withGrade.filter((r) => r.grade >= 5.0 && r.grade < 6.0).length],
      ['En seguimiento (4,0 a 4,9)', withGrade.filter((r) => r.grade >= 4.0 && r.grade < 5.0).length],
      ['Descendido (< 4,0)', withGrade.filter((r) => r.grade < 4.0).length],
      ['Sin registro de promedio', d.students.filter((r) => r.grade === null).length],
    ];
    let gy = 2.15;
    for (const [lbl, cnt] of gBands) {
      txt(s, lbl, 0.85, gy, 7.6, 0.5, 20, { color: NAVY, bold: true });
      txt(s, `${cnt} estudiante(s)`, 8.7, gy, 3.5, 0.5, 20, { color: INK });
      gy += 0.72;
    }

    const withAtt = d.students.filter((r) => r.attendance !== null);
    s = slide('Distribución de asistencia (modo anónimo)');
    const aBands = [
      ['Óptima (90% o más)', withAtt.filter((r) => r.attendance >= 90).length],
      ['Preventiva (85% a 89,9%)', withAtt.filter((r) => r.attendance >= 85 && r.attendance < 90).length],
      ['Bajo mínimo referencial (< 85%)', withAtt.filter((r) => r.attendance < 85).length],
      ['Sin registro de asistencia', d.students.filter((r) => r.attendance === null).length],
    ];
    let ay = 2.25;
    for (const [lbl, cnt] of aBands) {
      txt(s, lbl, 0.85, ay, 7.6, 0.5, 20, { color: NAVY, bold: true });
      txt(s, `${cnt} estudiante(s)`, 8.7, ay, 3.5, 0.5, 20, { color: INK });
      ay += 0.82;
    }
  } else {
    for (const [key, title] of [
      ['grade', 'Primeros lugares en notas'],
      ['attendance', 'Primeros lugares en asistencia'],
    ]) {
      const rows = top(d.students, key);
      const pages = Math.max(1, Math.ceil(rows.length / 8));
      for (let i = 0; i < pages; i++) {
        s = slide(title + (pages > 1 ? '  ·  ' + (i + 1) + '/' + pages : ''));
        let y = 2.11;
        const col = (a, b, c, head) => {
          for (const [v, x, wd] of [
            [a, 0.85, 1.5],
            [b, 2.44, 7.8],
            [c, 10.38, 2],
          ]) {
            txt(s, v, x, y, wd, 0.43, head ? 15 : 19, { bold: head, color: head ? NAVY : INK });
          }
          y += 0.47;
        };
        col('PUESTO', 'ESTUDIANTE', key === 'grade' ? 'PROMEDIO' : 'ASISTENCIA', true);
        for (const r of rows.slice(i * 8, i * 8 + 8)) {
          col(r.rank + '°', r.name, digits(r.value, 4) + (key === 'attendance' ? ' %' : ''), false);
        }
        if (!rows.length) txt(s, 'Sin valores disponibles para este período.', 0.85, 3, 11, 1, 23);
        txt(
          s,
          'Posiciones compartidas cuando hay empate. Se incluyen todos los empates del décimo lugar.',
          0.85,
          6.4,
          11.78,
          0.34,
          13,
          { color: NAVY }
        );
      }
    }
  }

  // 6. Cierre según audiencia
  if (internal || anonymous) {
    s = slide('Cobertura para revisión pedagógica');
    const n = d.students.length;
    const msg = n === 0 ? 'Sin registros en el listado conciliado.' : 'Estudiantes con dato válido en el listado conciliado.';
    stat(s, 0.83, 'Con promedio registrado', d.students.filter((r) => r.grade !== null).length + ' / ' + n, msg);
    stat(
      s,
      7.02,
      'Con asistencia registrada',
      d.students.filter((r) => r.attendance !== null).length + ' / ' + n,
      n === 0 ? 'Cargar registros antes de interpretar los rankings.' : 'Revisar registros pendientes antes de interpretar los rankings.'
    );
  } else {
    s = slide('¿Cómo acompañamos al curso?');
    txt(s, '01', 0.84, 2.38, 0.95, 0.66, 27, { color: NAVY, bold: true });
    txt(s, 'Conversar en casa sobre un aprendizaje de la semana y reconocer el esfuerzo.', 1.95, 2.26, 10.2, 1.02, 24);
    line(s, 0.86, 3.55, 11.5);
    txt(s, '02', 0.84, 3.99, 0.95, 0.66, 27, { color: NAVY, bold: true });
    txt(s, 'Acordar una rutina de asistencia y avisar al colegio cuando se necesite apoyo.', 1.95, 3.88, 10.2, 1.02, 24);
    line(s, 0.86, 5.18, 11.5);
    txt(s, 'Gracias por acompañar a nuestra comunidad.', 0.86, 5.65, 11.5, 0.67, 21, { color: NAVY, bold: true });
  }

  await p.writeFile({ fileName: file });
}

async function run(input, out, opts = {}) {
  const d = JSON.parse(fs.readFileSync(input, 'utf8').replace(/^\uFEFF/, ''));
  check(d);
  fs.mkdirSync(out, { recursive: true });
  if (opts && opts.anonymous) {
    const anonFile = path.join(out, 'jefatura-anonima.pptx');
    if (fs.existsSync(anonFile)) throw Error('La salida ya existe. Seleccione una carpeta nueva.');
    await make(d, false, anonFile, true);
    return [anonFile];
  }
  const files = ['jefatura-interno.pptx', 'jefatura-apoderados.pptx'].map((f) => path.join(out, f));
  if (files.some((f) => fs.existsSync(f))) throw Error('La salida ya existe. Seleccione una carpeta nueva.');
  await make(d, true, files[0], false);
  await make(d, false, files[1], false);
  return files;
}

module.exports = { top, check, run };

if (require.main === module) {
  const argv = process.argv.slice(2);
  const anonymous = argv.includes('--anonymous');
  const posArgs = argv.filter((a) => a !== '--anonymous');
  if (posArgs.length !== 2) {
    console.error('Uso: node generar.cjs entrada.json carpeta [--anonymous]');
    process.exitCode = 2;
  } else {
    run(posArgs[0], posArgs[1], { anonymous })
      .then((f) => console.log(f.join('\n')))
      .catch((e) => {
        console.error(e.message);
        process.exitCode = 1;
      });
  }
}
