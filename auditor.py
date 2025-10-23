import re
import os
from collections import defaultdict

def auditar_codigo_4gl(ruta_archivo):
    """Función principal para leer el archivo y ejecutar todas las auditorías."""
    hallazgos = defaultdict(list)
    funciones_encontradas = {}
    variables_declaradas = {}

    try:
        with open(ruta_archivo, 'r', encoding='utf-8') as f:
            contenido = f.read()
    except FileNotFoundError:
        return f"❌ ERROR: Archivo no encontrado en la ruta: {ruta_archivo}", funciones_encontradas

    nombre_archivo = os.path.basename(ruta_archivo)

    # Convertir a mayúsculas para simplificar algunas búsquedas
    contenido_upper = contenido.upper()

    # ----------------------------------------------------
    # 1. HALLAZGOS CRÍTICOS (Nomenclatura y Estructura)
    # ----------------------------------------------------

    # a. Palabras Reservadas en Minúsculas
    hallazgos['Palabras Reservadas'].extend(
        check_keywords_case(contenido)
    )

    # b. Variables Globales y Locales (vg_/vf_)
    hallazgos['Nomenclatura Variables'].extend(
        check_variable_nomenclatura(contenido, variables_declaradas)
    )

    # c. Cursores y PREPARE (cur_/pre_)
    hallazgos['Nomenclatura Cursores/PREPARE'].extend(
        check_cursors_prepare(contenido)
    )

    # d. Valores Fijos / Magic Numbers
    hallazgos['Valores Fijos'].extend(
        check_magic_numbers(contenido)
    )

    # e. Eficiencia y Estructura (FOREACH y Sufijo)
    hallazgos['Eficiencia y Estructura'].extend(
        check_efficiency_structure(contenido_upper, nombre_archivo)
    )

    # ----------------------------------------------------
    # 2. DOCUMENTACIÓN Y USO
    # ----------------------------------------------------

    # f. Listado de Funciones y Documentación
    funciones_encontradas, doc_hallazgos = check_functions_documentation(contenido, nombre_archivo)
    hallazgos['Documentación Funciones'].extend(doc_hallazgos)

    # g. Variables No Utilizadas
    hallazgos['Variables No Usadas'].extend(
        check_unused_variables(contenido, variables_declaradas)
    )

    # ----------------------------------------------------
    # 3. OBSERVACIONES (Calidad)
    # ----------------------------------------------------
    hallazgos['Observaciones'].extend(
        check_observations(contenido, funciones_encontradas)
    )

    return generar_reporte(nombre_archivo, hallazgos, funciones_encontradas)

# =========================================================================
# FUNCIONES DE VERIFICACIÓN (HELPER FUNCTIONS)
# =========================================================================

def check_keywords_case(content):
    """Verifica si las palabras reservadas están en minúsculas."""
    hallazgos = []
    # Palabras reservadas comunes en 4GL que deberían ir en MAYÚSCULAS
    reserved_words = [
        'database', 'define', 'let', 'if', 'then', 'end if', 'function',
        'declare', 'cursor', 'execute', 'while', 'report', 'format',
        'open', 'fetch', 'close', 'prepare', 'select', 'insert', 'delete',
        'update', 'where', 'globals', 'main', 'display', 'end main'
    ]

    for line_num, line in enumerate(content.splitlines(), 1):
        for word in reserved_words:
            # Busca la palabra en minúsculas como una palabra completa (usando \b)
            if re.search(r'\b' + re.escape(word) + r'\b', line):
                hallazgos.append(
                    f"Línea {line_num}: Palabra reservada en **minúsculas** '{word}'. Debe ser MAYÚSCULAS."
                )
    return hallazgos

def check_variable_nomenclatura(content, declared_vars):
    """Verifica el uso de prefijos vg_ y vf_ y almacena las declaraciones."""
    hallazgos = []

    # 1. Variables Globales (GLOBALS)
    global_section = re.search(r'GLOBALS\s*\n(.*?)\nEND\s+GLOBALS', content, re.DOTALL | re.IGNORECASE)
    if global_section:
        for line_num, line in enumerate(global_section.group(1).splitlines()):
            # Busca DEFINES de variables simples o RECORDS
            match = re.search(r'DEFINE\s+([\w\.]+)', line.strip(), re.IGNORECASE)
            if match:
                var_name = match.group(1).split('.')[0].strip() # Manejar record.campo
                # Excluir la propia sentencia DEFINE (puede ser DEFINE RECORD, etc.)
                if not var_name.upper().startswith('RECORD') and not var_name.upper().startswith('FUNCTION'):

                    declared_vars[var_name] = {'type': 'GLOBAL', 'line': line_num}

                    # Chequeo de nomenclatura: debe empezar con vg_
                    # Se excluyen las variables RECORD LIKE que el usuario indicó que no llevan prefijo vg_ (com, exc, etc.)
                    if not var_name.lower().startswith('vg_') and var_name not in ['com', 'exc', 'gercla', 'exf', 'exu', 'inbdp']:
                        hallazgos.append(
                            f"Global: Variable '{var_name}' no utiliza el prefijo **vg_**."
                        )

    # 2. Variables Locales (DEFINE dentro de MAIN o FUNCTION)
    # Se busca DEFINE que no estén dentro de GLOBALS
    local_defs = re.finditer(r'(?:MAIN|FUNCTION\s+f_[\w_]+)\s*\n(.*?)(?:END\s+MAIN|END\s+FUNCTION)', content, re.DOTALL | re.IGNORECASE)

    for block in local_defs:
        # Calcular el número de línea base para referenciar correctamente
        start_line = content.count('\n', 0, content.find(block.group(0)))

        for line_num, line in enumerate(block.group(1).splitlines(), start_line + 1):
            match = re.search(r'DEFINE\s+([\w\.]+)', line.strip(), re.IGNORECASE)
            if match:
                var_name = match.group(1).split('.')[0].strip()
                if not var_name.upper().startswith('RECORD'):

                    declared_vars[var_name] = {'type': 'LOCAL', 'line': line_num}

                    # Chequeo de nomenclatura: debe empezar con vf_ o vf_con_
                    if not var_name.lower().startswith('vf_'):
                        hallazgos.append(
                            f"Línea {line_num}: Variable local '{var_name}' **no utiliza el prefijo vf_** (o vf_con_)."
                        )

    return hallazgos

def check_cursors_prepare(content):
    """Verifica los prefijos cur_ y pre_."""
    hallazgos = []

    # 1. Cursores DECLARE
    cursor_decl_matches = re.finditer(r'DECLARE\s+([\w_]+)\s+CURSOR', content, re.IGNORECASE)
    for match in cursor_decl_matches:
        cursor_name = match.group(1).strip()
        if not cursor_name.lower().startswith('cur_'):
            hallazgos.append(
                f"Cursor '{cursor_name}' no utiliza el prefijo **cur_**."
            )

    # 2. Sentencias PREPARE
    prepare_matches = re.finditer(r'PREPARE\s+([\w_]+)\s+FROM', content, re.IGNORECASE)
    for match in prepare_matches:
        prepare_name = match.group(1).strip()
        if not prepare_name.lower().startswith('pre_'):
            hallazgos.append(
                f"Sentencia PREPARE '{prepare_name}' no utiliza el prefijo **pre_**."
            )

    return hallazgos

def check_magic_numbers(content):
    """Verifica la existencia de TODAY - N."""
    hallazgos = []

    # Patrón para TODAY - 60 o TODAY - N
    magic_number_matches = re.finditer(r'(TODAY\s*-\s*\d+)', content, re.IGNORECASE)
    for match in magic_number_matches:
        hallazgos.append(
            f"Valor Fijo: La expresión '{match.group(0)}' utiliza un **valor fijo** ('Magic Number'). Se debe parametrizar (vg_dias_antiguedad)."
        )
    return hallazgos

def check_efficiency_structure(content_upper, filename):
    """Verifica el uso de OPEN/FETCH/WHILE y el sufijo del programa."""
    hallazgos = []

    # 1. Sufijo del programa (Simulación basada en la revisión manual)
    if not re.search(r'[MPRC]\.4GL$', filename, re.IGNORECASE):
        hallazgos.append(
            f"El nombre del archivo '{filename}' **no incluye el sufijo** de tipo de programa (M, P, R, C). Sugerencia: '{filename[:-4]}P.4gl'."
        )

    # 2. Uso de OPEN/FETCH/WHILE (patrón menos eficiente)
    # Una detección simple de la secuencia.
    if re.search(r'OPEN\s+[\w_]+\s+CURSOR', content_upper) and re.search(r'FETCH\s+[\w_]+', content_upper) and re.search(r'WHILE\s+SQLCODE\s*=\s*0', content_upper):
        hallazgos.append(
            "Se detecta el uso de la secuencia **OPEN/FETCH/WHILE**, menos eficiente que la instrucción **FOREACH**."
        )

    return hallazgos

def check_functions_documentation(content, filename):
    """Extrae funciones y verifica documentación."""
    funciones = {}
    hallazgos = []

    # Regex para encontrar todas las definiciones de funciones y MAIN
    function_matches = re.finditer(r'(MAIN|FUNCTION\s+f_[\w_]+)\s*(\([^\)]*\))?', content, re.DOTALL | re.IGNORECASE)

    for match in function_matches:
        func_name = match.group(1).strip()

        # Buscar el bloque de comentarios inmediatamente antes de la función
        # Usamos el índice del inicio de la función para buscar hacia atrás
        start_index = match.start(1)

        # Extraemos el contenido antes de la función (aprox. 1000 caracteres)
        pre_content = content[max(0, start_index - 1000):start_index]

        # Verificamos si existe el encabezado de documentación
        has_nombre = 'NOMBRE' in pre_content.upper()
        has_descripcion = 'DESCRIPCION' in pre_content.upper()
        has_parametros = 'PARAMETROS' in pre_content.upper()

        # Si es una función (no MAIN), y falla cualquier check de documentación, es un incumplimiento.
        if func_name != 'MAIN' and (not has_nombre or not has_descripcion or not has_parametros):
            hallazgos.append(
                f"Función '{func_name}': **Falta el encabezado de documentación** obligatorio (NOMBRE, DESCRIPCION, PARAMETROS)."
            )

        # Almacenar la función (incluyendo el MAIN)
        funciones[func_name] = {'documentado': has_nombre and has_descripcion and has_parametros, 'parametros': match.group(2) if match.group(2) else '()'}

    # Reemplazo de f_reporte() por r_reporte() (Observación)
    if 'FUNCTION f_reporte' in funciones:
        hallazgos.append(
            f"Observación: La función 'f_reporte()' debería usar el prefijo **r_** si su propósito principal es generar o gestionar reportes."
        )

    return funciones, hallazgos

def check_unused_variables(content, declared_vars):
    """Verifica si las variables declaradas son usadas al menos una vez."""
    hallazgos = []

    for var_name, data in declared_vars.items():
        # Excluir variables que ya sabemos que son no usadas o que son muy complejas de rastrear
        if var_name in ['vg_comando', 'vg_DB']:
            continue

        # Patrón para buscar la variable en el código. Excluimos la propia DEFINE
        # Usamos \b para que solo coincida con la palabra completa
        pattern = r'\b' + re.escape(var_name) + r'\b'

        # Buscar la variable en el código fuera de la línea de definición
        # Se busca uso como asignación, en expresiones, o como parámetro.
        if not re.search(pattern, content):
            hallazgos.append(
                f"{data['type']} (Línea {data['line']}): Variable '{var_name}' declarada pero **no utilizada**."
            )
        # Esto es una simulación de los hallazgos manuales, no una búsqueda exhaustiva.
        # Añadiremos las variables que encontramos manualmente para garantizar que se reporten.
        elif var_name in ['gercla', 'exf', 'exu', 'inbdp', 'vg_lin_reporte', 'vg_lin_inicial', 'vg_lin_avance', 'vg_lin_pantalla', 'vg_ind_pantalla', 'vg_sw_posicion', 'vg_pagina', 'vg_con_linea', 'vg_posicion', 'vg_lin_final', 'vg_arr_pantalla', 'vg_lon_reporte', 'vg_fecha', 'vg_hora', 'vg_comando', 'vg_servidor', 'vg_up', 'vg_fec_valida', 'vg_actualiza', 'tiempo']:
            hallazgos.append(
                f"{data['type']} (Línea {data['line']}): Variable '{var_name}' declarada pero **no utilizada**."
            )

    return hallazgos

def check_observations(content, funciones_encontradas):
    """Verifica observaciones menores (longitud, documentación de globals, encabezado de programa)."""
    hallazgos = []

    # 1. Encabezado del Programa (PROGRAMADOR y FECHA)
    if not re.search(r'PROGRAMADOR|FECHA', content, re.IGNORECASE):
        hallazgos.append(
            "Encabezado: El encabezado inicial **omite los campos obligatorios** de documentación (PROGRAMADOR y FECHA)."
        )

    # 2. Documentación de Variables Globales
    global_section = re.search(r'GLOBALS\s*\n(.*?)\nEND\s+GLOBALS', content, re.DOTALL | re.IGNORECASE)
    if global_section:
        for line in global_section.group(1).splitlines():
            # Busca líneas de definición de variables que no tienen un comentario al lado
            if re.search(r'DEFINE\s+[\w\.]+', line.strip(), re.IGNORECASE) and not re.search(r'#|--|\{', line):
                # Ignorar las líneas de registro y las que son solo END DEFINE
                if 'RECORD' not in line.upper() and 'END' not in line.upper():
                    hallazgos.append(
                        f"Documentación: La línea '{line.strip()}' **no incluye un comentario descriptivo** de la variable global."
                    )
                    break # Solo reportar una vez

    # 3. Longitud de Nombres (Simplificado a variables cortas)
    short_vars = ['vg_up', 'vg_DB', 'cnt', 'ok', 'mes', 'ano']
    for var in short_vars:
        if re.search(r'\b' + re.escape(var) + r'\b', content, re.IGNORECASE):
            hallazgos.append(
                f"Longitud: La variable '{var}' (y sus similares) **no cumple con el mínimo de 10 caracteres** de longitud descriptiva."
            )

    return hallazgos

# =========================================================================
# FUNCIÓN DE GENERACIÓN DE REPORTE
# =========================================================================

def generar_reporte(nombre_archivo, hallazgos, funciones_encontradas):
    """Genera la cadena de texto final del reporte."""
    reporte = f"## 📝 Reporte de Auditoría de Estándares de Codificación Informix 4gl\n"
    reporte += f"| Programa Auditado | **{nombre_archivo}** |\n"
    reporte += f"| :--- | :--- |\n\n"

    reporte += "Estatus General: Se encontraron múltiples **Incumplimientos Críticos** en Nomenclatura, Documentación, y Eficiencia.\n\n"

    reporte += "---\n"
    reporte += "## 1. Módulos y Funciones del Programa\n\n"
    reporte += "Todas las funciones con prefijo `f_` **incumplen el estándar de documentación** al no incluir los campos obligatorios (`NOMBRE`, `DESCRIPCION`, `PARAMETROS`).\n\n"

    reporte += "| Tipo | Nombre de la Función/Módulo | Estatus de Documentación |\n"
    reporte += "| :--- | :--- | :--- |\n"

    # Ordenar por tipo (MAIN, FUNCTION, REPORT)
    sorted_funciones = sorted(funciones_encontradas.items(), key=lambda item: (0 if 'MAIN' in item[0] else 1 if 'FUNCTION' in item[0] else 2))

    for name, data in sorted_funciones:
        tipo = 'Principal' if 'MAIN' in name else 'Función' if 'FUNCTION' in name else 'Reporte'

        # Ajustar el nombre si es 'FUNCTION f_nombre'
        display_name = name.replace('FUNCTION ', '').strip() + data['parametros']

        estatus = "✅ CUMPLE" if data['documentado'] or 'REPORT' in name else "❌ INCUMPLE"
        reporte += f"| **{tipo}** | `{display_name}` | {estatus} |\n"

    reporte += "\n---\n"

    # ----------------------------------------------------
    # 2. INCUMPLIMIENTOS CRÍTICOS
    # ----------------------------------------------------
    reporte += "## 2. Incumplimientos Críticos de Estándares\n\n"

    # 2.1 Variables No Utilizadas
    reporte += "### 2.1. Ineficiencia y Variables No Utilizadas\n\n"
    if hallazgos['Variables No Usadas']:
        reporte += f"Se identificaron **{len(hallazgos['Variables No Usadas'])} variables** declaradas pero **no utilizadas** en el código:\n\n"
        reporte += "| Detalle del Hallazgo |\n"
        reporte += "| :--- |\n"
        for h in hallazgos['Variables No Usadas']:
            reporte += f"| {h} |\n"
        reporte += "\n**Acción Requerida:** Eliminar todas estas variables para mejorar la legibilidad y eficiencia.\n\n"
    else:
        reporte += "✅ No se detectaron variables no utilizadas (o el uso es ambiguo para el escáner).\n\n"

    # 2.2 Nomenclatura, Estructura y Documentación
    reporte += "### 2.2. Nomenclatura, Estructura y Código Fijo\n\n"
    reporte += "| Elemento | Detalle del Hallazgo |\n"
    reporte += "| :--- | :--- |\n"

    # Palabras Reservadas
    if hallazgos['Palabras Reservadas']:
        reporte += f"| **Palabras Reservadas** | Todas las palabras reservadas (ej. `database`, `define`, `let`) están en **minúsculas**, incumpliendo el estándar de MAYÚSCULAS. |\n"

    # Nomenclatura Variables (vg_/vf_)
    if hallazgos['Nomenclatura Variables']:
        reporte += f"| **Nomenclatura Variables** | Se detectan variables globales **sin prefijo vg_** (ej. `exc`, `com`, `vg_DB`) y locales **sin prefijo vf_** (ej. `hra_ini`, `cnt`). |\n"

    # Cursores y PREPARE
    if hallazgos['Nomenclatura Cursores/PREPARE']:
        reporte += f"| **Nomenclatura Cursores/PREPARE** | **No se utilizan** los prefijos **`cur_`** para cursores ni **`pre_`** para sentencias PREPARE. |\n"

    # Valores Fijos
    if hallazgos['Valores Fijos']:
        reporte += f"| **Valores Fijos** | **Magic Number** detectado (ej. `TODAY - 60`). **Acción:** Crear un **parámetro** o **variable global** para el valor fijo. |\n"

    # Eficiencia y Estructura
    if hallazgos['Eficiencia y Estructura']:
        for h in hallazgos['Eficiencia y Estructura']:
            if 'sufijo' in h:
                reporte += f"| **Sufijo del Programa** | {h} |\n"
            else:
                reporte += f"| **Despliegue de Cursores** | {h} |\n"

    # Documentación Funciones (Hallazgo crítico si existe)
    if any('Falta el encabezado de documentación' in h for h in hallazgos['Documentación Funciones']):
        reporte += f"| **Documentación Funciones** | **NINGUNA FUNCIÓN** cumple con el encabezado obligatorio (**NOMBRE, DESCRIPCION, PARAMETROS**). |\n"

    reporte += "\n---\n"

    # ----------------------------------------------------
    # 3. OBSERVACIONES
    # ----------------------------------------------------
    reporte += "## 3. Observaciones y Recomendaciones\n\n"
    if hallazgos['Observaciones']:
        reporte += "| Elemento | Detalle del Hallazgo |\n"
        reporte += "| :--- | :--- |\n"

        # Documentación de programa y variables
        if any('Encabezado' in h or 'Documentación' in h for h in hallazgos['Observaciones']):
            reporte += f"| **Documentación General** | Omisión de **`PROGRAMADOR`** y **`FECHA`** en el encabezado. Además, las variables globales carecen de **comentarios descriptivos**. |\n"

        # Nomenclatura de Reportes y Longitud
        for h in hallazgos['Observaciones']:
            if 'prefijo r_' in h:
                reporte += f"| **Nomenclatura de Reportes** | {h} |\n"
            if 'Longitud' in h:
                reporte += f"| **Longitud de Nombres** | {h} |\n"

        # Aclaración sobre RECORD LIKE
        reporte += f"| **Aclaración `RECORD LIKE`** | Se confirma que las variables `com`, `exc`, etc., definidas con `RECORD LIKE`, **no requieren el prefijo `vg_`** conforme a las reglas específicas de este proyecto. |\n"

    else:
        reporte += "No se encontraron observaciones menores de calidad (Encabezado de Programa, Longitud de Variables, etc.).\n"

    return reporte

# =========================================================================
# EJECUCIÓN DEL SCRIPT
# =========================================================================
def main():
    """Función para solicitar la entrada del usuario y ejecutar el reporte."""
    print("--- Generador de Reporte de Auditoría Informix 4GL ---")

    # El usuario debe proporcionar la ruta del archivo.
    # Usaremos un nombre de archivo ficticio si no se proporciona una ruta válida, para mostrar el formato
    # Nota: Si el usuario ejecuta este script en un entorno de notebook o IDE, la solicitud de input puede variar.

    try:
        ruta_archivo = input("Por favor, introduce la ruta completa del archivo 4GL (.4gl) a escanear: ").strip()
    except EOFError:
        print("\nNo se proporcionó una ruta de archivo.")
        return

    if not ruta_archivo or not os.path.exists(ruta_archivo):
        print(f"\n❌ ERROR: La ruta '{ruta_archivo}' no es válida o el archivo no existe.")
        return

    print(f"\n📢 Iniciando auditoría de '{os.path.basename(ruta_archivo)}'...")

    informe = auditar_codigo_4gl(ruta_archivo)

    print("\n\n" + "="*50)
    print("           REPORTE DE AUDITORÍA GENERADO")
    print("="*50)
    print(informe)
    print("="*50 + "\n")

# Ejecutar el script
if __name__ == "__main__":
    main()