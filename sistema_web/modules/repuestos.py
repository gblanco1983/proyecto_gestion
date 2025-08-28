from flask import (Blueprint, render_template, request, redirect, url_for, flash, jsonify)
from ..db import get_db
from .auth import login_required
from datetime import datetime
from sistema_web.modules.auth import login_required
import sqlite3

bp = Blueprint('repuestos', __name__, url_prefix='/repuestos')

@bp.route('/')
@login_required
def listar():
    db = get_db()
    repuestos = db.execute(
        """SELECT r.*, 
           (SELECT COUNT(ri.id) FROM repuestos_items ri WHERE ri.repuesto_id = r.id AND ri.estado = 'disponible') as stock_disponible 
           FROM repuestos r ORDER BY r.nombre"""
    ).fetchall()
    return render_template('repuestos/index.html', repuestos=repuestos)

@bp.route('/nuevo', methods=('GET', 'POST'))
@login_required
def nuevo():
    if request.method == 'POST':
        db = get_db()
        codigo = request.form['codigo']
        nombre = request.form['nombre']
        if not codigo or not nombre:
            flash('El código y el nombre son obligatorios.', 'danger')
            return render_template('repuestos/form.html', titulo="Añadir Nuevo Repuesto", repuesto=request.form)
        try:
            cursor = db.cursor()
            cursor.execute(
                """INSERT INTO repuestos (codigo, nombre, marca, modelo, proveedor, fecha_compra, garantia_dias)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (codigo, nombre, request.form['marca'], request.form['modelo'], request.form['proveedor'],
                 request.form['fecha_compra'], int(request.form.get('garantia_dias') or 0))
            )
            db.commit()
            repuesto_id = cursor.lastrowid
            series = request.form.getlist('numero_serie[]')
            series_validas = [s.strip() for s in series if s.strip()]
            if not series_validas:
                 flash('Debe ingresar al menos un número de serie.', 'danger')
                 db.execute('DELETE FROM repuestos WHERE id = ?', (repuesto_id,))
                 db.commit()
                 return render_template('repuestos/form.html', titulo="Añadir Nuevo Repuesto", repuesto=request.form)
            for serie in series_validas:
                db.execute(
                    'INSERT INTO repuestos_items (repuesto_id, numero_serie) VALUES (?, ?)',
                    (repuesto_id, serie)
                )
            stock_total = len(series_validas)
            db.execute('UPDATE repuestos SET stock_actual = ? WHERE id = ?', (stock_total, repuesto_id))
            db.commit()
            flash('Repuesto y su stock han sido añadidos con éxito.', 'success')
            return redirect(url_for('repuestos.listar'))
        except sqlite3.IntegrityError as e:
            db.rollback()
            if 'UNIQUE constraint failed: repuestos.codigo' in str(e):
                flash(f'Error: El código de repuesto "{codigo}" ya existe.', 'danger')
            elif 'UNIQUE constraint failed: repuestos_items.numero_serie' in str(e):
                 flash(f'Error: Uno de los números de serie ingresados ya existe.', 'danger')
            else:
                flash('Error de base de datos.', 'danger')
            return render_template('repuestos/form.html', titulo="Añadir Nuevo Repuesto", repuesto=request.form)
    fecha_hoy = datetime.now().strftime('%Y-%m-%d')
    return render_template('repuestos/form.html', titulo="Añadir Nuevo Repuesto", fecha_hoy=fecha_hoy)

@bp.route('/<int:id>')
@login_required
def ver(id):
    db = get_db()
    repuesto = db.execute('SELECT * FROM repuestos WHERE id = ?', (id,)).fetchone()
    if not repuesto:
        flash('Repuesto no encontrado.', 'danger')
        return redirect(url_for('repuestos.listar'))
    items = db.execute('SELECT * FROM repuestos_items WHERE repuesto_id = ? ORDER BY numero_serie', (id,)).fetchall()
    return render_template('repuestos/detalle.html', repuesto=repuesto, items=items)

@bp.route('/<int:id>/editar', methods=('GET', 'POST'))
@login_required
def editar(id):
    db = get_db()
    repuesto = db.execute('SELECT * FROM repuestos WHERE id = ?', (id,)).fetchone()
    if not repuesto:
        flash('Repuesto no encontrado.', 'danger')
        return redirect(url_for('repuestos.listar'))
    if request.method == 'POST':
        codigo = request.form['codigo']
        nombre = request.form['nombre']
        if not codigo or not nombre:
            flash('El código y el nombre son obligatorios.', 'danger')
            return render_template('repuestos/form.html', titulo="Editar Repuesto", repuesto=request.form)
        try:
            db.execute(
                """UPDATE repuestos SET codigo=?, nombre=?, marca=?, modelo=?, proveedor=?, fecha_compra=?, garantia_dias=?
                   WHERE id = ?""",
                (codigo, nombre, request.form['marca'], request.form['modelo'], request.form['proveedor'],
                 request.form['fecha_compra'], int(request.form.get('garantia_dias') or 0), id)
            )
            db.commit()
            flash('Repuesto actualizado con éxito.', 'success')
            return redirect(url_for('repuestos.listar'))
        except sqlite3.IntegrityError:
            db.rollback()
            flash(f'Error: El código "{codigo}" ya existe para otro item.', 'danger')
            form_data = dict(request.form)
            form_data['id'] = id
            return render_template('repuestos/form.html', titulo="Editar Repuesto", repuesto=form_data)
    return render_template('repuestos/form.html', titulo="Editar Repuesto", repuesto=repuesto)

@bp.route('/<int:id>/eliminar', methods=('POST',))
@login_required
def eliminar(id):
    db = get_db()
    en_uso = db.execute("SELECT COUNT(id) FROM repuestos_items WHERE repuesto_id = ? AND estado = 'usado'", (id,)).fetchone()[0]
    if en_uso > 0:
        flash('No se puede eliminar. Este tipo de repuesto tiene unidades asignadas a órdenes.', 'danger')
        return redirect(url_for('repuestos.listar'))
    db.execute('DELETE FROM repuestos WHERE id = ?', (id,))
    db.commit()
    flash('Repuesto y todo su stock han sido eliminados.', 'warning')
    return redirect(url_for('repuestos.listar'))

@bp.route('/<int:id>/json/series-disponibles')
@login_required
def series_disponibles_json(id):
    db = get_db()
    items = db.execute('SELECT id, numero_serie FROM repuestos_items WHERE repuesto_id = ? AND estado = "disponible" ORDER BY numero_serie', (id,)).fetchall()
    return jsonify([dict(row) for row in items])

@bp.route('/garantia', methods=('GET', 'POST'))
@login_required
def garantia():
    resultado = None
    search_term = ''
    if request.method == 'POST':
        search_term = request.form.get('numero_serie', '').strip()
        if search_term:
            db = get_db()
            item = db.execute(
                """SELECT ri.numero_serie, r.nombre, r.fecha_compra, r.garantia_dias, ri.estado, ri.orden_id_uso
                   FROM repuestos_items ri JOIN repuestos r ON ri.repuesto_id = r.id
                   WHERE ri.numero_serie = ?""", (search_term,)
            ).fetchone()
            if item:
                resultado = dict(item)
                if item['fecha_compra'] and item['garantia_dias'] is not None:
                    try:
                        fecha_compra = datetime.strptime(item['fecha_compra'], '%Y-%m-%d')
                        fecha_vencimiento = fecha_compra + timedelta(days=item['garantia_dias'])
                        hoy = datetime.now()
                        resultado['fecha_vencimiento'] = fecha_vencimiento.strftime('%d/%m/%Y')
                        resultado['dias_restantes'] = (fecha_vencimiento - hoy).days
                        resultado['en_garantia'] = hoy <= fecha_vencimiento
                    except ValueError:
                        resultado['error_fecha'] = "Formato de fecha de compra inválido."
            else:
                flash('No se encontró ningún repuesto con ese número de serie.', 'warning')
    return render_template('repuestos/garantia.html', resultado=resultado, search_term=search_term)