from flask import (Blueprint, render_template, request, redirect, url_for, flash, g)
from ..db import get_db
from .auth import login_required
from datetime import datetime
import sqlite3

bp = Blueprint('caja', __name__, url_prefix='/caja')

def check_caja_abierta():
    if 'db' not in g: return None
    db = get_db()
    return db.execute("SELECT * FROM caja_sesiones WHERE estado = 'Abierta'").fetchone()

@bp.before_request
@login_required
def check_user_role():
    if g.user['cargo'] not in ['Administrador', 'Operador']:
        flash('No tiene permiso para acceder a este módulo.', 'danger')
        return redirect(url_for('index'))

@bp.route('/')
@login_required
def index():
    caja_abierta = check_caja_abierta()
    db = get_db()
    movimientos = []
    totales = {'ingresos': 0, 'egresos': 0, 'saldo': 0}
    if caja_abierta:
        movimientos = db.execute("SELECT * FROM caja_movimientos WHERE sesion_id = ? ORDER BY id DESC", (caja_abierta['id'],)).fetchall()
        ingresos_row = db.execute("SELECT SUM(monto) FROM caja_movimientos WHERE sesion_id = ? AND (tipo = 'Ingreso Orden' OR tipo = 'Pago C/C')", (caja_abierta['id'],)).fetchone()
        egresos_row = db.execute("SELECT SUM(monto) FROM caja_movimientos WHERE sesion_id = ? AND tipo = 'Egreso'", (caja_abierta['id'],)).fetchone()
        ingresos = ingresos_row[0] or 0.0
        egresos = egresos_row[0] or 0.0
        totales['ingresos'] = ingresos
        totales['egresos'] = egresos
        totales['saldo'] = caja_abierta['monto_inicial'] + ingresos - egresos
    return render_template('caja/index.html', caja_abierta=caja_abierta, movimientos=movimientos, totales=totales)

@bp.route('/abrir', methods=('POST',))
@login_required
def abrir_caja():
    if check_caja_abierta():
        flash('Ya hay una sesión de caja abierta.', 'warning')
        return redirect(url_for('caja.index'))
    monto_inicial = float(request.form.get('monto_inicial', 0.0))
    db = get_db()
    db.execute(
        "INSERT INTO caja_sesiones (usuario_id, usuario_nombre, fecha_apertura, monto_inicial, estado) VALUES (?, ?, ?, ?, ?)",
        (g.user['id'], g.user['nombre'], datetime.now().strftime('%Y-%m-%d %H:%M:%S'), monto_inicial, 'Abierta')
    )
    db.commit()
    flash('Caja abierta con éxito.', 'success')
    return redirect(url_for('caja.index'))

@bp.route('/cerrar', methods=('POST',))
@login_required
def cerrar_caja():
    caja_abierta = check_caja_abierta()
    if not caja_abierta:
        flash('No hay ninguna caja abierta para cerrar.', 'warning')
        return redirect(url_for('caja.index'))
    monto_real = float(request.form.get('monto_final_real', 0.0))
    db = get_db()
    ingresos = db.execute("SELECT SUM(monto) FROM caja_movimientos WHERE sesion_id = ? AND (tipo = 'Ingreso Orden' OR tipo = 'Pago C/C')", (caja_abierta['id'],)).fetchone()[0] or 0.0
    egresos = db.execute("SELECT SUM(monto) FROM caja_movimientos WHERE sesion_id = ? AND tipo = 'Egreso'", (caja_abierta['id'],)).fetchone()[0] or 0.0
    monto_calculado = caja_abierta['monto_inicial'] + ingresos - egresos
    diferencia = monto_real - monto_calculado
    db.execute(
        "UPDATE caja_sesiones SET fecha_cierre=?, monto_final_calculado=?, monto_final_real=?, diferencia=?, estado='Cerrada' WHERE id = ?",
        (datetime.now().strftime('%Y-%m-%d %H:%M:%S'), monto_calculado, monto_real, diferencia, caja_abierta['id'])
    )
    db.commit()
    flash('Caja cerrada con éxito.', 'success')
    return redirect(url_for('caja.index'))

@bp.route('/nuevo-egreso', methods=('POST',))
@login_required
def nuevo_egreso():
    caja_abierta = check_caja_abierta()
    if not caja_abierta:
        flash('Debe abrir la caja para registrar un egreso.', 'danger')
        return redirect(url_for('caja.index'))
    monto = float(request.form.get('monto', 0.0))
    descripcion = request.form['descripcion']
    if monto <= 0 or not descripcion:
        flash('El monto y la descripción son obligatorios.', 'warning')
        return redirect(url_for('caja.index'))
    db = get_db()
    db.execute(
        "INSERT INTO caja_movimientos (sesion_id, fecha, tipo, descripcion, monto, medio_pago) VALUES (?, ?, ?, ?, ?, ?)",
        (caja_abierta['id'], datetime.now().strftime('%Y-%m-%d %H:%M:%S'), 'Egreso', descripcion, monto, 'Efectivo')
    )
    db.commit()
    flash('Egreso registrado con éxito.', 'info')
    return redirect(url_for('caja.index'))

@bp.route('/sesiones-anteriores')
@login_required
def sesiones_anteriores():
    db = get_db()
    sesiones = db.execute("SELECT * FROM caja_sesiones WHERE estado = 'Cerrada' ORDER BY id DESC").fetchall()
    return render_template('caja/sesiones.html', sesiones=sesiones)

@bp.route('/sesion/<int:id>')
@login_required
def ver_sesion(id):
    db = get_db()
    sesion = db.execute("SELECT * FROM caja_sesiones WHERE id = ?", (id,)).fetchone()
    if not sesion:
        flash('Sesión no encontrada.', 'danger')
        return redirect(url_for('caja.sesiones_anteriores'))
    movimientos = db.execute("SELECT * FROM caja_movimientos WHERE sesion_id = ? ORDER BY id ASC", (id,)).fetchall()
    return render_template('caja/detalle_sesion.html', sesion=sesion, movimientos=movimientos)
