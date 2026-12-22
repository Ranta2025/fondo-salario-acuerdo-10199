# Fondo de salario — Acuerdo 10199/2025

Aplicación de escritorio, **local** (solo usa internet para actualizarse), para repartir el fondo de salario no ejecutado entre
los trabajadores de una unidad presupuestada y exportar la evidencia de los cálculos a Excel.

El [Acuerdo 10199](https://www.mfp.gob.cu/noticia/919) (Gaceta Oficial Extraordinaria No. 45, 11/08/2025) permite
usar las inejecuciones del fondo de salario para incentivar la estabilidad de la fuerza de trabajo. El acuerdo **no fija
los criterios de reparto**: cada unidad los aprueba en su reglamento interno (Consejo de Dirección, sindicato y
asamblea de trabajadores). Por eso los pesos y las escalas son configurables.

Guía de uso completa para el usuario final: [`docs/Guia_de_uso.pdf`](docs/Guia_de_uso.pdf) (fuente en
[`docs/GUIA_DE_USO.md`](docs/GUIA_DE_USO.md)).

## Cómo se calcula

1. **Monto por área.** Por cada cargo: `(vacantes + temporalmente vacantes) × salario × meses inejecutados`.
   Cada área recibe el porcentaje que representa su monto inejecutado sobre el total (los porcentajes suman 100)
   y ese porcentaje se aplica al monto real a distribuir.
2. **Coeficiente individual.** Cada trabajador se evalúa de 1 a 5 en cuatro indicadores:

   | Indicador | Peso por defecto | Cómo se evalúa |
   |---|---|---|
   | Responsabilidad | 0.25 | grupo salarial: I–V = 1, VI–X = 2, XI–XV = 3, XVI–XX = 4, XXI–XXV = 5 |
   | Contribución | 0.40 | nota que da el jefe: 5 Excepcional, 4 Bueno, 3 Satisfactorio, 2 Regular. **1 = sin bonificación: cobra 0.00** |
   | Tiempo laborado | 0.20 | % de días trabajados sobre (24 × meses a pagar): hasta 20 % = 1, 40 % = 2, 60 % = 3, 80 % = 4, más de 80 % = 5 (0 días = sin puntaje) |
   | Antigüedad | 0.15 | hasta 5 años = 1, 6–10 = 2, 11–15 = 3, 16–20 = 4, más de 20 = 5 |

   `coeficiente = Σ peso × evaluación`
3. **Monto por trabajador.** `coeficiente ÷ suma de coeficientes del área × monto del área`.
   Los redondeos se hacen al centavo con el método del mayor resto, así que **la suma siempre cuadra al centavo**.
4. **Pre-nómina.** Todos los trabajadores, con 0.00 a los que no les toca.

Los pesos (25/40/20/15) y las escalas por defecto siguen el documento «Rafelito 3»: se pueden editar en la pestaña
**Parámetros**. Verifica que coincidan con el reglamento de tu unidad.

## Uso

1. **Parámetros**: monto real a distribuir, meses a pagar, días esperados por mes, pesos y escalas.
2. **Áreas y cargos**: crea las áreas y sus cargos, o impórtalos desde Excel/CSV (ver «Importar» abajo). En cada
   cargo indica plazas aprobadas, vacantes, temporalmente vacantes, vacantes a distribuir, salario y meses.
   La tabla muestra el subtotal de cada área y, abajo, una fila **TOTAL** con la suma de todas las columnas
   (menos los meses). Cada área también muestra su **% del total** y el **monto a pagar**.
3. **Trabajadores**: agrega, edita o elimina trabajadores, o impórtalos desde Excel/CSV. La lista está agrupada por
   área y cada área muestra la **suma de los coeficientes** y el **monto a cobrar** de sus trabajadores (ábrela
   para ver el coeficiente y el monto de cada uno).
   Al agregar un trabajador, **Días** trae por defecto *Meses a pagar × Días esperados por mes* (Paso 1);
   puede cambiarlo si trabajó otra cantidad de días. Si cambia los meses a pagar o los días esperados por mes,
   los trabajadores que siguen en el valor por defecto se actualizan solos; los que ajustó a mano se respetan.
   Por defecto entran **sin derecho a cobro**: el derecho es solo para quienes asumen las tareas de una plaza
   vacante. Márcalo con «Dar derecho a cobro» (puedes seleccionar varios a la vez) o quítalo con «Quitar derecho».
4. **Resultados**: dos tablas de totales (áreas y cargos; trabajadores: cuántos hay, cuántos cobran, suma de
   coeficientes y monto repartido), el aviso de si cuadra y las observaciones. El detalle por área y por trabajador
   está en los pasos 2 y 3. Pulsa **Exportar a Excel** para generar el informe
   (montos por área, coeficientes por trabajador, la hoja **Totales** con las dos tablas, el resumen de si cuadra
   y las observaciones, pre-nómina y parámetros usados), listo para imprimir.
   **Diagnóstico (Word)…** genera el documento para firmar: plantilla aprobada y vacante, el porcentaje que
   representan las vacantes, el listado de vacantes y vacantes temporales, el monto real y los trabajadores
   beneficiados por área, con los espacios de firma del Departamento Administrativo y de los grupos de Recursos
   Humanos y Económico. Lo genera con los datos del proyecto; solo aparecen quienes cobran.

### Vaciar los datos

Para empezar de cero con una plantilla nueva: **Vaciar trabajadores** (paso 3) borra solo la lista de trabajadores, y
**Vaciar todo** (paso 2) borra áreas, cargos y trabajadores. Están en «Más opciones» y en el menú
Archivo. Piden confirmación, no tocan los parámetros del paso 1 y se pueden deshacer.

### Deshacer y copias automáticas

**↶ Deshacer** devuelve los últimos 30 cambios de la sesión. Además, cada día se guarda sola una copia del proyecto
(las 20 últimas): **Archivo → Recuperar una copia automática…**.

### Actualizar

El botón **Actualizar** busca la última [release](../../releases/latest), la descarga (reanudable, con SHA-256
comprobado) y la instala; si algo falla, vuelve la versión anterior. Los datos no se tocan. Funciona en el programa
de Windows a partir de la 0.4.0.

### Importar desde Excel o CSV

La importación usa **una estructura fija**, la misma de las tablas del programa. Pulsa **Más opciones → Guardar una
plantilla de Excel vacía…** (pasos 2 y 3, o menú Archivo) para obtener un Excel con las hojas y los títulos correctos:

| Hoja | Columnas (primera fila, sin cambiar los títulos) |
|---|---|
| **Áreas y cargos** | Área · Cargo · Aprobadas · Vacantes · Temporales · Vacantes a distribuir · Salario · Meses |
| **Trabajadores** | Nombre y apellidos · Carné de identidad · Área · Cargo · Grupo · Antigüedad · Días · Contribución · Derecho a cobro |

- Si el archivo no cumple la estructura, **no se importa nada** y el programa dice qué columna falta.
- **Solo agrega lo nuevo**: un trabajador que ya existe (mismo carné o mismo nombre) o un cargo que ya existe (misma
  área y cargo) **no se toca**. Nada se borra ni se pregunta fila por fila; antes de agregar se muestra un resumen
  para confirmar.
- Si «Días» queda vacío, se usa *Meses a pagar × Días esperados por mes* de Parámetros; si trae un valor, se respeta.
- Las filas con problemas (falta el nombre, grupo que no es romano, área que no existe…) se listan con su número de
  fila y el resto se importa. Importe primero «Áreas y cargos» y después «Trabajadores».
- El informe que exporta el programa **ya trae estas dos hojas** con la misma estructura: sirve para cargar los datos
  en otro proyecto (por ejemplo, el del próximo período).

La aplicación trabaja siempre con **un solo proyecto**: la primera vez lo crea sola y lo abre directamente cada vez
que se inicia, sin preguntar. Cada cambio se guarda al momento. Si ya tienes un proyecto de antes (`.fsal`), usa
**Cargar proyecto…** una sola vez: a partir de ahí se abre ese mismo cada vez que entras. Para una copia de seguridad o
para el próximo período usa **Archivo → Guardar una copia**.

## Abrirlo y compilarlo en tu PC (Linux)

Necesitas Python 3.10 o superior **con tkinter**:

| Sistema | Cómo tener tkinter |
|---|---|
| Ubuntu / Debian | `sudo apt install python3-tk python3-venv` |
| Homebrew (Linux/macOS) | `brew install python-tk` |
| Windows | ya viene con el instalador de python.org |

### Abrir el programa (lo más rápido)

```bash
./abrir.sh                     # la primera vez crea el entorno e instala; después abre tu proyecto
./abrir.sh mi-proyecto.fsal    # abre directamente ese proyecto (sin cambiar el que se abre siempre)
./probar.sh                    # (opcional) pruebas + análisis de código
```

Si todavía no tienes la carpeta:

```bash
git clone https://github.com/Ranta2025/fondo-salario-acuerdo-10199.git
cd fondo-salario-acuerdo-10199
./abrir.sh
```

Si algo falla, el script te dice qué falta (por ejemplo tkinter). Lo de abajo explica lo mismo paso a paso.

**1. Preparar el entorno (una sola vez)**

```bash
cd fondo-salario-acuerdo-10199
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"        # Windows: .venv\Scripts\pip install -e ".[dev]"
```

**2. Abrir el programa** (usa siempre el código actual, sin compilar)

```bash
.venv/bin/python -m fondo_salario                    # abre siempre tu proyecto (lo crea solo la primera vez)
.venv/bin/python -m fondo_salario mi-proyecto.fsal   # abre directamente ese proyecto
```

**3. Comprobar que todo funciona**

```bash
.venv/bin/pytest                # 300+ pruebas; las de la ventana se saltan si no hay pantalla
xvfb-run -a .venv/bin/pytest    # (opcional) con una pantalla virtual, para ejecutarlas todas
.venv/bin/ruff check src tests
```

**4. Compilar un ejecutable para Linux** (carpeta `dist/FondoSalario/`)

```bash
.venv/bin/pip install pyinstaller
.venv/bin/pyinstaller --onedir --windowed --name FondoSalario --paths src \
  --add-data "src/fondo_salario/assets:fondo_salario/assets" src/fondo_salario/__main__.py
cp packaging/LEEME.txt "docs/Guia_de_uso.pdf" dist/FondoSalario/
dist/FondoSalario/FondoSalario                       # ejecutarlo
dist/FondoSalario/FondoSalario --selftest            # abre y cierra la ventana: comprueba que arranca
```

El icono de la ventana y del ejecutable y la paleta de colores salen de `src/fondo_salario/assets/` y
`src/fondo_salario/ui/theme.py`. Para regenerar el icono: `.venv/bin/python packaging/make_icon.py` (necesita
Pillow en el entorno de desarrollo). Para regenerar la guía: `.venv/bin/python packaging/build_guide.py`
(necesita Chromium instalado; el PDF se versiona en `docs/`).

> **El `.exe` de Windows no se puede compilar desde Linux.** PyInstaller solo genera ejecutables
> del sistema donde se ejecuta. Para Windows se compila automáticamente en GitHub (ver abajo) y no hace falta
> Windows para obtenerlo. Probarlo con Wine/Lutris no es fiable: usa el paso 2, que es lo mismo que el `.exe`.

### Windows: programa listo (sin instalar Python)

Cada subida al repositorio compila la aplicación en un Windows real con GitHub Actions
(`.github/workflows/windows.yml`), tras pasar las pruebas, y la empaqueta en `FondoSalario-windows.zip`.
Se descarga desde la última [release](../../releases/latest) (o desde *Actions → artefacto FondoSalario-windows*).

1. Extrae **toda** la carpeta del `.zip` (clic derecho → Extraer todo).
2. Abre la carpeta `FondoSalario` y haz doble clic en `FondoSalario.exe`. No necesita instalación ni internet (salvo para actualizarse).
   Junto al ejecutable van `LEEME.txt` y `Guia de uso.pdf`.

Se entrega como carpeta y no como un único `.exe` porque los ejecutables de un solo archivo sin firmar son
borrados con frecuencia por el antivirus. Aun así, al no estar firmado digitalmente, Windows puede mostrar
SmartScreen (*Más información → Ejecutar de todas formas*); `packaging/LEEME.txt`, incluido en el zip,
explica qué hacer si el antivirus lo pone en cuarentena.

### Publicar una versión

1. Sube `__version__` en `src/fondo_salario/__init__.py` y escribe qué cambió en `CHANGELOG.md`: ese texto es el que se
   lee en «Actualizar el programa».
2. Fusiona en `main` y sube la etiqueta: `git tag v0.4.0 && git push origin v0.4.0`.

GitHub Actions comprueba que la etiqueta y la versión coincidan, compila, prueba el programa y una actualización real en
Windows, y publica la release con `FondoSalario-windows.zip` y `update.json`. No cambies el nombre de esos dos archivos:
los programas instalados los buscan ahí.

## Desarrollo

```bash
pip install -e ".[dev]"
pytest
ruff check src tests
```

Estructura: `domain` (reglas de cálculo, sin dependencias), `persistence` (SQLite), `export` (Excel y Word),
`importers`, `update` (buscar, descargar e instalar versiones), `ui` (tkinter; una pestaña por archivo en `tabs/`,
`theme.py` paleta de colores) y `assets/` (icono). `docs/` tiene `SPEC.md`, la guía
de uso (`GUIA_DE_USO.md` y `Guia_de_uso.pdf`); `packaging/` tiene `LEEME.txt` y los scripts de build del icono y
de la guía. En la copia de trabajo local, `documentos/` guarda los documentos de referencia (`.docx`, `.xlsx`) y
`proyectos/` los archivos `.fsal` de ejemplo o respaldo; ambas están fuera de git.

## Privacidad

Este repositorio no contiene datos reales ni documentos externos, y `.gitignore` bloquea `.xlsx`, `.docx`,
`.csv` y `.fsal` para que los datos de los trabajadores (nombres y carnés de identidad) no se suban por accidente.
