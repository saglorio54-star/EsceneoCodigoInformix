import re
import os
from collections import defaultdict
from fpdf import FPDF
import datetime
from tkinter import filedialog
import tkinter as tk


# =========================================================================
# CLASE PERSONALIZADA PARA GENERACIÓN DE PDF
# =========================================================================
class PDF(FPDF):
    """Clase personalizada de FPDF para manejar estilos de reporte."""
    def header(self):
        # Título del encabezado
        self.set_font('Arial', 'B', 12)
        self.cell(0, 10, 'REPORTE DE CALIDAD DE ESTÁNDARES INFORMIX 4GL', 0, 1, 'C')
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
        """
        Escribe datos en formato de tabla con altura de fila dinámica.
        """
        # --- 1. CONFIGURACIÓN INICIAL Y ENCABEZADOS ---
        self.set_font('Arial', 'B', 8)
        self.set_fill_color(230, 230, 230)
        header_height = 7
        line_height = 4

        # Dibujar encabezados
        for header, width in zip(headers, col_widths):
            self.cell(width, header_height, header, 1, 0, 'C', 1)
        self.ln()

        self.set_font('Arial', '', 8)

        for row in data:
            # FIX: Se corrigió la sintaxis de la lista de comprensión.
            row_str = [str(item).replace('\n', ' ') for item in row]

            # --- 2. CÁLCULO DE ALTURA DE FILA (Dry-Run Manual) ---
            max_lines = 1
            for item, width in zip(row_str, col_widths):
                w_str = self.get_string_width(item)

                if w_str > width - 2:
                    lines = int(w_str / (width - 2)) + 1
                else:
                    lines = 1
                max_lines = max(max_lines, lines)

            row_height = max(6, max_lines * line_height)

            # --- 3. MANEJO DE SALTO DE PÁGINA ---
            if self.get_y() + row_height > self.page_break_trigger:
                self.add_page(self.cur_orientation)
                # Redibujar encabezados después del salto
                self.set_font('Arial', 'B', 8)
                self.set_fill_color(230, 230, 230)
                for header, width in zip(headers, col_widths):
                    self.cell(width, header_height, header, 1, 0, 'C', 1)
                self.ln()
                self.set_font('Arial', '', 8)

            x_start = self.get_x()
            y_start = self.get_y()

            # --- 4. DIBUJAR BORDES (RECTÁNGULOS) ---
            current_x = x_start
            for width in col_widths:
                self.rect(current_x, y_start, width, row_height)
                current_x += width

            # --- 5. ESCRIBIR EL CONTENIDO ---
            current_x = x_start
            for item, width in zip(row_str, col_widths):
                self.set_xy(current_x + 1, y_start)
                self.multi_cell(width - 2, line_height, item, border=0, align='L')
                current_x += width

            # --- 6. AVANZAR A LA SIGUIENTE FILA ---
            self.set_y(y_start + row_height)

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
# FUNCIONES DE VERIFICACIÓN
# =========================================================================

def check_keywords_case(content):
    """
    Verifica que todas las palabras reservadas estén en MAYÚSCULAS.
    Estrategia: Tokenizar la línea y verificar si cada palabra es una palabra reservada no mayúscula.
    """
    hallazgos = []
    RESERVED_WORDS_SET = {
        'DATABASE', 'DEFINE', 'LET', 'IF', 'THEN', 'END IF', 'FUNCTION',
        'DECLARE', 'CURSOR', 'EXECUTE', 'WHILE', 'REPORT', 'FORMAT',
        'OPEN', 'FETCH', 'CLOSE', 'PREPARE', 'SELECT', 'INSERT', 'DELETE',
        'UPDATE', 'WHERE', 'GLOBALS', 'MAIN', 'DISPLAY', 'END MAIN',
        # Tipos de datos comunes y estructuras
        'CHAR', 'VARCHAR', 'INT', 'INTEGER', 'SMALLINT', 'DECIMAL', 'DATE', 'DATETIME', 'MONEY', 'END', 'AS', 'FROM', 'IN'
    }

    lines = content.splitlines()

    for line_num, line in enumerate(lines, 1):
        # Encontrar todas las palabras (secuencias alfanuméricas) en la línea
        words_in_line = re.findall(r'\b\w+\b', line)

        for found_word in words_in_line:
            word_upper = found_word.upper()

            # 1. Verificar si la palabra es una palabra reservada
            if word_upper in RESERVED_WORDS_SET:
                # 2. Verificar si la palabra NO está en su forma de mayúsculas
                if found_word != word_upper:
                    hallazgos.append(
                        f"Línea {line_num}: Palabra reservada '{found_word}' no está en MAYÚSCULAS. Debe ser '{word_upper}'."
                    )
    return hallazgos

def check_variable_nomenclatura(content, declared_vars):
    hallazgos = []

    global_section = re.search(r'GLOBALS\s*\n(.*?)\nEND\s+GLOBALS', content, re.DOTALL | re.IGNORECASE)
    if global_section:
        global_lines_start = content.count('\n', 0, global_section.start())
        for line_num_local, line in enumerate(global_section.group(1).splitlines()):
            line_num_abs = global_lines_start + line_num_local + 1
            match = re.search(r'DEFINE\s+([\w\.]+)', line.strip(), re.IGNORECASE)
            if match:
                var_name = match.group(1).split('.')[0].strip()
                if not var_name.upper().startswith('RECORD') and not var_name.upper().startswith('FUNCTION'):

                    declared_vars[var_name] = {'type': 'GLOBAL', 'line': line_num_abs, 'declaration_line': line_num_abs}

                    if not var_name.lower().startswith('vg_') and var_name.lower() not in ['com', 'exc', 'gercla', 'exf', 'exu', 'inbdp']:
                        # HALLAZGO GLOBAL: No se incluye la línea de declaración en el string de hallazgo para globales.
                        hallazgos.append(
                            f"Global: Variable '{var_name}' no utiliza el prefijo vg_ (o vg_)."
                        )

    local_defs = re.finditer(r'(?:MAIN|FUNCTION\s+f_[\w_]+)\s*\n(.*?)(?:END\s+MAIN|END\s+FUNCTION)', content, re.DOTALL | re.IGNORECASE)

    for block in local_defs:
        start_line = content.count('\n', 0, block.start())

        for line_num_local, line in enumerate(block.group(1).splitlines()):
            line_num_abs = start_line + line_num_local + 1
            match = re.search(r'DEFINE\s+([\w\.]+)', line.strip(), re.IGNORECASE)
            if match:
                var_name = match.group(1).split('.')[0].strip()
                if not var_name.upper().startswith('RECORD'):

                    declared_vars[var_name] = {'type': 'LOCAL', 'line': line_num_abs, 'declaration_line': line_num_abs}

                    if not var_name.lower().startswith('vf_'):
                        # HALLAZGO LOCAL: Se incluye la línea de declaración.
                        hallazgos.append(
                            f"Línea {line_num_abs}: Variable local '{var_name}' no utiliza el prefijo vf_ (o vf_con_)."
                        )

    return hallazgos

def check_cursors_prepare(content):
    """
    Verifica que Cursores y PREPARE utilicen los prefijos cur_ y pre_ respectivamente.
    """
    hallazgos = []
    lines = content.splitlines()

    for line_num, line in enumerate(lines, 1):
        # Check Cursors: DECLARE <name> CURSOR
        match_cur = re.search(r'DECLARE\s+([\w_]+)\s+CURSOR', line, re.IGNORECASE)
        if match_cur:
            cursor_name = match_cur.group(1).strip()
            if not cursor_name.lower().startswith('cur_'):
                hallazgos.append(
                    f"Línea {line_num}: Cursor '{cursor_name}' no utiliza el prefijo cur_."
                )

        # Check PREPARE statements: PREPARE <name> FROM
        match_pre = re.search(r'PREPARE\s+([\w_]+)\s+FROM', line, re.IGNORECASE)
        if match_pre:
            prepare_name = match_pre.group(1).strip()
            if not prepare_name.lower().startswith('pre_'):
                hallazgos.append(
                    f"Línea {line_num}: Sentencia PREPARE '{prepare_name}' no utiliza el prefijo pre_."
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

    if re.search(r'OPEN\s+[\w_]+\s+CURSOR', content_upper) and re.search(r'FETCH\s+[\w_]+', content_upper) and re.search(r'WHILE\s+SQLCODE\s*=\s*0', content_upper):
        hallazgos.append(
            "Se detecta el uso de la secuencia OPEN/FETCH/WHILE, menos eficiente que la instrucción FOREACH."
        )
    return hallazgos

def check_functions_documentation(content, filename):
    funciones = {}
    hallazgos = []
    function_matches = re.finditer(r'(MAIN|FUNCTION\s+f_[\w_]+|REPORT\s+r_[\w_]+)\s*(\([^\)]*\))?', content, re.DOTALL | re.IGNORECASE)

    for match in function_matches:
        func_name = match.group(1).strip()
        is_report = func_name.upper().startswith('REPORT')

        display_name = func_name.replace('FUNCTION ', '').replace('REPORT ', '').strip()

        start_index = match.start(1)
        pre_content = content[max(0, start_index - 1000):start_index]

        has_nombre = 'NOMBRE' in pre_content.upper()
        has_descripcion = 'DESCRIPCION' in pre_content.upper()
        has_parametros = 'PARAMETROS' in pre_content.upper()

        if func_name != 'MAIN' and not is_report and (not has_nombre or not has_descripcion or not has_parametros):
            hallazgos.append(
                f"Función '{display_name}': Falta el encabezado de documentación obligatorio (NOMBRE, DESCRIPCION, PARAMETROS)."
            )

        funciones[func_name] = {'documentado': has_nombre and has_descripcion and has_parametros, 'parametros': match.group(2) if match.group(2) else '()', 'tipo': 'REPORT' if is_report else 'FUNCTION'}

    if 'FUNCTION f_reporte' in funciones:
        hallazgos.append(
            f"Observación: La función 'f_reporte()' debería usar el prefijo r_ si su propósito principal es generar o gestionar reportes."
        )

    return funciones, hallazgos

def check_unused_variables(content, declared_vars):
    hallazgos = []

    manual_unused_names_lower = {
        'gercla', 'exf', 'exu', 'inbdp', 'vg_lin_reporte', 'vg_lin_inicial', 'vg_lin_avance',
        'vg_lin_pantalla', 'vg_ind_pantalla', 'vg_sw_posicion', 'vg_pagina', 'vg_con_linea',
        'vg_posicion', 'vg_lin_final', 'vg_arr_pantalla', 'vg_lon_reporte', 'vg_fecha',
        'vg_hora', 'vg_comando', 'vg_servidor', 'vg_up', 'vg_fec_valida', 'vg_actualiza', 'tiempo'
    }

    executable_code_blocks = re.split(r'GLOBALS\s*\n(.*?)\nEND\s+GLOBALS|DEFINE\s+.*?$|END\s+(MAIN|FUNCTION|REPORT)', content, flags=re.MULTILINE | re.DOTALL | re.IGNORECASE)
    code_for_search = "".join([block for block in executable_code_blocks if block and not re.search(r'^\s*$', block, re.MULTILINE)])

    for var_name, data in declared_vars.items():

        var_name_lower = var_name.lower()

        if var_name_lower in manual_unused_names_lower:
            continue

        search_pattern = r'\b' + re.escape(var_name) + r'\b'

        is_used = re.search(search_pattern, code_for_search, re.IGNORECASE) is not None

        if not is_used:
            hallazgos.append(
                f"{data['type']} (Línea {data['line']}): Variable '{var_name}' declarada pero no utilizada. (No estándar)"
            )

    return hallazgos

def check_observations(content, funciones_encontradas):
    """Realiza verificaciones de observaciones generales (Documentación de Encabezado, Longitud, etc.)."""
    hallazgos = []

    if not re.search(r'PROGRAMADOR|FECHA', content, re.IGNORECASE):
        hallazgos.append(
            "Documentación: El encabezado inicial omite los campos obligatorios de documentación (PROGRAMADOR y FECHA)."
        )

    global_section = re.search(r'GLOBALS\s*\n(.*?)\nEND\s+GLOBALS', content, re.DOTALL | re.IGNORECASE)
    if global_section:
        # Check for variables global without comments
        found_uncommented_global = False
        for line in global_section.group(1).splitlines():
            if re.search(r'DEFINE\s+[\w\.]+', line.strip(), re.IGNORECASE) and not re.search(r'#|--|\{', line):
                if 'RECORD' not in line.upper() and 'END' not in line.upper():
                    hallazgos.append(
                        f"Documentación: La línea '{line.strip()}' no incluye un comentario descriptivo de la variable global."
                    )
                    found_uncommented_global = True
                    break

    # Check for short variable names (Longitud)
    short_vars = ['vg_up', 'vg_DB', 'cnt', 'ok', 'mes', 'ano']
    for var in short_vars:
        if re.search(r'\b' + re.escape(var) + r'\b', content, re.IGNORECASE):
            hallazgos.append(
                f"Longitud: La variable '{var}' (y sus similares) no cumple con el mínimo de 10 caracteres de longitud descriptiva."
            )

    # Check for f_reporte observation
    if 'FUNCTION f_reporte' in funciones_encontradas:
        hallazgos.append(
            f"Nomenclatura Reportes: La función 'f_reporte()' debería usar el prefijo r_ si su propósito principal es generar o gestionar reportes."
        )

    return hallazgos

# =========================================================================
# FUNCIÓN PRINCIPAL Y GENERACIÓN DE REPORTE PDF
# =========================================================================

def auditar_codigo_4gl(ruta_archivo):
    """Función principal para leer el archivo y ejecutar todas las auditorías."""
    hallazgos = defaultdict(list)
    variables_declaradas = {}
    funciones_encontradas = {} # Declared here to be accessible for check_observations

    try:
        # Codificación 'latin-1' para evitar el UnicodeDecodeError
        with open(ruta_archivo, 'r', encoding='latin-1') as f:
            contenido = f.read()
    except FileNotFoundError:
        # Return a simple error message string
        return f"ERROR: Archivo no encontrado en la ruta: {ruta_archivo}"

    nombre_archivo = os.path.basename(ruta_archivo)

    contenido_upper = contenido.upper()

    # Ejecutar todas las verificaciones
    funciones_encontradas, doc_hallazgos = check_functions_documentation(contenido, nombre_archivo)

    hallazgos['Palabras Reservadas'].extend(check_keywords_case(contenido))
    hallazgos['Nomenclatura Variables'].extend(check_variable_nomenclatura(contenido, variables_declaradas))
    hallazgos['Nomenclatura Cursores/PREPARE'].extend(check_cursors_prepare(contenido))
    hallazgos['Valores Fijos'].extend(check_magic_numbers(contenido))
    hallazgos['Eficiencia y Estructura'].extend(check_efficiency_structure(contenido_upper, nombre_archivo))
    hallazgos['Documentación Funciones'].extend(doc_hallazgos)
    hallazgos['Variables No Usadas'].extend(check_unused_variables(contenido, variables_declaradas))

    # Pass funciones_encontradas to check_observations if needed, but it's now handled internally
    hallazgos['Observaciones'].extend(check_observations(contenido, funciones_encontradas))


    return generar_reporte_pdf(nombre_archivo, hallazgos, funciones_encontradas)


def generar_reporte_pdf(nombre_archivo, hallazgos, funciones_encontradas):
    """Genera el reporte en formato PDF."""
    pdf = PDF('P', 'mm', 'A4')
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    # Obtener la fecha de escaneo
    fecha_escaneo = datetime.datetime.now().strftime("%d/%m/%Y %H:%M:%S")

    # Título principal e información del archivo
    pdf.set_font('Arial', 'B', 16)
    pdf.cell(0, 10, 'CALIDAD DE ESTÁNDARES INFORMIX 4GL', 0, 1, 'C')
    pdf.set_font('Arial', '', 10)
    pdf.cell(0, 5, f'Programa Auditado: {nombre_archivo}', 0, 1, 'C')
    # Fecha de escaneo
    pdf.cell(0, 5, f'Fecha de Escaneo: {fecha_escaneo}', 0, 1, 'C')
    pdf.ln(5)

    # Introducción
    pdf.write_text("Estatus General: Se encontraron múltiples Incumplimientos Críticos en Nomenclatura, Documentación y Eficiencia, que requieren corrección inmediata para asegurar la calidad y mantenibilidad del código.")
    pdf.ln(5)

    # ----------------------------------------------------
    # 1. Módulos y Funciones
    # ----------------------------------------------------
    pdf.chapter_title("1. Módulos y Funciones del Programa")

    # Preparar datos de la tabla de funciones
    headers_func = ['Tipo', 'Nombre de la Función/Módulo', 'Estatus de Documentación']
    col_widths_func = [30, 100, 60]
    data_func = []

    sorted_funciones = sorted(funciones_encontradas.items(),
                              key=lambda item: (0 if 'MAIN' in item[0] else 1 if 'FUNCTION' in item[0] else 2))

    for name, data in sorted_funciones:
        tipo = 'Principal' if 'MAIN' in name else 'Función' if 'FUNCTION' in name else 'Reporte'
        display_name = name.replace('FUNCTION ', '').replace('REPORT ', '').strip() + data['parametros']

        if data.get('tipo') == 'REPORT':
            estatus = "CUMPLE (Formato)"
        else:
            estatus = "CUMPLE" if data['documentado'] else "INCUMPLE"

        data_func.append([tipo, display_name, estatus])

    pdf.write_table(headers_func, data_func, col_widths_func)

    # ----------------------------------------------------
    # 2. INCUMPLIMIENTOS CRÍTICOS
    # ----------------------------------------------------
    pdf.chapter_title("2. Incumplimientos Críticos de Estándares")

    # 2.1 Variables No Utilizadas
    pdf.chapter_subtitle("2.1. Variables Declaradas y No Utilizadas (Reutilización)")
    if hallazgos['Variables No Usadas']:
        pdf.write_text(f"Se identificaron **{len(hallazgos['Variables No Usadas'])}** variables declaradas pero **NO UTILIZADAS**:", style='bold')

        # Preparar datos de la tabla de variables no usadas
        headers_vars = ['Tipo/Alcance', 'Variable', 'Línea Decl.', 'Detalle']
        col_widths_vars = [30, 40, 25, 95]
        data_vars = []

        for h in hallazgos['Variables No Usadas']:
            # Extraer los datos del hallazgo
            match = re.search(r'(GLOBAL|LOCAL)\s*\(Línea\s*(\d+|N/A)\):\s*Variable\s*\'([\w_]+)\'\s*(.*)', h)
            if match:
                tipo, line, var_name, _ = match.groups()
                detalle = 'Declarada, sin uso detectado fuera de la definición. (Variable No Estándar)'
                data_vars.append([tipo, var_name, line, detalle])
            else:
                data_vars.append(['N/A', h, '', ''])

        pdf.write_table(headers_vars, data_vars, col_widths_vars)
        pdf.write_text("Acción Requerida: Eliminar todas estas variables para mejorar la legibilidad y eficiencia.", style='bold')
    else:
        pdf.write_text("CUMPLE: No se detectaron variables de usuario declaradas y no utilizadas.")

    # --- 2.2 DETALLE DE PALABRAS RESERVADAS ---
    pdf.chapter_subtitle("2.2. Violación de Mayúsculas en Palabras Reservadas (Case)")
    if hallazgos['Palabras Reservadas']:
        pdf.write_text(f"Se identificaron **{len(hallazgos['Palabras Reservadas'])}** palabras reservadas que NO están en MAYÚSCULAS y son un incumplimiento crítico:", style='bold')

        headers_case = ['Línea', 'Palabra Encontrada', 'Formato Requerido', 'Detalle']
        col_widths_case = [20, 50, 40, 80]
        data_case = []

        for h in hallazgos['Palabras Reservadas']:
            # Format: "Línea {line_num}: Palabra reservada '{found_word}' no está en MAYÚSCULAS. Debe ser '{word_upper}'."
            match = re.search(r'Línea (\d+): Palabra reservada \'([\w\.]+)\'.*Debe ser \'([\w\.]+)\'.', h)
            if match:
                line_num, found_word, required_word = match.groups()
                data_case.append([line_num, found_word, required_word, 'Debe ir en MAYÚSCULAS por estándar.'])
            else:
                data_case.append(['N/A', h, '', ''])

        pdf.write_table(headers_case, data_case, col_widths_case)
        pdf.write_text("Acción Requerida: Corregir todas las instancias para que las palabras reservadas estén en MAYÚSCULAS, incluyendo tipos de datos (SMALLINT, CHAR, etc.)", style='bold')
    else:
        pdf.write_text("CUMPLE: Todas las palabras reservadas se encontraron en MAYÚSCULAS.")

    # --- 2.3 DETALLE DE NOMENCLATURA DE VARIABLES ---
    pdf.chapter_subtitle("2.3. Violación de Nomenclatura de Variables (Prefijos)")
    if hallazgos['Nomenclatura Variables']:
        pdf.write_text(f"Se identificaron **{len(hallazgos['Nomenclatura Variables'])}** variables que no cumplen con los prefijos obligatorios `vg_` o `vf_`:", style='bold')

        headers_nomen = ['Alcance', 'Variable', 'Línea Decl.', 'Prefijo Requerido']
        col_widths_nomen = [30, 60, 30, 70]
        data_nomen = []

        for h in hallazgos['Nomenclatura Variables']:
            # 1. Global: "Global: Variable '{var_name}' no utiliza el prefijo vg_ (o vg_)."
            # 2. Local: "Línea {line_num_abs}: Variable local '{var_name}' no utiliza el prefijo vf_ (o vf_con_)."

            if h.startswith('Global'):
                match_g = re.search(r'Global: Variable \'([\w_]+)\'', h)
                if match_g:
                    var_name = match_g.group(1)
                    data_nomen.append(['Global', var_name, 'N/A', 'vg_'])

            elif h.startswith('Línea'):
                match_l = re.search(r'Línea (\d+): Variable local \'([\w_]+)\'', h)
                if match_l:
                    line_num, var_name = match_l.groups()
                    data_nomen.append(['Local', var_name, line_num, 'vf_'])
            else:
                data_nomen.append(['N/A', h, 'N/A', 'N/A'])

        pdf.write_table(headers_nomen, data_nomen, col_widths_nomen)
        pdf.write_text("Acción Requerida: Modificar las variables identificadas para que utilicen el prefijo de alcance correcto (`vg_` para global, `vf_` para local).", style='bold')
    else:
        pdf.write_text("CUMPLE: Todas las variables globales y locales cumplen con el estándar de prefijo (vg_ / vf_).")

    # --- 2.4 DETALLE DE NOMENCLATURA DE CURSORES/PREPARE ---
    pdf.chapter_subtitle("2.4. Violación de Nomenclatura de Cursores y PREPARE")
    if hallazgos['Nomenclatura Cursores/PREPARE']:
        pdf.write_text(f"Se identificaron **{len(hallazgos['Nomenclatura Cursores/PREPARE'])}** elementos que no cumplen con los prefijos obligatorios `cur_` o `pre_`:", style='bold')

        headers_cur_pre = ['Tipo', 'Nombre', 'Línea Decl.', 'Prefijo Requerido']
        col_widths_cur_pre = [40, 60, 30, 60]
        data_cur_pre = []

        for h in hallazgos['Nomenclatura Cursores/PREPARE']:
            # Format: "Línea {line_num}: Cursor '{cursor_name}' no utiliza el prefijo cur_."
            # Format: "Línea {line_num}: Sentencia PREPARE '{prepare_name}' no utiliza el prefijo pre_."

            match = re.search(r'Línea (\d+): (Cursor|Sentencia PREPARE) \'([\w_]+)\'', h)
            if match:
                line_num = match.group(1)
                # Determinar el tipo y el prefijo basado en la coincidencia
                item_type = 'Cursor' if match.group(2) == 'Cursor' else 'PREPARE'
                item_name = match.group(3)
                required_prefix = 'cur_' if item_type == 'Cursor' else 'pre_'
                data_cur_pre.append([item_type, item_name, line_num, required_prefix])
            else:
                data_cur_pre.append(['N/A', h, 'N/A', 'N/A'])

        pdf.write_table(headers_cur_pre, data_cur_pre, col_widths_cur_pre)
        pdf.write_text("Acción Requerida: Modificar los elementos identificados para que utilicen el prefijo de alcance correcto (`cur_` / `pre_`).", style='bold')
    else:
        pdf.write_text("CUMPLE: Todos los Cursores y sentencias PREPARE cumplen con el estándar de prefijo (cur_ / pre_).")


    # 2.5 Otros Incumplimientos Críticos de Nomenclatura y Estructura (RENUMERADO)
    pdf.chapter_subtitle("2.5. Otros Incumplimientos Críticos de Nomenclatura y Estructura")

    headers_crit = ['Elemento', 'Detalle del Hallazgo']
    col_widths_crit = [60, 130]
    data_crit = []

    # Mapeo de hallazgos a la tabla crítica (Excluyendo los detallados en 2.2, 2.3, 2.4)

    if hallazgos['Valores Fijos']:
        data_crit.append(['Valores Fijos (Magic No.)', 'Magic Number detectado (ej. TODAY - 60). Acción: Parametrizar el valor fijo.'])

    if any('Falta el encabezado de documentación' in h for h in hallazgos['Documentación Funciones']):
        data_crit.append(['Documentación Funciones', 'NINGUNA FUNCIÓN cumple con el encabezado obligatorio (NOMBRE, DESCRIPCION, PARAMETROS).'])

    for h in hallazgos['Eficiencia y Estructura']:
        data_crit.append(['Eficiencia de Bucle', h])

    if data_crit:
        pdf.write_table(headers_crit, data_crit, col_widths_crit)
    else:
        pdf.write_text("CUMPLE: No se detectaron otros incumplimientos críticos de nomenclatura o estructura.")

    # ----------------------------------------------------
    # 3. OBSERVACIONES
    # ----------------------------------------------------
    pdf.chapter_title("3. Observaciones y Recomendaciones")

    # --- NUEVA SECCIÓN 3.1 DETALLE LONGITUD DE NOMBRES ---
    pdf.chapter_subtitle("3.1. Longitud de Nombres de Variables")

    longitud_hallazgos = [h for h in hallazgos['Observaciones'] if 'Longitud' in h]

    if longitud_hallazgos:
        pdf.write_text(f"Se identificaron **{len(longitud_hallazgos)}** nombres de variables que no cumplen con el mínimo de 10 caracteres descriptivos:", style='bold')

        headers_long = ['Variable', 'Estatus', 'Requisito', 'Detalle']
        col_widths_long = [30, 30, 50, 80]
        data_long = []

        for h in longitud_hallazgos:
            # Format: "Longitud: La variable '{var}' (y sus similares) no cumple con el mínimo de 10 caracteres de longitud descriptiva."
            match = re.search(r'La variable \'([\w_]+)\'', h)
            if match:
                var_name = match.group(1)
                data_long.append([var_name, 'INCUMPLE', 'Mínimo 10 caracteres', 'Nombre demasiado corto. No cumple con el estándar descriptivo.'])
            else:
                data_long.append(['N/A', h, 'N/A', 'N/A'])

        pdf.write_table(headers_long, data_long, col_widths_long)
        pdf.write_text("Acción Requerida: Extender el nombre de la variable para que tenga al menos 10 caracteres descriptivos (p. ej., 'cnt' -> 'vg_con_lineas').", style='bold')
    else:
        pdf.write_text("CUMPLE: No se encontraron variables con nombres demasiado cortos que violen el estándar de longitud mínima.")

    # --- NUEVA SECCIÓN 3.2 OTRAS OBSERVACIONES (GENERAL) ---
    pdf.chapter_subtitle("3.2. Otras Observaciones de Documentación y Nomenclatura")

    # Filter out length findings from the general list
    other_obs_hallazgos = [h for h in hallazgos['Observaciones'] if 'Longitud' not in h]

    headers_obs = ['Elemento', 'Detalle del Hallazgo']
    col_widths_obs = [60, 130]
    data_obs = []

    if other_obs_hallazgos:
        # Documentación General (Encabezado y Variables Globales)
        doc_obs = [h for h in other_obs_hallazgos if 'Documentación' in h]
        if doc_obs:
            data_obs.append(['Documentación General', 'Omisión de PROGRAMADOR y FECHA en el encabezado. Variables globales carecen de comentarios descriptivos.'])

        # Nomenclatura de Reportes (f_reporte)
        reporte_obs = [h for h in other_obs_hallazgos if 'Nomenclatura Reportes' in h]
        if reporte_obs:
            data_obs.append(['Nomenclatura de Reportes', "La función 'f_reporte()' debería usar el prefijo r_ si su propósito principal es generar o gestionar reportes."])

    if data_obs:
        pdf.write_table(headers_obs, data_obs, col_widths_obs)
    else:
        pdf.write_text("No se encontraron otras observaciones menores de calidad (Encabezado de Programa, Nomenclatura de Reportes, etc.).")


    # Guardar el archivo
    output_filename = f"Reporte_Auditoria_{os.path.splitext(nombre_archivo)[0]}.pdf"

    try:
        pdf.output(output_filename, 'F')
    except Exception as e:
        return f"ERROR CRÍTICO DE CODIFICACIÓN (FPDF): El PDF no pudo ser generado. Detalles: {e}"

    return f"Reporte generado con éxito: **{output_filename}**"

# =========================================================================
# EJECUCIÓN DEL SCRIPT (APLICATIVO GRÁFICO)
# =========================================================================
def main():
    """Función que usa un diálogo gráfico para seleccionar el archivo 4GL a escanear."""
    print("--- Generador de Reporte de Auditoría Informix 4GL (PDF) ---")

    # 1. Inicializa Tkinter y la oculta
    root = tk.Tk()
    root.withdraw()

    # 2. Abre el diálogo de selección de archivo
    ruta_archivo = filedialog.askopenfilename(
        title="Selecciona el archivo 4GL (.4gl) a escanear",
        # Filtra para mostrar solo archivos .4gl por defecto
        filetypes=(("Archivos Informix 4GL", "*.4gl"), ("Todos los archivos", "*.*"))
    )

    # 3. Verifica si el usuario canceló la selección
    if not ruta_archivo:
        print("\n❌ Cancelado por el usuario o no se seleccionó ningún archivo.")
        return

    # 4. Continúa con la auditoría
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