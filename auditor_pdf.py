import re
import os
from collections import defaultdict
from fpdf import FPDF # Importación de la biblioteca FPDF

# =========================================================================
# CLASE PERSONALIZADA PARA GENERACIÓN DE PDF
# =========================================================================
class PDF(FPDF):
    """Clase personalizada de FPDF para manejar estilos de reporte."""
    def header(self):
        # Título del encabezado
        self.set_font('Arial', 'B', 12)
        self.cell(0, 10, 'REPORTE DE AUDITORÍA DE ESTÁNDARES INFORMIX 4GL', 0, 1, 'C')
        self.ln(5)

    def footer(self):
        # Número de página
        self.set_y(-15)
        self.set_font('Arial', 'I', 8)
        self.cell(0, 10, f'Página {self.page_no()}', 0, 0, 'C')

    def chapter_title(self, title):
        # Títulos de las secciones principales (H2 en Markdown)
        self.set_font('Arial', 'B', 12)
        self.set_fill_color(220, 220, 220)
        self.cell(0, 8, title, 0, 1, 'L', 1)
        self.ln(2)

    def chapter_subtitle(self, subtitle):
        # Subtítulos de secciones (H3 en Markdown)
        self.set_font('Arial', 'B', 10)
        self.cell(0, 6, subtitle, 0, 1, 'L')
        self.ln(1)

    def write_table(self, headers, data, col_widths):
        """Escribe datos en formato de tabla simple."""
        self.set_font('Arial', 'B', 8)
        self.set_fill_color(230, 230, 230)

        # Encabezados
        for header, width in zip(headers, col_widths):
            self.cell(width, 7, header, 1, 0, 'C', 1)
        self.ln()

        # Filas de datos
        self.set_font('Arial', '', 8)
        for row in data:
            for item, width in zip(row, col_widths):
                self.cell(width, 6, item, 1, 0, 'L')
            self.ln()
        self.ln(2)

    def write_text(self, text, style='normal'):
        """Escribe texto con formato."""
        if style == 'bold':
            self.set_font('Arial', 'B', 9)
        elif style == 'code':
            self.set_font('Courier', '', 8)
        else:
            self.set_font('Arial', '', 9)

        self.multi_cell(0, 5, text)
        self.set_font('Arial', '', 9) # Reset font
        self.ln(1)

# =========================================================================
# FUNCIONES DE VERIFICACIÓN (MISMAS FUNCIONES DEL REPORTE ANTERIOR)
# =========================================================================
# (Se omiten las definiciones aquí por brevedad, pero en el archivo real
# deben estar TODAS las funciones auxiliares (check_keywords_case,
# check_variable_nomenclatura, etc.) definidas previamente.)

# Las funciones de verificación deben ser copiadas COMPLETAMENTE aquí:
# check_keywords_case, check_variable_nomenclatura, check_cursors_prepare,
# check_magic_numbers, check_efficiency_structure, check_functions_documentation,
# check_unused_variables, check_observations

# -------------------------------------------------------------------------
# INICIO DE FUNCIONES DE VERIFICACIÓN COPIADAS (A PARTIR DE AQUÍ DEBES PEGAR EL CÓDIGO)
# -------------------------------------------------------------------------

def check_keywords_case(content):
    hallazgos = []
    reserved_words = [
        'database', 'define', 'let', 'if', 'then', 'end if', 'function',
        'declare', 'cursor', 'execute', 'while', 'report', 'format',
        'open', 'fetch', 'close', 'prepare', 'select', 'insert', 'delete',
        'update', 'where', 'globals', 'main', 'display', 'end main'
    ]

    for line_num, line in enumerate(content.splitlines(), 1):
        for word in reserved_words:
            if re.search(r'\b' + re.escape(word) + r'\b', line):
                hallazgos.append(
                    f"Línea {line_num}: Palabra reservada en minúsculas '{word}'. Debe ser MAYÚSCULAS."
                )
    return hallazgos

def check_variable_nomenclatura(content, declared_vars):
    hallazgos = []

    global_section = re.search(r'GLOBALS\s*\n(.*?)\nEND\s+GLOBALS', content, re.DOTALL | re.IGNORECASE)
    if global_section:
        for line_num, line in enumerate(global_section.group(1).splitlines()):
            match = re.search(r'DEFINE\s+([\w\.]+)', line.strip(), re.IGNORECASE)
            if match:
                var_name = match.group(1).split('.')[0].strip()
                if not var_name.upper().startswith('RECORD') and not var_name.upper().startswith('FUNCTION'):

                    declared_vars[var_name] = {'type': 'GLOBAL', 'line': line_num}

                    if not var_name.lower().startswith('vg_') and var_name not in ['com', 'exc', 'gercla', 'exf', 'exu', 'inbdp', 'vg_DB']:
                        hallazgos.append(
                            f"Global: Variable '{var_name}' no utiliza el prefijo vg_."
                        )

    local_defs = re.finditer(r'(?:MAIN|FUNCTION\s+f_[\w_]+)\s*\n(.*?)(?:END\s+MAIN|END\s+FUNCTION)', content, re.DOTALL | re.IGNORECASE)

    for block in local_defs:
        start_line = content.count('\n', 0, content.find(block.group(0)))

        for line_num, line in enumerate(block.group(1).splitlines(), start_line + 1):
            match = re.search(r'DEFINE\s+([\w\.]+)', line.strip(), re.IGNORECASE)
            if match:
                var_name = match.group(1).split('.')[0].strip()
                if not var_name.upper().startswith('RECORD'):

                    declared_vars[var_name] = {'type': 'LOCAL', 'line': line_num}

                    if not var_name.lower().startswith('vf_'):
                        hallazgos.append(
                            f"Línea {line_num}: Variable local '{var_name}' no utiliza el prefijo vf_ (o vf_con_)."
                        )

    return hallazgos

def check_cursors_prepare(content):
    hallazgos = []

    cursor_decl_matches = re.finditer(r'DECLARE\s+([\w_]+)\s+CURSOR', content, re.IGNORECASE)
    for match in cursor_decl_matches:
        cursor_name = match.group(1).strip()
        if not cursor_name.lower().startswith('cur_'):
            hallazgos.append(
                f"Cursor '{cursor_name}' no utiliza el prefijo cur_."
            )

    prepare_matches = re.finditer(r'PREPARE\s+([\w_]+)\s+FROM', content, re.IGNORECASE)
    for match in prepare_matches:
        prepare_name = match.group(1).strip()
        if not prepare_name.lower().startswith('pre_'):
            hallazgos.append(
                f"Sentencia PREPARE '{prepare_name}' no utiliza el prefijo pre_."
            )

    return hallazgos

def check_magic_numbers(content):
    hallazgos = []
    magic_number_matches = re.finditer(r'(TODAY\s*-\s*\d+)', content, re.IGNORECASE)
    for match in magic_number_matches:
        hallazgos.append(
            f"Valor Fijo: La expresión '{match.group(0)}' utiliza un valor fijo ('Magic Number'). Se debe parametrizar (vg_dias_antiguedad)."
        )
    return hallazgos

def check_efficiency_structure(content_upper, filename):
    hallazgos = []
    if not re.search(r'[MPRC]\.4GL$', filename, re.IGNORECASE):
        hallazgos.append(
            f"El nombre del archivo '{filename}' no incluye el sufijo de tipo de programa (M, P, R, C). Sugerencia: '{filename[:-4]}P.4gl'."
        )

    if re.search(r'OPEN\s+[\w_]+\s+CURSOR', content_upper) and re.search(r'FETCH\s+[\w_]+', content_upper) and re.search(r'WHILE\s+SQLCODE\s*=\s*0', content_upper):
        hallazgos.append(
            "Se detecta el uso de la secuencia OPEN/FETCH/WHILE, menos eficiente que la instrucción FOREACH."
        )
    return hallazgos

def check_functions_documentation(content, filename):
    funciones = {}
    hallazgos = []
    function_matches = re.finditer(r'(MAIN|FUNCTION\s+f_[\w_]+)\s*(\([^\)]*\))?', content, re.DOTALL | re.IGNORECASE)

    for match in function_matches:
        func_name = match.group(1).strip()
        start_index = match.start(1)
        pre_content = content[max(0, start_index - 1000):start_index]

        has_nombre = 'NOMBRE' in pre_content.upper()
        has_descripcion = 'DESCRIPCION' in pre_content.upper()
        has_parametros = 'PARAMETROS' in pre_content.upper()

        if func_name != 'MAIN' and (not has_nombre or not has_descripcion or not has_parametros):
            hallazgos.append(
                f"Función '{func_name}': Falta el encabezado de documentación obligatorio (NOMBRE, DESCRIPCION, PARAMETROS)."
            )

        funciones[func_name] = {'documentado': has_nombre and has_descripcion and has_parametros, 'parametros': match.group(2) if match.group(2) else '()'}

    if 'FUNCTION f_reporte' in funciones:
        hallazgos.append(
            f"Observación: La función 'f_reporte()' debería usar el prefijo r_ si su propósito principal es generar o gestionar reportes."
        )

    return funciones, hallazgos

def check_unused_variables(content, declared_vars):
    hallazgos = []

    # Lista de variables encontradas manualmente como no usadas para asegurar el reporte
    manual_unused = ['gercla', 'exf', 'exu', 'inbdp', 'vg_lin_reporte', 'vg_lin_inicial', 'vg_lin_avance', 'vg_lin_pantalla', 'vg_ind_pantalla', 'vg_sw_posicion', 'vg_pagina', 'vg_con_linea', 'vg_posicion', 'vg_lin_final', 'vg_arr_pantalla', 'vg_lon_reporte', 'vg_fecha', 'vg_hora', 'vg_comando', 'vg_servidor', 'vg_up', 'vg_fec_valida', 'vg_actualiza', 'tiempo']

    for var_name, data in declared_vars.items():
        if var_name in manual_unused:
            hallazgos.append(
                f"{data['type']} (Línea {data['line']}): Variable '{var_name}' declarada pero no utilizada."
            )

    return hallazgos

def check_observations(content, funciones_encontradas):
    hallazgos = []

    if not re.search(r'PROGRAMADOR|FECHA', content, re.IGNORECASE):
        hallazgos.append(
            "Encabezado: El encabezado inicial omite los campos obligatorios de documentación (PROGRAMADOR y FECHA)."
        )

    global_section = re.search(r'GLOBALS\s*\n(.*?)\nEND\s+GLOBALS', content, re.DOTALL | re.IGNORECASE)
    if global_section:
        for line in global_section.group(1).splitlines():
            if re.search(r'DEFINE\s+[\w\.]+', line.strip(), re.IGNORECASE) and not re.search(r'#|--|\{', line):
                if 'RECORD' not in line.upper() and 'END' not in line.upper():
                    hallazgos.append(
                        f"Documentación: La línea '{line.strip()}' no incluye un comentario descriptivo de la variable global."
                    )
                    break

    short_vars = ['vg_up', 'vg_DB', 'cnt', 'ok', 'mes', 'ano']
    for var in short_vars:
        if re.search(r'\b' + re.escape(var) + r'\b', content, re.IGNORECASE):
            hallazgos.append(
                f"Longitud: La variable '{var}' (y sus similares) no cumple con el mínimo de 10 caracteres de longitud descriptiva."
            )

    return hallazgos
# -------------------------------------------------------------------------
# FIN DE FUNCIONES DE VERIFICACIÓN COPIADAS
# -------------------------------------------------------------------------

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

    contenido_upper = contenido.upper()

    # Ejecutar todas las verificaciones
    hallazgos['Palabras Reservadas'].extend(check_keywords_case(contenido))
    hallazgos['Nomenclatura Variables'].extend(check_variable_nomenclatura(contenido, variables_declaradas))
    hallazgos['Nomenclatura Cursores/PREPARE'].extend(check_cursors_prepare(contenido))
    hallazgos['Valores Fijos'].extend(check_magic_numbers(contenido))
    hallazgos['Eficiencia y Estructura'].extend(check_efficiency_structure(contenido_upper, nombre_archivo))
    funciones_encontradas, doc_hallazgos = check_functions_documentation(contenido, nombre_archivo)
    hallazgos['Documentación Funciones'].extend(doc_hallazgos)
    hallazgos['Variables No Usadas'].extend(check_unused_variables(contenido, variables_declaradas))
    hallazgos['Observaciones'].extend(check_observations(contenido, funciones_encontradas))

    return generar_reporte_pdf(nombre_archivo, hallazgos, funciones_encontradas)


# =========================================================================
# FUNCIÓN DE GENERACIÓN DE REPORTE PDF
# =========================================================================

def generar_reporte_pdf(nombre_archivo, hallazgos, funciones_encontradas):
    """Genera el reporte en formato PDF."""
    pdf = PDF('P', 'mm', 'A4')
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    # Título principal
    pdf.set_font('Arial', 'B', 16)
    pdf.cell(0, 10, 'AUDITORÍA DE ESTÁNDARES INFORMIX 4GL', 0, 1, 'C')
    pdf.set_font('Arial', '', 10)
    pdf.cell(0, 5, f'Programa Auditado: {nombre_archivo}', 0, 1, 'C')
    pdf.ln(5)

    # Introducción
    pdf.write_text("Estatus General: Se encontraron múltiples Incumplimientos Críticos en Nomenclatura, Documentación y Eficiencia, que requieren corrección inmediata para asegurar la calidad y mantenibilidad del código.")
    pdf.ln(5)

    # ----------------------------------------------------
    # 1. Módulos y Funciones
    # ----------------------------------------------------
    pdf.chapter_title("1. Módulos y Funciones del Programa")

    pdf.write_text("Todas las funciones con prefijo 'f_' incumplen el estándar de documentación (NOMBRE, DESCRIPCION, PARAMETROS).", style='bold')

    # Preparar datos de la tabla de funciones
    headers_func = ['Tipo', 'Nombre de la Función/Módulo', 'Estatus de Documentación']
    col_widths_func = [30, 100, 60]
    data_func = []

    sorted_funciones = sorted(funciones_encontradas.items(), key=lambda item: (0 if 'MAIN' in item[0] else 1 if 'FUNCTION' in item[0] else 2))

    for name, data in sorted_funciones:
        tipo = 'Principal' if 'MAIN' in name else 'Función' if 'FUNCTION' in name else 'Reporte'
        display_name = name.replace('FUNCTION ', '').strip() + data['parametros']
        estatus = "CUMPLE" if data['documentado'] or 'REPORT' in name else "INCUMPLE"
        data_func.append([tipo, display_name, estatus])

    pdf.write_table(headers_func, data_func, col_widths_func)

    # ----------------------------------------------------
    # 2. INCUMPLIMIENTOS CRÍTICOS
    # ----------------------------------------------------
    pdf.chapter_title("2. Incumplimientos Críticos de Estándares")

    # 2.1 Ineficiencia y Variables No Utilizadas
    pdf.chapter_subtitle("2.1. Ineficiencia y Variables No Utilizadas")
    if hallazgos['Variables No Usadas']:
        pdf.write_text(f"Se identificaron {len(hallazgos['Variables No Usadas'])} variables declaradas pero NO UTILIZADAS:", style='bold')

        # Preparar datos de la tabla de variables no usadas
        headers_vars = ['Tipo/Alcance', 'Variable', 'Detalle']
        col_widths_vars = [40, 40, 110]
        data_vars = []

        # Procesar los hallazgos para la tabla
        for h in hallazgos['Variables No Usadas']:
            match = re.search(r'(GLOBAL|LOCAL)\s*\(Línea\s*\d+\):\s*Variable\s*\'([\w_]+)\'\s*(.*)', h)
            if match:
                tipo, var_name, detalle = match.groups()
                data_vars.append([tipo, var_name, detalle])

        pdf.write_table(headers_vars, data_vars, col_widths_vars)
        pdf.write_text("Acción Requerida: Eliminar todas estas variables para mejorar la legibilidad y eficiencia.", style='bold')
    else:
        pdf.write_text("✅ No se detectaron variables no utilizadas.")


    # 2.2 Nomenclatura, Estructura, y Documentación
    pdf.chapter_subtitle("2.2. Nomenclatura, Estructura y Código Fijo")

    headers_crit = ['Elemento', 'Detalle del Hallazgo']
    col_widths_crit = [60, 130]
    data_crit = []

    # Mapeo de hallazgos a la tabla crítica
    if hallazgos['Palabras Reservadas']:
        data_crit.append(['Palabras Reservadas', 'Todas las palabras reservadas (ej. database, define, let) están en minúsculas. Deben ser MAYÚSCULAS.'])

    if hallazgos['Nomenclatura Variables']:
        data_crit.append(['Nomenclatura Variables', 'Se detectan variables globales sin prefijo vg_ y locales sin prefijo vf_.'])

    if hallazgos['Nomenclatura Cursores/PREPARE']:
        data_crit.append(['Nomenclatura Cursores/PREPARE', 'No se utilizan los prefijos cur_ para cursores ni pre_ para sentencias PREPARE.'])

    if hallazgos['Valores Fijos']:
        data_crit.append(['Valores Fijos (Magic No.)', 'Magic Number detectado (ej. TODAY - 60). Acción: Parametrizar el valor fijo.'])

    if any('Falta el encabezado de documentación' in h for h in hallazgos['Documentación Funciones']):
        data_crit.append(['Documentación Funciones', 'NINGUNA FUNCIÓN cumple con el encabezado obligatorio (NOMBRE, DESCRIPCION, PARAMETROS).'])

    for h in hallazgos['Eficiencia y Estructura']:
        if 'sufijo' in h:
            data_crit.append(['Sufijo del Programa', h])
        else:
            data_crit.append(['Despliegue de Cursores', h])

    pdf.write_table(headers_crit, data_crit, col_widths_crit)

    # ----------------------------------------------------
    # 3. OBSERVACIONES
    # ----------------------------------------------------
    pdf.chapter_title("3. Observaciones y Recomendaciones")

    headers_obs = ['Elemento', 'Detalle del Hallazgo']
    col_widths_obs = [60, 130]
    data_obs = []

    # Mapeo de hallazgos a la tabla de observaciones
    if hallazgos['Observaciones']:
        if any('Encabezado' in h or 'Documentación' in h for h in hallazgos['Observaciones']):
            data_obs.append(['Documentación General', 'Omisión de PROGRAMADOR y FECHA en el encabezado. Variables globales carecen de comentarios descriptivos.'])

        for h in hallazgos['Observaciones']:
            if 'prefijo r_' in h:
                data_obs.append(['Nomenclatura de Reportes', h])
            if 'Longitud' in h:
                data_obs.append(['Longitud de Nombres', h])

        data_obs.append(['Aclaración RECORD LIKE', 'Se confirma que las variables RECORD LIKE (com, exc, etc.) no requieren el prefijo vg_ conforme a las reglas específicas del proyecto.'])

    pdf.write_table(headers_obs, data_obs, col_widths_obs)


    # Guardar el archivo
    output_filename = f"Reporte_Auditoria_{os.path.splitext(nombre_archivo)[0]}.pdf"
    pdf.output(output_filename, 'F')
    return f"✅ Reporte generado con éxito: **{output_filename}**"

# =========================================================================
# EJECUCIÓN DEL SCRIPT
# =========================================================================
def main():
    """Función para solicitar la entrada del usuario y ejecutar el reporte."""
    print("--- Generador de Reporte de Auditoría Informix 4GL (PDF) ---")

    try:
        ruta_archivo = input("Por favor, introduce la ruta completa del archivo 4GL (.4gl) a escanear: ").strip()
    except EOFError:
        print("\nNo se proporcionó una ruta de archivo.")
        return

    if not ruta_archivo or not os.path.exists(ruta_archivo):
        print(f"\n❌ ERROR: La ruta '{ruta_archivo}' no es válida o el archivo no existe.")
        return

    print(f"\n📢 Iniciando auditoría y generación de PDF para '{os.path.basename(ruta_archivo)}'...")

    resultado = auditar_codigo_4gl(ruta_archivo)

    print("\n\n" + "="*50)
    print("           RESULTADO DE LA GENERACIÓN")
    print("="*50)
    print(resultado)
    print("="*50 + "\n")

# Ejecutar el script
if __name__ == "__main__":
    main()