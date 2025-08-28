import os
from flask import (Blueprint, render_template, request, redirect, url_for, flash, current_app, make_response, jsonify)
from datetime import datetime
from ..db import get_db
from .utils import save_image
from .auth import login_required
from .caja import check_caja_abierta
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.platypus import Paragraph, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet
import io

bp = Blueprint('ordenes', __name__, url_prefix='/ordenes')


@bp.route('/')
@login_required
def listar():
    db = get_db()
    query_term = request.args.get('q', '').strip()
    filter_estado = request.args.get('estado', '').strip()
    base_query = """
        SELECT o.*, c.telefono as cliente_telefono 
        FROM ordenes o LEFT JOIN clientes c ON o.cliente_id = c.id
    """
    params = []
    conditions = []
    if query_term:
        conditions.append('(o.numero_orden LIKE ? OR o.cliente LIKE ? OR o.numero_serie LIKE ?)')
        search_pattern = f'%{query_term}%'
        params.extend([search_pattern, search_pattern, search_pattern])
    if filter_estado:
        conditions.append('o.estado = ?')
        params.append(filter_estado)
    if conditions:
        base_query += ' WHERE ' + ' AND '.join(conditions)
    base_query += ' ORDER BY o.id DESC'
    ordenes = db.execute(base_query, params).fetchall()
    estados_disponibles = ["Ingresado", "En proceso", "Esperando repuesto", "Reparado", "Sin reparacion", "Entregado"]
    return render_template('ordenes/index.html',
                           ordenes=ordenes,
                           search_query=query_term,
                           estados=estados_disponibles,
                           estado_actual=filter_estado)


@bp.route('/nueva', methods=('GET', 'POST'))
@login_required
def nueva():
    db = get_db()
    if request.method == 'POST':
        cliente_nombre = request.form['cliente']
        cliente_id = request.form.get('cliente_id')
        apellido = cliente_nombre.split(' ')[-1]
        apellido_sanitizado = ''.join(filter(str.isalnum, apellido)).upper()[:10]
        fecha_str = datetime.now().strftime("%Y%m%d")
        nro_orden = f"ORD-{apellido_sanitizado}-{fecha_str}"
        total = float(request.form.get('total') or 0.0)

        monto_abonado = 0.0
        estado_pago = "Debe" if total > 0 else "N/A"

        cursor = db.cursor()
        cursor.execute(
            """INSERT INTO ordenes (numero_orden, cliente, contacto, tipo_equipo, marca, modelo, numero_serie, observaciones_accesorios, 
            falla_declarada, tecnico_asignado, total, monto_abonado, estado, fecha_ingreso, reparacion_efectuada, repuestos_utilizados, estado_pago, cliente_id) 
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (nro_orden, cliente_nombre, request.form['contacto'], request.form['tipo_equipo'], request.form['marca'],
             request.form['modelo'], request.form['numero_serie'], request.form['observaciones_accesorios'],
             request.form['falla_declarada'], request.form['tecnico_asignado'], total,
             monto_abonado, request.form['estado'],
             datetime.now().strftime('%Y-%m-%d %H:%M'), "", "", estado_pago, cliente_id)
        )
        db.commit()
        new_id = cursor.lastrowid
        db.execute(
            "INSERT INTO movimientos (orden_id, fecha, descripcion) VALUES (?, ?, ?)",
            (new_id, datetime.now().strftime('%d/%m/%Y %H:%M'), "Equipo ingresado al sistema.")
        )
        db.commit()
        paths = {}
        for key in ['imagen_ingreso1', 'imagen_ingreso2']:
            if key in request.files:
                path = save_image(request.files[key], 'ordenes', 'ing', new_id)
                if path: paths[key] = path
        if paths:
            update_query = "UPDATE ordenes SET " + ", ".join([f"{k} = ?" for k in paths.keys()]) + " WHERE id = ?"
            cursor.execute(update_query, list(paths.values()) + [new_id])
            db.commit()
        flash(f'Orden {nro_orden} creada con éxito!', 'success')
        return redirect(url_for('ordenes.editar', id=new_id))

    clientes = db.execute('SELECT * FROM clientes ORDER BY nombre').fetchall()
    repuestos_disponibles = db.execute(
        "SELECT id, nombre, codigo, (SELECT COUNT(id) FROM repuestos_items WHERE repuesto_id = repuestos.id AND estado = 'disponible') as stock FROM repuestos WHERE stock > 0 ORDER BY nombre").fetchall()
    return render_template('ordenes/form.html', titulo="Nueva Orden de Servicio", orden=None, movimientos=[], saldo=0.0,
                           clientes=clientes, repuestos_usados=[], repuestos_disponibles=repuestos_disponibles)


@bp.route('/<int:id>/editar', methods=('GET', 'POST'))
@login_required
def editar(id):
    db = get_db()
    if request.method == 'POST':
        total = float(request.form.get('total') or 0.0)

        orden_actual = db.execute('SELECT monto_abonado, estado_pago FROM ordenes WHERE id = ?', (id,)).fetchone()
        monto_abonado_actual = orden_actual['monto_abonado'] or 0.0
        estado_pago_actual = orden_actual['estado_pago']

        saldo_pendiente = total - monto_abonado_actual

        if estado_pago_actual != 'En Cuenta Corriente':
            estado_pago = "Pagado" if saldo_pendiente <= 0 else "Debe"
        else:
            estado_pago = "En Cuenta Corriente"

        repuestos_items_ids = request.form.getlist('repuestos_usados[]')
        repuestos_usados_texto = []
        if repuestos_items_ids:
            placeholders = ', '.join('?' for _ in repuestos_items_ids)
            items = db.execute(
                f"""SELECT r.nombre, r.marca, ri.numero_serie 
                   FROM repuestos_items ri JOIN repuestos r ON ri.repuesto_id = r.id
                   WHERE ri.id IN ({placeholders})""",
                repuestos_items_ids
            ).fetchall()
            for item in items:
                repuestos_usados_texto.append(f"{item['nombre']} {item['marca']} (S/N: {item['numero_serie']})")

        db.execute(
            """UPDATE ordenes SET cliente=?, contacto=?, tipo_equipo=?, marca=?, modelo=?, numero_serie=?, 
            observaciones_accesorios=?, falla_declarada=?, reparacion_efectuada=?, repuestos_utilizados=?, 
            tecnico_asignado=?, total=?, estado_pago=?, estado=?, cliente_id=? WHERE id=?""",
            (request.form['cliente'], request.form['contacto'], request.form['tipo_equipo'], request.form['marca'],
             request.form['modelo'], request.form['numero_serie'], request.form['observaciones_accesorios'],
             request.form['falla_declarada'], request.form['reparacion_efectuada'],
             '\n'.join(repuestos_usados_texto), request.form['tecnico_asignado'],
             total, estado_pago, request.form['estado'], request.form.get('cliente_id'), id)
        )

        db.execute("UPDATE repuestos_items SET estado = 'disponible', orden_id_uso = NULL WHERE orden_id_uso = ?",
                   (id,))
        db.execute("DELETE FROM orden_repuestos WHERE orden_id = ?", (id,))
        if repuestos_items_ids:
            for item_id in repuestos_items_ids:
                db.execute("UPDATE repuestos_items SET estado = 'usado', orden_id_uso = ? WHERE id = ?", (id, item_id))
                db.execute("INSERT INTO orden_repuestos (orden_id, repuesto_item_id) VALUES (?, ?)", (id, item_id))

        paths = {}
        for key in ['imagen_ingreso1', 'imagen_ingreso2', 'imagen_final1', 'imagen_final2']:
            if key in request.files:
                prefix = 'ing' if 'ingreso' in key else 'fin'
                path = save_image(request.files[key], 'ordenes', prefix, id)
                if path: paths[key] = path
        if paths:
            update_query = "UPDATE ordenes SET " + ", ".join([f"{k} = ?" for k in paths.keys()]) + " WHERE id = ?"
            db.execute(update_query, list(paths.values()) + [id])

        nuevo_movimiento = request.form.get('nuevo_movimiento', '').strip()
        if nuevo_movimiento:
            monto_presupuesto = request.form.get('monto_presupuesto')
            monto_a_guardar = float(monto_presupuesto) if monto_presupuesto else None
            db.execute(
                "INSERT INTO movimientos (orden_id, fecha, descripcion, monto_presupuestado) VALUES (?, ?, ?, ?)",
                (id, datetime.now().strftime('%d/%m/%Y %H:%M'), nuevo_movimiento, monto_a_guardar)
            )
        db.commit()
        flash('¡Orden actualizada correctamente!', 'info')
        return redirect(url_for('ordenes.editar', id=id))

    orden = db.execute('SELECT * FROM ordenes WHERE id = ?', (id,)).fetchone()
    if orden is None:
        flash('Orden no encontrada.', 'danger')
        return redirect(url_for('ordenes.listar'))

    movimientos = db.execute('SELECT * FROM movimientos WHERE orden_id = ? ORDER BY id DESC', (id,)).fetchall()
    clientes = db.execute('SELECT * FROM clientes ORDER BY nombre').fetchall()
    repuestos_usados = db.execute("""
        SELECT ri.id, r.nombre, r.marca, ri.numero_serie 
        FROM repuestos_items ri JOIN repuestos r ON ri.repuesto_id = r.id
        WHERE ri.orden_id_uso = ?
    """, (id,)).fetchall()

    repuestos_disponibles = db.execute(
        "SELECT id, nombre, codigo, (SELECT COUNT(id) FROM repuestos_items WHERE repuesto_id = repuestos.id AND estado = 'disponible') as stock FROM repuestos WHERE stock > 0 ORDER BY nombre").fetchall()

    total = orden['total'] if orden['total'] else 0
    abonado = orden['monto_abonado'] if orden['monto_abonado'] else 0
    saldo = total - abonado
    return render_template('ordenes/form.html', titulo=f"Editar Orden {orden['numero_orden']}", orden=orden,
                           movimientos=movimientos, saldo=saldo, clientes=clientes,
                           repuestos_disponibles=repuestos_disponibles, repuestos_usados=repuestos_usados)


@bp.route('/<int:id>/registrar-pago', methods=('POST',))
@login_required
def registrar_pago(id):
    from .caja import check_caja_abierta
    caja_abierta = check_caja_abierta()
    if not caja_abierta:
        flash('Debe abrir la caja para registrar un pago.', 'danger')
        return redirect(url_for('ordenes.editar', id=id))

    db = get_db()
    orden = db.execute('SELECT * FROM ordenes WHERE id = ?', (id,)).fetchone()

    monto = float(request.form.get('monto', 0.0))
    medio_pago = request.form['medio_pago']

    if monto <= 0:
        flash('El monto del pago debe ser mayor a cero.', 'warning')
        return redirect(url_for('ordenes.editar', id=id))

    comprobante_path = None
    if 'comprobante_img' in request.files:
        comprobante_path = save_image(request.files['comprobante_img'], 'comprobantes', 'comp', id)

    descripcion = f"Pago de Orden N° {orden['numero_orden']}"
    db.execute(
        """INSERT INTO caja_movimientos 
           (sesion_id, orden_id, cliente_id, fecha, tipo, descripcion, monto, medio_pago, comprobante_img) 
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (caja_abierta['id'], id, orden['cliente_id'], datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
         'Ingreso Orden', descripcion, monto, medio_pago, comprobante_path)
    )

    nuevo_abono = (orden['monto_abonado'] or 0.0) + monto
    saldo = (orden['total'] or 0.0) - nuevo_abono

    nuevo_estado_pago = "Debe"
    if saldo <= 0:
        nuevo_estado_pago = "Pagado"
    if request.form.get('en_cuenta_corriente') and saldo > 0:
        nuevo_estado_pago = "En Cuenta Corriente"

    db.execute(
        "UPDATE ordenes SET monto_abonado = ?, estado_pago = ? WHERE id = ?",
        (nuevo_abono, nuevo_estado_pago, id)
    )

    db.commit()
    flash('Pago registrado con éxito.', 'success')
    return redirect(url_for('ordenes.editar', id=id))


@bp.route('/<int:id>/eliminar', methods=('POST',))
@login_required
def eliminar(id):
    db = get_db()
    db.execute("UPDATE repuestos_items SET estado = 'disponible', orden_id_uso = NULL WHERE orden_id_uso = ?", (id,))
    db.execute('DELETE FROM ordenes WHERE id = ?', (id,))
    db.commit()
    flash('Orden eliminada correctamente.', 'warning')
    return redirect(url_for('ordenes.listar'))


@bp.route('/<int:id>/pdf/<tipo>')
@login_required
def generar_pdf(id, tipo):
    db = get_db()
    data = db.execute('SELECT * FROM ordenes WHERE id = ?', (id,)).fetchone()
    if not data:
        flash('Orden no encontrada.', 'danger')
        return redirect(url_for('ordenes.listar'))

    config_rows = db.execute("SELECT clave, valor FROM configuracion").fetchall()
    config = {row['clave']: row['valor'] for row in config_rows}

    repuestos_usados = db.execute("""
        SELECT r.nombre, r.marca, ri.numero_serie 
        FROM repuestos_items ri JOIN repuestos r ON ri.repuesto_id = r.id
        WHERE ri.orden_id_uso = ? ORDER BY r.nombre
    """, (id,)).fetchall()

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
    c.drawRightString(width - margen_x, margen_y_sup, config.get('empresa_nombre', 'Informe Técnico'))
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

    if tipo == 'ingreso':
        titulo_pdf = "Comprobante de Ingreso"
    else:
        titulo_pdf = "Informe Técnico Final"

    c.setFont("Helvetica-Bold", 14)
    c.setFillColor(color_titulo)
    c.drawString(margen_x, y_pos, titulo_pdf)
    c.setFont("Helvetica", 10)
    c.drawRightString(width - margen_x, y_pos, f"N° de Orden: {data['numero_orden']}")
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
        c.drawString(margen_x, y_pos, titulo)
        y_pos -= 5;
        c.setStrokeColor(color_linea)
        c.line(margen_x, y_pos, margen_x + 200, y_pos)
        y_pos -= 15
        h = draw_wrapped_text(contenido, margen_x, y_pos, width - (2 * margen_x), styleN)
        y_pos -= (h + 20)

    datos_cliente = [["Cliente:", data['cliente'], "Contacto:", data['contacto']],
                     ["Tipo Equipo:", data['tipo_equipo'], "Marca:", data['marca']],
                     ["Modelo:", data['modelo'], "N° Serie:", data['numero_serie']]]

    # --- ¡CORRECCIÓN DEFINITIVA! ---
    cliente_table = Table(datos_cliente, colWidths=[80, 180, 80, 120])

    cliente_table.setStyle(TableStyle(
        [('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'), ('FONTNAME', (2, 0), (2, -1), 'Helvetica-Bold'),
         ('ALIGN', (0, 0), (-1, -1), 'LEFT'), ('BOTTOMPADDING', (0, 0), (-1, -1), 6)]))
    tw, th = cliente_table.wrapOn(c, width, height)
    cliente_table.drawOn(c, margen_x, y_pos - th)
    y_pos -= (th + 20)

    dibujar_seccion_texto("FALLA DECLARADA POR EL CLIENTE", data['falla_declarada'])
    dibujar_seccion_texto("OBSERVACIONES Y ACCESORIOS INCLUIDOS", data['observaciones_accesorios'])

    if tipo == 'final':
        dibujar_seccion_texto("REPARACIÓN EFECTUADA", data['reparacion_efectuada'])

        if repuestos_usados:
            y_pos -= 10
            c.setFont("Helvetica-Bold", 12);
            c.setFillColor(color_titulo)
            c.drawString(margen_x, y_pos, "REPUESTOS UTILIZADOS")
            y_pos -= 25
            header = [["Nombre", "Marca", "Número de Serie"]]
            data_rows = [[r['nombre'], r['marca'], r['numero_serie']] for r in repuestos_usados]
            repuestos_table_data = header + data_rows
            repuestos_table = Table(repuestos_table_data, colWidths=[2.5 * inch, 2.5 * inch, 2 * inch])
            repuestos_table.setStyle(TableStyle([('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#343a40")),
                                                 ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                                                 ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                                                 ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                                                 ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                                                 ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                                                 ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor("#f8f9fa")),
                                                 ('GRID', (0, 0), (-1, -1), 1, color_linea)]))
            tw, th = repuestos_table.wrapOn(c, width, height)
            if y_pos < th + 80: c.showPage(); y_pos = margen_y_sup
            repuestos_table.drawOn(c, margen_x, y_pos - th)
            y_pos -= (th + 20)

        c.setStrokeColor(color_linea)
        c.line(margen_x, y_pos, width - margen_x, y_pos);
        y_pos -= 25
        c.setFont("Helvetica-Bold", 14);
        c.setFillColor(color_titulo)
        c.drawString(margen_x, y_pos, "MONTO TOTAL:")
        total = data['total'] if data['total'] else 0.0
        total_str = f"$ {total:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
        c.drawRightString(width - margen_x, y_pos, total_str)
        y_pos -= 20

    c.drawString(margen_x + 50, 100, "____________________________");
    c.drawString(width - margen_x - 170, 100, "______________________")
    c.setFont("Helvetica-Bold", 10)
    c.drawCentredString(margen_x + 150, 85, "Firma Cliente")
    c.drawCentredString(width - margen_x - 70, 85, "Aclaración / DNI")

    image_keys = ['imagen_ingreso1', 'imagen_ingreso2']
    if tipo == 'final':
        image_keys.extend(['imagen_final1', 'imagen_final2'])
    image_paths = [data[key] for key in image_keys if data[key]]
    if image_paths:
        c.showPage()
        c.setFont("Helvetica-Bold", 18);
        c.setFillColor(color_titulo)
        c.drawRightString(width - margen_x, height - 60, "Anexo Fotográfico")
        y_pos_img = height - 60 - 45
        c.setStrokeColor(color_linea)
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
    response.headers['Content-Disposition'] = f'attachment; filename={data["numero_orden"]}_{tipo}.pdf'
    return response


@bp.route('/consulta', methods=('GET', 'POST'), endpoint='consulta_publica')
def consulta_publica():
    orden = None;
    movimientos = [];
    saldo = 0;
    search_term = ''
    if request.method == 'POST':
        search_term = request.form.get('numero_orden', '').strip()
        if search_term:
            db = get_db()
            orden = db.execute('SELECT * FROM ordenes WHERE numero_orden = ?', (search_term,)).fetchone()
            if orden:
                movimientos = db.execute('SELECT * FROM movimientos WHERE orden_id = ? ORDER BY id ASC',
                                         (orden['id'],)).fetchall()
                total = orden['total'] if orden['total'] else 0
                abonado = orden['monto_abonado'] if orden['monto_abonado'] else 0
                saldo = total - abonado
            else:
                flash('No se encontró ninguna orden con ese número.', 'warning')
    return render_template('ordenes/consulta.html', orden=orden, movimientos=movimientos, saldo=saldo,
                           search_term=search_term, now=datetime.utcnow())


@bp.route('/movimiento/<int:movimiento_id>/aceptar', methods=('POST',))
def aceptar_presupuesto(movimiento_id):
    db = get_db()
    movimiento = db.execute('SELECT * FROM movimientos WHERE id = ?', (movimiento_id,)).fetchone()
    if movimiento and movimiento['monto_presupuestado'] is not None and not movimiento['aceptado_cliente']:
        orden_id = movimiento['orden_id']
        monto_aceptado = movimiento['monto_presupuestado']
        db.execute('UPDATE movimientos SET aceptado_cliente = 1, fecha_aceptacion = ? WHERE id = ?',
                   (datetime.now().strftime('%d/%m/%Y %H:%M'), movimiento_id))
        db.execute('UPDATE ordenes SET total = ?, estado = ? WHERE id = ?', (monto_aceptado, "En proceso", orden_id))
        db.execute("INSERT INTO movimientos (orden_id, fecha, descripcion) VALUES (?, ?, ?)",
                   (orden_id, datetime.now().strftime('%d/%m/%Y %H:%M'),
                    f"Cliente ACEPTÓ el presupuesto de ${monto_aceptado:.2f}."))
        db.commit()
        flash('¡Presupuesto aceptado con éxito! La orden ha sido actualizada.', 'success')
        orden = db.execute('SELECT numero_orden FROM ordenes WHERE id = ?', (orden_id,)).fetchone()
        return f'''<form id="redirectForm" action="{url_for('ordenes.consulta_publica')}" method="post"><input type="hidden" name="numero_orden" value="{orden['numero_orden']}"></form><script>document.getElementById("redirectForm").submit();</script>'''
    flash('No se pudo procesar la aceptación.', 'danger')
    return redirect(url_for('ordenes.consulta_publica'))


@bp.route('/repuestos-disponibles')
@login_required
def repuestos_disponibles_json():
    db = get_db()
    repuestos = db.execute(
        """SELECT id, nombre, codigo, 
           (SELECT COUNT(id) FROM repuestos_items WHERE repuesto_id = repuestos.id AND estado = 'disponible') as stock 
           FROM repuestos WHERE stock > 0 ORDER BY nombre"""
    ).fetchall()
    return jsonify([dict(row) for row in repuestos])