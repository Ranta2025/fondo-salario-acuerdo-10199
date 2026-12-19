# Guía de uso

**Fondo de salario — Acuerdo 10199/2025**

Esta guía explica, paso a paso, cómo instalar y usar la aplicación para repartir el fondo de salario no
ejecutado entre los trabajadores de la unidad. No hace falta saber nada de informática: cada pantalla tiene
una indicación y el programa avisa cuando algo falta o no cuadra.

[[TOC]]

> **Importante:** el Acuerdo 10199 no fija los criterios de reparto; cada unidad los aprueba en su reglamento
> interno. La aplicación trae los valores del documento «Rafelito 3» como propuesta; revise que coincidan con
> el reglamento de su unidad antes de entregar los resultados.

## 1. Qué hace la aplicación

- Reparte un **monto real** de dinero entre las **áreas y cargos** de la unidad, según las vacantes y el
  salario no ejecutado de cada plaza.
- Calcula el **coeficiente** de cada trabajador (responsabilidad, contribución, tiempo laborado y
  antigüedad) y el **monto que le corresponde**.
- Muestra los resultados y los **exporta para imprimir** en Excel y en Word (diagnóstico para firmar).
- Funciona **sin conexión a internet** y guarda todo en su propia computadora.
- Se organiza en **cuatro pasos** que se recorren en orden: Parámetros, Áreas y cargos, Trabajadores y
  Resultados. Abajo hay botones **‹ Anterior** y **Siguiente ›** para moverse entre ellos.

## 2. Cómo abrir la aplicación

### En Windows (versión ya compilada)

1. Extraiga **toda** la carpeta del archivo `.zip` (clic derecho sobre el zip → **Extraer todo**). No abra el
   programa desde dentro del zip.
2. Entre en la carpeta `FondoSalario` y haga doble clic en **FondoSalario.exe**.
3. Si Windows muestra el aviso azul de SmartScreen: **Más información → Ejecutar de todas formas**. Es un
   aviso normal porque el programa no está firmado digitalmente.
4. Si el antivirus lo pone en cuarentena por error: **Seguridad de Windows → Protección contra virus y
   amenazas → Historial de protección → restaurar y permitir**.

Funciona en Windows de 32 y 64 bits (Windows 8.1, 10 y 11) y no necesita instalar nada. En la misma carpeta
tiene `LEEME.txt` y esta guía (`Guia de uso.pdf`).

### En Linux

- **Versión compilada:** extraiga `FondoSalario-linux.tar.gz` y ejecute `FondoSalario/FondoSalario`.
- **Desde el código:** necesita Python 3.10 o superior con tkinter; ejecute `./abrir.sh` en la carpeta del
  proyecto (la primera vez prepara el entorno sola).

## 3. El proyecto único: cómo se guardan los datos

La aplicación trabaja siempre con **un solo proyecto**. No hace falta crear nada al empezar:

- La primera vez crea el proyecto sola y lo abre directamente.
- **Cada cambio se guarda al momento**: no espere a pulsar Guardar ni le preguntará al cerrar. En la barra de
  arriba del todo siempre verá **«✓ Todo guardado»** con el nombre del proyecto.
- Al abrir el programa de nuevo vuelve exactamente al mismo proyecto, con todos los datos.

### Dónde vive el proyecto

- **Windows:** carpeta `%APPDATA%\FondoSalario` (normalmente
  `C:\Users\<usuario>\AppData\Roaming\FondoSalario`). Allí están `fondo-de-salario.fsal` (el proyecto) y
  `proyecto.txt` (la nota de qué proyecto usar).
- **Linux:** `~/.local/share/fondo-salario/`.

El archivo `.fsal` contiene toda la información. Es pequeño y se puede copiar a una memoria o enviar para
respaldo.

### Cargar un proyecto que ya tiene

Si ya usaba la aplicación antes y tiene un archivo `.fsal` (por ejemplo `fondo-de-salario.fsal`):

1. Pulse **Cargar proyecto…** en la barra superior o en **Archivo → Cargar proyecto…**.
2. Busque y elija su archivo `.fsal`.
3. A partir de ese momento el programa abre **siempre ese mismo proyecto**. No tiene que volver a buscarlo.

Si el archivo recordado se mueve, se borra o no se puede abrir, el programa se lo indica y vuelve a su
proyecto propio. Puede cargar otro cuando quiera; el último que cargue es el que queda en uso.

### Guardar una copia de seguridad

**Archivo → Guardar una copia…** (o el botón **Guardar una copia**) guarda una copia completa del proyecto
en otro archivo `.fsal`. Sirve para:

- hacer una copia de seguridad en una memoria o pendrive;
- guardar el proyecto tal como quedó para el próximo período;
- llevarse los datos a otra computadora (allí use **Cargar proyecto…**).

### Empezar de cero (período nuevo)

No existe un botón «proyecto nuevo» a propósito: siempre se trabaja sobre el mismo proyecto. Para un período
nuevo:

1. Guarde una copia con **Guardar una copia…** si quiere conservar el período anterior.
2. Use **Vaciar trabajadores** (en el Paso 3 o en el menú Archivo) para borrar solo la lista de trabajadores,
   o **Vaciar todo** (Paso 2 o menú Archivo) para borrar áreas, cargos y trabajadores.
3. Las dos opciones piden confirmación antes de borrar. **Los parámetros del Paso 1 no se borran.**

> **Privacidad:** todo queda en su computadora. La aplicación no se conecta a internet y no envía datos a
> ningún sitio.

## 4. Paso 1 — Parámetros

Aquí se definen las reglas del reparto para la unidad.

| Campo | Qué significa | Valor inicial |
|---|---|---|
| Monto real a distribuir | Dinero del fondo que se reparte entre las áreas | 0.00 |
| Meses a pagar | Período que cubre el pago (1 a 12) | 3 |
| Días esperados por mes | Jornada de referencia del mes (1 a 31) | 24 |
| Peso: tiempo trabajado | Importancia del tiempo en el coeficiente | 0.20 |
| Peso: responsabilidad | Importancia del grupo salarial | 0.25 |
| Peso: antigüedad | Importancia de los años de servicio | 0.15 |
| Peso: contribución | Importancia de la evaluación del jefe | 0.40 |
| Escala de responsabilidad | Grupos salariales que dan cada nota | I–V = 1, VI–X = 2, XI–XV = 3, XVI–XX = 4, XXI–XXV = 5 |
| Escala de antigüedad | Años que dan cada nota | hasta 5 = 1, 6–10 = 2, 11–15 = 3, 16–20 = 4, más de 20 = 5 |

- **Los cuatro pesos deben sumar exactamente 1.00.** Si no suman 1.00, el programa muestra un aviso en rojo
  en el propio Paso 1.
- Las escalas se escriben como `desde:nota` separadas por comas; por ejemplo `0:1, 6:2, 11:3, 16:4, 21:5`
  significa «hasta 5 años nota 1, de 6 a 10 nota 2…».
- El botón **Usar los valores del nuevo reglamento** rellena los pesos y las escalas del documento
  «Rafelito 3» sin tocar el monto ni los meses.
- Los cambios del Paso 1 se aplican solos al cambiar de pestaña, o al pulsar **Guardar** / Ctrl+S.
- **Días de los trabajadores:** al cambiar *Meses a pagar* o *Días esperados por mes*, la columna **Días** de
  los trabajadores que están en el valor por defecto se actualiza sola con la nueva multiplicación
  (meses × días esperados por mes). Los días que usted haya puesto a mano en un trabajador se respetan.

## 5. Paso 2 — Áreas y cargos

Las áreas son las dependencias o grupos de la unidad; los cargos son las plazas de cada área.

1. Pulse **Nueva área** y escriba el nombre.
2. Seleccione el área y pulse **Agregar cargo**. En cada cargo escriba:
   - **Aprobadas:** total de plazas aprobadas del cargo.
   - **Vacantes:** plazas vacantes que se van a repartir.
   - **Temporales:** plazas temporalmente vacantes.
   - **Vacantes a distribuir:** cuántas de las vacantes entran al reparto. Si se deja vacío se usan todas.
   - **Salario:** salario mensual de la plaza.
   - **Meses:** meses de salario no ejecutados de ese cargo.
3. Use **Renombrar área**, **Editar cargo** o **Eliminar** (con doble clic también se edita). No se puede
   eliminar un área que todavía tenga trabajadores.
4. La tabla muestra cada cargo con su **monto inejecutado**, y cada área con su **% del total** y su
   **monto a pagar**. Abajo hay una fila **TOTAL** con la suma de todas las columnas (excepto los meses).

Cómo se obtiene el monto de cada plaza: `(vacantes + temporales) × salario × meses` (solo las vacantes que se
decidió distribuir). El porcentaje de cada área es su parte del total inejecutado y ese porcentaje se aplica
al **monto real** del Paso 1. Si no hay fondo no ejecutado, todos los montos dan 0.00 y el programa lo avisa.

### Importar áreas y cargos desde Excel o CSV

- Pulse **Importar Excel/CSV…** (o **Archivo → Guardar plantilla de importación…** para obtener una plantilla
  vacía). La hoja se llama **«Áreas y cargos»** y la primera fila debe tener exactamente estos títulos:
  **Área · Cargo · Aprobadas · Vacantes · Temporales · Vacantes a distribuir · Salario · Meses**.
- Una fila solo con el área crea el área sin cargos.
- La importación **solo agrega lo nuevo**: un cargo que ya existe (misma área y cargo) no se toca.
- Antes de agregar, el programa muestra un resumen para confirmar. Las filas con problemas se listan con su
  número («Fila N: …») y el resto se importa.
- Las vacantes no pueden superar las plazas aprobadas; los números enteros se escriben sin separadores de
  miles (por ejemplo `1200`, no `1,200`).

## 6. Paso 3 — Trabajadores

1. Con al menos un área creada, pulse **Agregar trabajador** y complete:
   - **Nombre y apellidos** y **Carné de identidad**.
   - **Área**, **Cargo** (texto), **Grupo salarial** (romano I a XXV) y **Antigüedad** en años.
   - **Días trabajados en el período:** aparece por defecto **Meses a pagar × Días esperados por mes**;
     puede cambiarlo si el trabajador trabajó otra cantidad de días.
   - **Contribución:** 5 Excepcional, 4 Bueno, 3 Satisfactorio, 2 Regular o 1 Sin bonificación.
   - **Derecho a cobro:** marque la casilla solo si el trabajador asume las tareas de una plaza vacante.
2. **Por defecto todos entran sin derecho a cobro y cobran 0.00.** Para darlo, seleccione uno o varios
   trabajadores (con Ctrl o Mayús) y pulse **Dar derecho a cobro**; para quitarlo, **Quitar derecho a cobro**.
3. La lista está agrupada por área: al abrir un área se ve cada trabajador con su coeficiente y su monto, y
   en la fila del área la **suma de coeficientes** y el **monto a cobrar** de todo el grupo.
4. Puede **Buscar** por nombre o carné, filtrar por **Mostrar** (área) y por **Derecho a cobro**, y usar
   **Vaciar trabajadores** para borrar solo la lista de trabajadores.

### Importar trabajadores desde Excel o CSV

- La hoja se llama **«Trabajadores»** y la primera fila debe tener exactamente:
  **Nombre y apellidos · Carné de identidad · Área · Cargo · Grupo · Antigüedad · Días · Contribución ·
  Derecho a cobro**.
- Importe **primero «Áreas y cargos»** y después «Trabajadores»: cada trabajador debe estar en un área que ya
  exista.
- **Solo agrega lo nuevo:** un trabajador que ya existe (mismo carné o mismo nombre) no se cambia nunca.
- Si **Días** queda vacío se usa *Meses a pagar × Días esperados por mes* de Parámetros; si trae un valor, se
  respeta.
- **Grupo:** número romano de I a XXV. **Antigüedad:** años (entero 0–60). **Contribución:** entero 1 a 5.
  **Derecho a cobro:** Sí o No (si queda vacío, No). El carné se guarda como texto para no perder ceros a la
  izquierda.
- Las filas con problemas se listan con su número de fila y el resto se importa. Antes de agregar se muestra
  un resumen para confirmar.

## 7. Paso 4 — Resultados e impresión

El Paso 4 muestra todo lo que hay que revisar antes de entregar:

- **Totales de áreas y cargos:** aprobadas, vacantes, temporales, a distribuir, monto inejecutado, % del total
  y monto a pagar.
- **Totales de trabajadores:** cuántos hay, cuántos tienen derecho a cobro, cuántos cobran, suma de
  coeficientes y monto a cobrar.
- **Resumen del reparto:** `A distribuir`, `Repartido`, `Cobran X de Y` y el veredicto:
  - **✓ Cuadra** cuando lo repartido coincide con el monto real;
  - **⚠ No cuadra** cuando no coincide;
  - **⚠ Falta el monto real a distribuir** cuando el Paso 1 está en 0.00.
- **Observaciones:** avisos en amarillo (pesos que no suman 1.00, áreas sin trabajadores con derecho a
  cobro, contribución 1, datos no válidos, etc.). Si dice «Sin observaciones: los cálculos cuadran», todo
  está en orden.

### Exportar a Excel (para imprimir)

Pulse **Exportar a Excel…** (también en la barra superior o en **Archivo → Exportar a Excel…**). El archivo
`.xlsx` que se guarda trae:

1. **Hoja 1 - Montos por área:** cada cargo, sus vacantes, salario, meses, monto inejecutado, porcentaje y
   monto a pagar, con totales generales y comprobación de que los porcentajes suman 100.
2. **Hoja 2 - Coeficientes:** cada trabajador con los cuatro indicadores, su coeficiente y su monto a cobrar,
   con subtotales por área y comprobación.
3. **Totales:** las dos tablas del Paso 4, el resumen (incluye si cuadra) y las observaciones: es la hoja
   lista para imprimir de la pantalla de Resultados.
4. **Pre-nómina:** todos los trabajadores con su carné, área, monto a pagar y derecho a cobro (los que no
   cobran aparecen con 0.00), total y comprobación.
5. **Parámetros:** fecha de generación, monto, meses, días esperados, pesos, escalas y observaciones.
6. **Trabajadores** y **Áreas y cargos:** los datos con la misma estructura de importación, para volver a
   cargarlos en otro proyecto o período.

Todas las hojas están preparadas en **A4 horizontal, ajustadas al ancho de la página** y con encabezados
repetidos. Para imprimir: abra el archivo en Excel (o LibreOffice Calc), revise la vista previa y pulse
Imprimir. Si el archivo está abierto en Excel, ciérrelo antes de volver a exportar.

### Diagnóstico (Word)

**Diagnóstico (Word)…** genera el documento para firmar con los datos del proyecto: fecha, introducción
estándar, plantilla aprobada/vacante/temporal, porcentaje que representan las vacantes sobre la plantilla
aprobada, relación de vacantes, monto real, beneficiados por área con subtotales, conclusión y tres líneas de
firma (Departamento Administrativo, Recursos Humanos y Económico). Solo aparecen los trabajadores que cobran
más de 0.00. Si todavía no hay monto o beneficiados, el programa lo avisa antes de generar el documento.

## 8. Cómo se calcula el reparto

1. **Monto no ejecutado por plaza:** `(vacantes + temporalmente vacantes) × salario × meses`.
2. **Porcentaje del área:** su monto no ejecutado dividido entre el total, por 100.
3. **Monto del área:** ese porcentaje aplicado al monto real a distribuir. Los redondeos se hacen al centavo
   por el método del mayor resto, de modo que la suma de las áreas dé exactamente el monto real.
4. **Evaluación de cada trabajador (1 a 5):**
   - **Responsabilidad:** según el grupo salarial (I–V = 1, VI–X = 2, XI–XV = 3, XVI–XX = 4, XXI–XXV = 5).
   - **Contribución:** la nota del jefe (5 Excepcional, 4 Bueno, 3 Satisfactorio, 2 Regular). **La nota 1
     (Sin bonificación) no cobra: su coeficiente es 0.00 y no reduce el monto de los demás.**
   - **Tiempo laborado:** porcentaje de días trabajados sobre `días esperados por mes × meses a pagar`:
     hasta 20 % = 1; hasta 40 % = 2; hasta 60 % = 3; hasta 80 % = 4; más de 80 % = 5. Con 0 días, sin
     puntaje.
   - **Antigüedad:** hasta 5 años = 1; 6–10 = 2; 11–15 = 3; 16–20 = 4; más de 20 = 5.
5. **Coeficiente:** suma de cada evaluación multiplicada por su peso (por defecto 0.25, 0.40, 0.20 y 0.15).
   Los trabajadores sin derecho a cobro tienen coeficiente y monto 0.00 y no se validan sus datos.
6. **Monto del trabajador:** `coeficiente ÷ suma de coeficientes de su área × monto del área`, redondeado al
   centavo con el mayor resto para que el área reparta exactamente su monto.

## 9. Preguntas frecuentes y problemas

**¿Tengo que crear un proyecto nuevo cada vez?**
No. La aplicación usa siempre un solo proyecto y lo abre sola. Para otro período guarde una copia y use
**Vaciar trabajadores** o **Vaciar todo**.

**Abrí la aplicación y aparece un proyecto vacío. ¿Perdí mis datos?**
No. Si antes cargó un proyecto, el programa lo recuerda; pero si el archivo se movió o borró, vuelve a su
proyecto propio. Pulse **Cargar proyecto…** y elija su `.fsal`. Sus datos siguen en el archivo.

**Cobran 0.00 todos los trabajadores.**
Revise el Paso 4 y las observaciones: probablemente falte el **monto real a distribuir** (Paso 1), que los
trabajadores no tengan marcado **Derecho a cobro** (Paso 3), que no haya vacantes a distribuir o que la
contribución sea 1 (sin bonificación).

**El veredicto dice «No cuadra».**
Mire las observaciones. Puede haber un área con monto asignado y sin trabajadores con derecho a cobro, o
datos de un trabajador que el programa no puede usar (por ejemplo, grupo salarial faltante). Corrija lo que
indica la observación y el cálculo se actualiza solo.

**Quiero cambiar los días de todos los trabajadores porque cambié los meses.**
Cámbielos en el Paso 1: los trabajadores que estén en el valor por defecto se actualizan solos. Los que
tengan días puestos a mano quedan como están; cámbielos uno a uno si hace falta.

**El archivo de importación no se acepta.**
El mensaje dice qué columna falta o qué fila tiene el problema. Compruebe que la primera fila tenga los
títulos exactos de la plantilla (**Guardar plantilla**) y que los nombres de las hojas sean «Trabajadores» y
«Áreas y cargos». Importe primero las áreas y cargos.

**No puedo guardar el Excel o el Word.**
Seguramente el archivo está abierto en Excel o Word: ciérrelo e inténtelo otra vez. Elija otro nombre si
quiere conservar el anterior.

**¿Cómo imprimo?**
Abra el Excel exportado o el Diagnóstico en Word y use Archivo → Imprimir. Las hojas del Excel ya están en
A4 horizontal ajustadas al ancho. La hoja **Totales** es la que reproduce la pantalla de Resultados.

**Se ve pequeño o es incómodo.**
La letra es grande a propósito y la ventana se maximiza al abrir. Use los botones **‹ Anterior** y
**Siguiente ›** o las pestañas para moverse.

## 10. Lista de comprobación antes de entregar

1. **Paso 1:** monto real a distribuir, meses y días esperados; pesos que suman 1.00; escalas revisadas
   según el reglamento de la unidad.
2. **Paso 2:** todas las áreas y cargos con vacantes, salario y meses correctos; el **TOTAL** coincide con lo
   esperado.
3. **Paso 3:** trabajadores completos, días correctos y **Derecho a cobro** marcado solo a quienes
   corresponde.
4. **Paso 4:** el veredicto dice **✓ Cuadra** y las observaciones están revisadas.
5. **Exportar a Excel** y **Diagnóstico (Word)**: revisar el contenido, imprimir y firmar.
6. **Guardar una copia** del proyecto para conservar el respaldo del período.
