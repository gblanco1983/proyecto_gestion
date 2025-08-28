import os
from flask import (Blueprint, render_template, request, redirect, url_for, flash, make_response, current_app)
from ..db import get_db
from datetime import datetime
from .auth import login_required
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.platypus import Table, TableStyle
import io

bp = Blueprint('camaras', __name__, url_prefix='/instalaciones')


@bp.route('/')
@login_required
def listar():
    db = get_db()
    search_term = request.args.get('q', '').strip()

    query = """
        SELECT i.id, i.direccion_instalacion, i.fecha_instalacion, c.nombre as cliente_nombre, c.telefono as cliente_telefono
        FROM cctv_instalaciones i JOIN clientes c ON i.cliente_id = c.id
    """
    params = []

    if search_term:
        query += """
            WHERE c.nombre LIKE ? OR i.id IN (
                SELECT instalacion_id FROM cctv_camaras WHERE numero_serie LIKE ?
            )
        """
        search_pattern = f'%{search_term}%'
        params.extend([search_pattern, search_pattern])

    query += " ORDER BY i.id DESC"

    instalaciones = db.execute(query, params).fetchall()
    return render_template('camaras/index.html', instalaciones=instalaciones, search_query=search_term)


@bp.route('/nueva', methods=('GET', 'POST'))
@login_required
def nueva():
    db = get_db()
    if request.method == 'POST':
        cursor = db.cursor()
        cursor.execute(
            """INSERT INTO cctv_instalaciones (cliente_id, direccion_instalacion, lugar_instalacion, fecha_instalacion, dvr_marca, dvr_modelo, dvr_usuario, dvr_password)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (request.form['cliente_id'], request.form['direccion_instalacion'], request.form.get('lugar_instalacion'),
             request.form['fecha_instalacion'], request.form.get('dvr_marca'), request.form.get('dvr_modelo'),
             request.form.get('dvr_usuario'), request.form.get('dvr_password'))
        )
        db.commit()
        instalacion_id = cursor.lastrowid

        marcas = request.form.getlist('camera_marca[]')
        modelos = request.form.getlist('camera_modelo[]')
        series = request.form.getlist('camera_serie[]')
        passwords = request.form.getlist('camera_password[]')

        for i in range(len(marcas)):
            if marcas[i] or modelos[i] or series[i]:
                db.execute(
                    'INSERT INTO cctv_camaras (instalacion_id, marca, modelo, numero_serie, password) VALUES (?, ?, ?, ?, ?)',
                    (instalacion_id, marcas[i], modelos[i], series[i], passwords[i])
                )
        db.commit()
        flash('Instalación de CCTV registrada con éxito.', 'success')
        return redirect(url_for('camaras.listar'))

    clientes = db.execute('SELECT * FROM clientes ORDER BY nombre').fetchall()
    fecha_hoy = datetime.now().strftime('%Y-%m-%d')
    return render_template('camaras/form.html', titulo="Nueva Instalación de CCTV", clientes=clientes,
                           fecha_hoy=fecha_hoy, instalacion=None, camaras_instaladas=[])


@bp.route('/<int:id>')
@login_required
def ver(id):
    db = get_db()
    instalacion = db.execute(
        'SELECT i.*, c.nombre as cliente_nombre, c.telefono as cliente_telefono, c.localidad as cliente_localidad, c.direccion as cliente_direccion FROM cctv_instalaciones i JOIN clientes c ON i.cliente_id = c.id WHERE i.id = ?',
        (id,)
    ).fetchone()

    if not instalacion:
        flash('Instalación no encontrada.', 'danger')
        return redirect(url_for('camaras.listar'))

    camaras = db.execute('SELECT * FROM cctv_camaras WHERE instalacion_id = ? ORDER BY id', (id,)).fetchall()
    return render_template('camaras/detalle.html', instalacion=instalacion, camaras=camaras)


@bp.route('/<int:id>/editar', methods=('GET', 'POST'))
@login_required
def editar(id):
    db = get_db()

    if request.method == 'POST':
        db.execute(
            """UPDATE cctv_instalaciones SET cliente_id=?, direccion_instalacion=?, lugar_instalacion=?, fecha_instalacion=?, 
               dvr_marca=?, dvr_modelo=?, dvr_usuario=?, dvr_password=? WHERE id=?""",
            (request.form['cliente_id'], request.form['direccion_instalacion'], request.form.get('lugar_instalacion'),
             request.form['fecha_instalacion'], request.form.get('dvr_marca'), request.form.get('dvr_modelo'),
             request.form.get('dvr_usuario'), request.form.get('dvr_password'), id)
        )

        db.execute('DELETE FROM cctv_camaras WHERE instalacion_id = ?', (id,))

        marcas = request.form.getlist('camera_marca[]')
        modelos = request.form.getlist('camera_modelo[]')
        series = request.form.getlist('camera_serie[]')
        passwords = request.form.getlist('camera_password[]')

        for i in range(len(marcas)):
            if marcas[i] or modelos[i] or series[i]:
                db.execute(
                    'INSERT INTO cctv_camaras (instalacion_id, marca, modelo, numero_serie, password) VALUES (?, ?, ?, ?, ?)',
                    (id, marcas[i], modelos[i], series[i], passwords[i])
                )

        db.commit()
        flash('Instalación actualizada con éxito.', 'success')
        return redirect(url_for('camaras.ver', id=id))

    instalacion = db.execute('SELECT * FROM cctv_instalaciones WHERE id = ?', (id,)).fetchone()
    if not instalacion:
        flash('Instalación no encontrada.', 'danger')
        return redirect(url_for('camaras.listar'))

    clientes = db.execute('SELECT * FROM clientes ORDER BY nombre').fetchall()
    camaras_instaladas = db.execute('SELECT * FROM cctv_camaras WHERE instalacion_id = ? ORDER BY id', (id,)).fetchall()

    return render_template('camaras/form.html', titulo="Editar Instalación de CCTV", clientes=clientes,
                           instalacion=instalacion, camaras_instaladas=camaras_instaladas)


@bp.route('/<int:id>/eliminar', methods=('POST',))
@login_required
def eliminar(id):
    db = get_db()
    db.execute('DELETE FROM cctv_instalaciones WHERE id = ?', (id,))
    db.commit()
    flash('Instalación eliminada correctamente (incluyendo todas sus cámaras).', 'warning')
    return redirect(url_for('camaras.listar'))


@bp.route('/<int:id>/pdf')
@login_required
def generar_pdf(id):
    db = get_db()
    instalacion = db.execute(
        'SELECT i.*, c.nombre as cliente_nombre, c.telefono as cliente_telefono, c.direccion as cliente_direccion FROM cctv_instalaciones i JOIN clientes c ON i.cliente_id = c.id WHERE i.id = ?',
        (id,)
    ).fetchone()

    if not instalacion:
        flash('Instalación no encontrada.', 'danger')
        return redirect(url_for('camaras.listar'))

    camaras = db.execute('SELECT * FROM cctv_camaras WHERE instalacion_id = ? ORDER BY id', (id,)).fetchall()

    buffer = io.BytesIO()
    c = canvas.Canvas(buffer, pagesize=letter)
    width, height = letter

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
    c.drawRightString(width - margen_x, margen_y_sup, "Ficha de Instalación CCTV")
    c.setFont("Helvetica", 10)
    c.setFillColor(color_texto)
    c.drawRightString(width - margen_x, margen_y_sup - 15, f"Fecha de Instalación: {instalacion['fecha_instalacion']}")

    y_pos = margen_y_sup - 45
    c.setStrokeColor(color_linea)
    c.line(margen_x, y_pos, width - margen_x, y_pos)
    y_pos -= 30

    def dibujar_seccion(titulo, data_dict):
        nonlocal y_pos
        c.setFont("Helvetica-Bold", 12);
        c.setFillColor(color_titulo)
        c.drawString(margen_x, y_pos, titulo);
        y_pos -= 20
        c.setFont("Helvetica", 10);
        c.setFillColor(color_texto)
        for label, value in data_dict.items():
            if y_pos < 80:
                c.showPage();
                y_pos = height - margen_y_sup
                c.setFont("Helvetica-Bold", 12);
                c.setFillColor(color_titulo)
                c.drawString(margen_x, y_pos, f"{titulo} (cont.)");
                y_pos -= 20
                c.setFont("Helvetica", 10);
                c.setFillColor(color_texto)
            c.drawString(margen_x + 10, y_pos, f"{label}:")
            c.drawString(margen_x + 150, y_pos, str(value or 'N/A'))
            y_pos -= 15
        y_pos -= 15

    datos_cliente = {"Nombre": instalacion['cliente_nombre'], "Teléfono": instalacion['cliente_telefono'],
                     "Dirección Cliente": instalacion['cliente_direccion']}
    dibujar_seccion("DATOS DEL CLIENTE", datos_cliente)

    datos_instalacion = {"Dirección de Instalación": instalacion['direccion_instalacion'],
                         "Lugar Específico": instalacion['lugar_instalacion']}
    dibujar_seccion("DATOS DE LA INSTALACIÓN", datos_instalacion)

    if instalacion['dvr_marca'] or instalacion['dvr_modelo'] or instalacion['dvr_usuario']:
        datos_dvr = {"Marca / Modelo": f"{instalacion['dvr_marca'] or ''} / {instalacion['dvr_modelo'] or ''}",
                     "Usuario": instalacion['dvr_usuario'], "Password": instalacion['dvr_password']}
        dibujar_seccion("DATOS DEL GRABADOR (DVR/NVR)", datos_dvr)

    if camaras:
        y_pos -= 10
        if y_pos < 150:
            c.showPage();
            y_pos = margen_y_sup
        c.setFont("Helvetica-Bold", 12)
        c.setFillColor(color_titulo)
        c.drawString(margen_x, y_pos, "CÁMARAS INSTALADAS")
        y_pos -= 25

        header = [["Marca", "Modelo", "Número de Serie", "Password"]]
        data_rows = [[c['marca'], c['modelo'], c['numero_serie'], c['password']] for c in camaras]
        table_data = header + data_rows

        cam_table = Table(table_data, colWidths=[1.5 * inch, 1.7 * inch, 2.3 * inch, 1.5 * inch])
        style = TableStyle([('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#343a40")),
                            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke), ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'), ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                            ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                            ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor("#f8f9fa")),
                            ('GRID', (0, 0), (-1, -1), 1, color_linea)])
        cam_table.setStyle(style)

        table_width, table_height = cam_table.wrapOn(c, width, height)
        if y_pos < table_height + 80:
            c.showPage();
            y_pos = height - 72
            c.setFont("Helvetica-Bold", 12);
            c.drawString(72, y_pos, "Cámaras (cont.)");
            y_pos -= 25

        cam_table.drawOn(c, margen_x, y_pos - table_height)

    c.save()
    buffer.seek(0)

    response = make_response(buffer.getvalue())
    response.headers['Content-Type'] = 'application/pdf'
    response.headers['Content-Disposition'] = f'attachment; filename=Instalacion_{instalacion["cliente_nombre"]}.pdf'
    return response
