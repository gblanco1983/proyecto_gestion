import os
from flask import (Blueprint, render_template, request, redirect, url_for, flash, current_app)
from ..db import get_db
from .auth import login_required
from werkzeug.security import generate_password_hash
from PIL import Image
import sqlite3
from datetime import datetime

bp = Blueprint('config', __name__, url_prefix='/config')


# --- Gestión de Usuarios ---
@bp.route('/usuarios')
@login_required
def listar_usuarios():
    db = get_db()
    users = db.execute('SELECT * FROM usuarios ORDER BY nombre').fetchall()
    return render_template('config/usuarios.html', users=users)


@bp.route('/usuarios/nuevo', methods=('POST',))
@login_required
def nuevo_usuario():
    nombre = request.form['nombre']
    usuario = request.form['usuario']
    password = request.form['password']
    cargo = request.form['cargo']
    telefono = request.form['telefono']

    if not password:
        flash('La contraseña es obligatoria.', 'danger')
        return redirect(url_for('config.listar_usuarios'))

    db = get_db()
    try:
        db.execute(
            "INSERT INTO usuarios (nombre, telefono, usuario, password, cargo) VALUES (?, ?, ?, ?, ?)",
            (nombre, telefono, usuario, generate_password_hash(password), cargo)
        )
        db.commit()
        flash(f"Usuario '{usuario}' creado con éxito.", 'success')
    except sqlite3.IntegrityError:
        flash(f"Error: El nombre de usuario '{usuario}' ya existe.", 'danger')

    return redirect(url_for('config.listar_usuarios'))


@bp.route('/usuarios/<int:id>/editar', methods=('POST',))
@login_required
def editar_usuario(id):
    nombre = request.form['nombre']
    usuario = request.form['usuario']
    password = request.form['password']
    cargo = request.form['cargo']
    telefono = request.form['telefono']
    db = get_db()
    try:
        if not password:
            db.execute(
                "UPDATE usuarios SET nombre=?, telefono=?, usuario=?, cargo=? WHERE id=?",
                (nombre, telefono, usuario, cargo, id)
            )
        else:
            db.execute(
                "UPDATE usuarios SET nombre=?, telefono=?, usuario=?, cargo=?, password=? WHERE id=?",
                (nombre, telefono, usuario, cargo, generate_password_hash(password), id)
            )
        db.commit()
        flash("Usuario actualizado con éxito.", 'info')
    except sqlite3.IntegrityError:
        flash(f"Error: El nombre de usuario '{usuario}' ya pertenece a otro usuario.", 'danger')
    return redirect(url_for('config.listar_usuarios'))


@bp.route('/usuarios/<int:id>/eliminar', methods=('POST',))
@login_required
def eliminar_usuario(id):
    db = get_db()
    db.execute('DELETE FROM usuarios WHERE id = ?', (id,))
    db.commit()
    flash('Usuario eliminado con éxito.', 'warning')
    return redirect(url_for('config.listar_usuarios'))


# --- Configuración de la Empresa ---
@bp.route('/', methods=('GET', 'POST'))
@login_required
def settings():
    db = get_db()

    if request.method == 'POST':
        for key, value in request.form.items():
            existing = db.execute("SELECT id FROM configuracion WHERE clave = ?", (key,)).fetchone()
            if existing:
                db.execute("UPDATE configuracion SET valor = ? WHERE clave = ?", (value, key))
            else:
                db.execute("INSERT INTO configuracion (clave, valor) VALUES (?, ?)", (key, value))

        if 'empresa_logo' in request.files:
            logo_file = request.files['empresa_logo']
            if logo_file and logo_file.filename != '':
                try:
                    img = Image.open(logo_file.stream)
                    if img.mode in ("RGBA", "P"):
                        img = img.convert("RGB")

                    logo_path = os.path.join(current_app.static_folder, 'img', 'logo.png')
                    os.makedirs(os.path.dirname(logo_path), exist_ok=True)
                    img.save(logo_path, 'PNG')
                    flash('Logo actualizado con éxito.', 'success')
                except Exception as e:
                    flash(f'Error al procesar el logo: {e}', 'danger')

        db.commit()
        flash('Configuración guardada con éxito.', 'success')
        return redirect(url_for('config.settings'))

    config_rows = db.execute("SELECT clave, valor FROM configuracion").fetchall()
    config_data = {row['clave']: row['valor'] for row in config_rows}

    logo_path = os.path.join(current_app.static_folder, 'img', 'logo.png')
    logo_exists = os.path.exists(logo_path)

    return render_template('config/settings.html', config=config_data, logo_exists=logo_exists, now=datetime.utcnow())