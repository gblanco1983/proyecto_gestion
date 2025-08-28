import os
from flask import (Blueprint, render_template, request, redirect, url_for, flash, make_response, current_app)
from datetime import datetime
from ..db import get_db
from .auth import login_required
from .utils import save_image
from sistema_web.modules.auth import login_required
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.platypus import Paragraph, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet
import io

bp = Blueprint('presupuestos', __name__, url_prefix='/presupuestos')


def format_currency_ars(value):
    if value is None: return "$ 0,00"
    try:
        major, minor = f"{float(value):.2f}".split('.')
        major_with_sep = "{:,}".format(int(major)).replace(",", ".")
        return f"$ {major_with_sep},{minor}"
    except (ValueError, TypeError):
        return "$ 0,00"


@bp.route('/')
@login_required
def listar():
    db = get_db()
    presupuestos = db.execute("""
        SELECT p.*, c.telefono as cliente_telefono 
        FROM presupuestos p LEFT JOIN clientes c ON p.cliente_id = c.id 
        ORDER BY p.id DESC
    """).fetchall()

    presupuestos_formateados = []
    for p in presupuestos:
        p_dict = dict(p)
        p_dict['monto_formateado'] = format_currency_ars(p['monto_presupuesto'])
        presupuestos_formateados.append(p_dict)

    return render_template('presupuestos/index.html', presupuestos=presupuestos_formateados)


@bp.route('/nuevo', methods=('GET', 'POST'))
@login_required
def nuevo():
    db = get_db()
    if request.method == 'POST':
        cliente_sanitizado = ''.join(filter(str.isalnum, request.form['cliente_nombre'])).upper()[:10]
        fecha_str = datetime.now().strftime("%Y%m%d")
        nro_presupuesto = f"PRESUP-{cliente_sanitizado}-{fecha_str}"
        cursor = db.cursor()
        cursor.execute(
            """INSERT INTO presupuestos (numero_presupuesto, cliente_nombre, cliente_direccion, cliente_localidad,
            cliente_telefono, cliente_dni, seguro_empresa, seguro_afiliado, siniestro_fecha,
            siniestro_equipo, siniestro_modelo, siniestro_serie, descripcion_siniestro,
            revision_falla, solucion_propuesta, monto_presupuesto, fecha_creacion, cliente_id) 
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (nro_presupuesto, request.form['cliente_nombre'], request.form['cliente_direccion'],
             request.form['cliente_localidad'],
             request.form['cliente_telefono'], request.form['cliente_dni'], request.form['seguro_empresa'],
             request.form['seguro_afiliado'],
             request.form['siniestro_fecha'], request.form['siniestro_equipo'], request.form['siniestro_modelo'],
             request.form['siniestro_serie'],
             request.form['descripcion_siniestro'], request.form['revision_falla'], request.form['solucion_propuesta'],
             float(request.form.get('monto_presupuesto') or 0.0), datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
             request.form.get('cliente_id'))
        )
        db.commit()
        new_id = cursor.lastrowid
        paths = {}
        for key in ['imagen_ingreso1', 'imagen_ingreso2']:
            if key in request.files:
                path = save_image(request.files[key], 'presupuestos', 'ing', new_id)
                if path: paths[key] = path
        if paths:
            update_query = "UPDATE presupuestos SET " + ", ".join([f"{k} = ?" for k in paths.keys()]) + " WHERE id = ?"
            cursor.execute(update_query, list(paths.values()) + [new_id])
            db.commit()
        flash('¡Presupuesto creado con éxito!', 'success')
        return redirect(url_for('presupuestos.listar'))

    clientes = db.execute('SELECT * FROM clientes ORDER BY nombre').fetchall()
    return render_template('presupuestos/form.html', titulo="Nuevo Presupuesto", presupuesto=None, clientes=clientes)


@bp.route('/<int:id>/editar', methods=('GET', 'POST'))
@login_required
def editar(id):
    db = get_db()
    if request.method == 'POST':
        db.execute(
            """UPDATE presupuestos SET cliente_nombre=?, cliente_direccion=?, cliente_localidad=?, cliente_telefono=?, 
            cliente_dni=?, seguro_empresa=?, seguro_afiliado=?, siniestro_fecha=?, siniestro_equipo=?, 
            siniestro_modelo=?, siniestro_serie=?, descripcion_siniestro=?, revision_falla=?, 
            solucion_propuesta=?, monto_presupuesto=?, cliente_id=? WHERE id=?""",
            (request.form['cliente_nombre'], request.form['cliente_direccion'], request.form['cliente_localidad'],
             request.form['cliente_telefono'], request.form['cliente_dni'], request.form['seguro_empresa'],
             request.form['seguro_afiliado'], request.form['siniestro_fecha'], request.form['siniestro_equipo'],
             request.form['siniestro_modelo'], request.form['siniestro_serie'], request.form['descripcion_siniestro'],
             request.form['revision_falla'], request.form['solucion_propuesta'],
             float(request.form.get('monto_presupuesto') or 0.0), request.form.get('cliente_id'), id)
        )
        paths = {}
        for key in ['imagen_ingreso1', 'imagen_ingreso2', 'imagen_final1', 'imagen_final2']:
            if key in request.files:
                prefix = 'ing' if 'ingreso' in key else 'fin'
                path = save_image(request.files[key], 'presupuestos', prefix, id)
                if path: paths[key] = path
        if paths:
            update_query = "UPDATE presupuestos SET " + ", ".join([f"{k} = ?" for k in paths.keys()]) + " WHERE id = ?"
            db.execute(update_query, list(paths.values()) + [id])
        db.commit()
        flash('¡Presupuesto actualizado!', 'info')
        return redirect(url_for('presupuestos.listar'))

    presupuesto = db.execute('SELECT * FROM presupuestos WHERE id = ?', (id,)).fetchone()
    clientes = db.execute('SELECT * FROM clientes ORDER BY nombre').fetchall()
    return render_template('presupuestos/form.html', titulo="Editar Presupuesto", presupuesto=presupuesto,
                           clientes=clientes)


@bp.route('/<int:id>/eliminar', methods=('POST',))
@login_required
def eliminar(id):
    db = get_db()
    db.execute('DELETE FROM presupuestos WHERE id = ?', (id,))
    db.commit()
    flash('Presupuesto eliminado.', 'warning')
    return redirect(url_for('presupuestos.listar'))


@bp.route('/<int:id>/pdf')
@login_required
def generar_pdf(id):
    db = get_db()
    data = db.execute('SELECT * FROM presupuestos WHERE id = ?', (id,)).fetchone()
    if not data:
        flash('Presupuesto no encontrado.', 'danger')
        return redirect(url_for('presupuestos.listar'))

    config_rows = db.execute("SELECT clave, valor FROM configuracion").fetchall()
    config = {row['clave']: row['valor'] for row in config_rows}

    buffer = io.BytesIO()
    c = canvas.Canvas(buffer, pagesize=letter)
    width, height = letter
    styles = getSampleStyleSheet()
    styleN = styles['Normal']

    color_titulo = colors.HexColor("#343a40")
    color_texto = colors.HexColor("#212529")
    color_linea = colors.HexColor("#adb5bd")
    margen_x = 72
    margen_y_sup = height - 60

    logo_path = os.path.join(current_app.static_folder, 'img', 'logo.png')
    if os.path.exists(logo_path):
        c.drawImage(logo_path, margen_x, margen_y_sup - 30, width=1.5 * inch, preserveAspectRatio=True, anchor='nw')

    c.setFont("Helvetica-Bold", 18)
    c.setFillColor(color_titulo)
    c.drawRightString(width - margen_x, margen_y_sup, config.get('empresa_nombre', 'Presupuesto de Reparación'))
    c.setFont("Helvetica", 9)
    c.setFillColor(color_texto)
    c.drawRightString(width - margen_x, margen_y_sup - 15,
                      f"{config.get('empresa_razon_social', '')} - CUIT: {config.get('empresa_cuit', '')}")
    c.drawRightString(width - margen_x, margen_y_sup - 26,
                      f"{config.get('empresa_direccion', '')}, {config.get('empresa_localidad', '')}")
    c.drawRightString(width - margen_x, margen_y_sup - 37, f"Tel: {config.get('empresa_telefono', '')}")

    y_pos = margen_y_sup - 55
    c.setStrokeColor(color_linea)
    c.line(margen_x, y_pos, width - margen_x, y_pos)
    y_pos -= 30

    c.setFont("Helvetica-Bold", 14)
    c.setFillColor(color_titulo)
    c.drawString(margen_x, y_pos, "Presupuesto de Reparación")
    c.setFont("Helvetica", 10)
    c.drawRightString(width - margen_x, y_pos, f"N°: {data['numero_presupuesto']}")
    y_pos -= 20

    def draw_wrapped_text(text, x, y, max_width, style):
        if text is None: text = ""
        p = Paragraph(text.replace('\n', '<br/>'), style)
        p_width, p_height = p.wrap(max_width, height)
        if y - p_height < 80:
            c.showPage();
            nonlocal y_pos;
            y_pos = margen_y_sup
        p.drawOn(c, x, y - p_height)
        return p_height

    def dibujar_seccion_texto(titulo, contenido):
        nonlocal y_pos
        c.setFont("Helvetica-Bold", 12);
        c.setFillColor(color_titulo)
        c.drawString(margen_x, y_pos, titulo);
        y_pos -= 5
        c.setStrokeColor(color_linea);
        c.line(margen_x, y_pos, margen_x + 200, y_pos);
        y_pos -= 15
        h = draw_wrapped_text(contenido, margen_x, y_pos, width - (2 * margen_x), styleN)
        y_pos -= (h + 20)

    datos_cliente_seguro = [["Cliente:", data['cliente_nombre'], "DNI:", data['cliente_dni']],
                            ["Dirección:", f"{data['cliente_direccion'] or ''} - {data['cliente_localidad'] or ''}",
                             "Teléfono:", data['cliente_telefono']],
                            ["Aseguradora:", data['seguro_empresa'], "N° Afiliado:", data['seguro_afiliado']]]
    c.setFont("Helvetica-Bold", 12);
    c.setFillColor(color_titulo)
    c.drawString(margen_x, y_pos, "DATOS DEL CLIENTE Y SEGURO");
    y_pos -= 25
    cliente_table = Table(datos_cliente_seguro, colWidths=[80, 180, 80, 120])
    cliente_table.setStyle(TableStyle(
        [('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'), ('FONTNAME', (2, 0), (2, -1), 'Helvetica-Bold'),
         ('ALIGN', (0, 0), (0, -1), 'LEFT'), ('ALIGN', (2, 0), (2, -1), 'LEFT'), ('ALIGN', (1, 0), (1, -1), 'LEFT'),
         ('ALIGN', (3, 0), (3, -1), 'LEFT'), ('BOTTOMPADDING', (0, 0), (-1, -1), 6)]))
    tw, th = cliente_table.wrapOn(c, width, height)
    cliente_table.drawOn(c, margen_x, y_pos - th)
    y_pos -= (th + 20)

    dibujar_seccion_texto("DESCRIPCIÓN DEL SINIESTRO",
                          f"<b>Equipo:</b> {data['siniestro_equipo']} {data['siniestro_modelo']} (Serie: {data['siniestro_serie']})<br/><b>Fecha Siniestro:</b> {data['siniestro_fecha']}<br/><br/>{data['descripcion_siniestro']}")
    dibujar_seccion_texto("DIAGNÓSTICO TÉCNICO (REVISIÓN)", data['revision_falla'])
    dibujar_seccion_texto("SOLUCIÓN PROPUESTA", data['solucion_propuesta'])

    c.setStrokeColor(color_linea)
    c.line(margen_x, y_pos, width - margen_x, y_pos);
    y_pos -= 25
    c.setFont("Helvetica-Bold", 14)
    c.setFillColor(color_titulo)
    c.drawString(margen_x, y_pos, "MONTO TOTAL DEL PRESUPUESTO:")
    monto_str = format_currency_ars(data['monto_presupuesto'])
    c.drawRightString(width - margen_x, y_pos, f"{monto_str} (Pesos Argentinos)")
    y_pos -= 40

    c.drawString(margen_x + 50, 100, "____________________________");
    c.drawString(width - margen_x - 170, 100, "______________________")
    c.setFont("Helvetica-Bold", 10)
    c.drawCentredString(margen_x + 150, 85, "Firma Cliente")
    c.drawCentredString(width - margen_x - 70, 85, "Aclaración / DNI")

    image_keys = ['imagen_ingreso1', 'imagen_ingreso2', 'imagen_final1', 'imagen_final2']
    image_paths = [data[key] for key in image_keys if data[key]]
    if image_paths:
        c.showPage()
        c.setFont("Helvetica-Bold", 18);
        c.setFillColor(color_titulo)
        c.drawRightString(width - margen_x, height - 60, "Anexo Fotográfico")
        y_pos_img = height - 60 - 45
        c.setStrokeColor(color_linea);
        c.line(margen_x, y_pos_img, width - margen_x, y_pos_img);
        y_pos_img -= 30
        img_width = 3 * inch;
        img_height = 3 * inch
        positions = {'imagen_ingreso1': {'x': margen_x, 'y': y_pos_img - img_height, 'label': 'Estado de Ingreso 1'},
                     'imagen_ingreso2': {'x': margen_x + 3.5 * inch, 'y': y_pos_img - img_height,
                                         'label': 'Estado de Ingreso 2'},
                     'imagen_final1': {'x': margen_x, 'y': y_pos_img - 3.5 * inch - img_height,
                                       'label': 'Estado Final 1'},
                     'imagen_final2': {'x': margen_x + 3.5 * inch, 'y': y_pos_img - 3.5 * inch - img_height,
                                       'label': 'Estado Final 2'}}
        for key, pos in positions.items():
            if data[key]:
                image_path = os.path.join(current_app.config['UPLOAD_FOLDER'], data[key])
                if os.path.exists(image_path):
                    c.setFont("Helvetica-Bold", 12);
                    c.drawString(pos['x'], pos['y'] + img_height + 10, pos['label'])
                    c.drawImage(image_path, pos['x'], pos['y'], width=img_width, height=img_height,
                                preserveAspectRatio=True, anchor='n')
    c.save()
    buffer.seek(0)

    response = make_response(buffer.getvalue())
    response.headers['Content-Type'] = 'application/pdf'
    response.headers['Content-Disposition'] = f'attachment; filename={data["numero_presupuesto"]}.pdf'
    return response