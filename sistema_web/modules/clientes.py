from flask import (Blueprint, render_template, request, redirect, url_for, flash, jsonify)
from ..db import get_db
from .auth import login_required
from datetime import datetime
import sqlite3

bp = Blueprint('clientes', __name__, url_prefix='/clientes')


@bp.route('/')
@login_required
def listar():
    db = get_db()
    clientes = db.execute('SELECT * FROM clientes ORDER BY nombre').fetchall()
    return render_template('clientes/index.html', clientes=clientes)


@bp.route('/<int:id>')
@login_required
def ver(id):
    from .caja import check_caja_abierta  # Importación local para evitar ciclo
    db = get_db()
    cliente = db.execute('SELECT * FROM clientes WHERE id = ?', (id,)).fetchone()
    if not cliente:
        flash('Cliente no encontrado.', 'danger')
        return redirect(url_for('clientes.listar'))

    movimientos_cc = db.execute("""
        SELECT o.fecha_ingreso as fecha, 'Deuda por Orden N° ' || o.numero_orden as descripcion, o.total as debe, 0 as haber
        FROM ordenes o WHERE o.cliente_id = ? AND o.estado_pago = 'En Cuenta Corriente'
        UNION ALL
        SELECT cm.fecha, cm.descripcion, 0 as debe, cm.monto as haber
        FROM caja_movimientos cm WHERE cm.cliente_id = ? AND cm.tipo = 'Pago C/C'
        ORDER BY fecha ASC
    """, (id, id)).fetchall()

    saldo = sum(m['debe'] or 0 for m in movimientos_cc) - sum(m['haber'] or 0 for m in movimientos_cc)

    return render_template('clientes/detalle.html', cliente=cliente, movimientos=movimientos_cc, saldo=saldo)


@bp.route('/<int:id>/pagar-cc', methods=('POST',))
@login_required
def pagar_cc(id):
    from .caja import check_caja_abierta
    caja_abierta = check_caja_abierta()
    if not caja_abierta:
        flash('Debe abrir la caja para registrar un pago a cuenta corriente.', 'danger')
        return redirect(url_for('clientes.ver', id=id))

    monto = float(request.form.get('monto', 0.0))
    medio_pago = request.form['medio_pago']
    if monto <= 0:
        flash('El monto debe ser mayor a cero.', 'warning')
        return redirect(url_for('clientes.ver', id=id))

    db = get_db()
    cliente_nombre = db.execute('SELECT nombre FROM clientes WHERE id = ?', (id,)).fetchone()['nombre']

    db.execute(
        "INSERT INTO caja_movimientos (sesion_id, cliente_id, fecha, tipo, descripcion, monto, medio_pago) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (caja_abierta['id'], id, datetime.now().strftime('%Y-%m-%d %H:%M:%S'), 'Pago C/C',
         f'Pago a C/C de {cliente_nombre}', monto, medio_pago)
    )
    db.commit()
    flash('Pago a cuenta corriente registrado con éxito.', 'success')
    return redirect(url_for('clientes.ver', id=id))


@bp.route('/nuevo', methods=('POST',))
@login_required
def nuevo():
    nombre = request.form['nombre']
    telefono = request.form['telefono']
    localidad = request.form['localidad']
    direccion = request.form['direccion']

    if not nombre or not nombre.strip():
        flash('El nombre del cliente es obligatorio.', 'danger')
        return redirect(url_for('clientes.listar'))

    db = get_db()
    try:
        db.execute(
            'INSERT INTO clientes (nombre, telefono, localidad, direccion) VALUES (?, ?, ?, ?)',
            (nombre.strip(), telefono, localidad, direccion)
        )
        db.commit()
        flash('Cliente añadido con éxito.', 'success')
    except db.IntegrityError:
        flash(f'Error: El cliente "{nombre}" ya existe.', 'danger')
    return redirect(url_for('clientes.listar'))


@bp.route('/<int:id>/editar', methods=('POST',))
@login_required
def editar(id):
    nombre = request.form['nombre']
    telefono = request.form['telefono']
    localidad = request.form['localidad']
    direccion = request.form['direccion']
    if not nombre:
        flash('El nombre no puede estar vacío.', 'danger')
        return redirect(url_for('clientes.listar'))

    db = get_db()
    db.execute(
        'UPDATE clientes SET nombre = ?, telefono = ?, localidad = ?, direccion = ? WHERE id = ?',
        (nombre, telefono, localidad, direccion, id)
    )
    db.commit()
    flash('Cliente actualizado.', 'info')
    return redirect(url_for('clientes.listar'))


@bp.route('/<int:id>/eliminar', methods=('POST',))
@login_required
def eliminar(id):
    db = get_db()
    db.execute('UPDATE ordenes SET cliente_id = NULL WHERE cliente_id = ?', (id,))
    db.execute('UPDATE presupuestos SET cliente_id = NULL WHERE cliente_id = ?', (id,))
    db.execute('DELETE FROM clientes WHERE id = ?', (id,))
    db.commit()
    flash('Cliente eliminado.', 'warning')
    return redirect(url_for('clientes.listar'))


@bp.route('/json')
@login_required
def json_data():
    db = get_db()
    clientes = db.execute('SELECT * FROM clientes ORDER BY nombre').fetchall()
    return jsonify([dict(row) for row in clientes])


@bp.route('/<int:id>/json')
@login_required
def json_single(id):
    db = get_db()
    cliente = db.execute('SELECT * FROM clientes WHERE id = ?', (id,)).fetchone()
    return jsonify(dict(cliente) if cliente else None)