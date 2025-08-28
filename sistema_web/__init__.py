import os
import shutil
from datetime import datetime
from flask import Flask, redirect, url_for, flash, g, request, send_from_directory


def create_app(test_config=None):
    # --- CREACIÓN Y CONFIGURACIÓN DE LA APLICACIÓN ---
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_mapping(
        SECRET_KEY='desarrollo_secreto_reemplazar_en_produccion',
        DATABASE=os.path.join(app.instance_path, 'gestion_web.db'),
        UPLOAD_FOLDER=os.path.join(app.root_path, 'uploads'),
        ALLOWED_EXTENSIONS={'png', 'jpg', 'jpeg', 'gif'}
    )

    if test_config is None:
        app.config.from_pyfile('config.py', silent=True)
    else:
        app.config.from_mapping(test_config)

    # Asegurarse de que la carpeta de instancia exista
    try:
        os.makedirs(app.instance_path)
    except OSError:
        pass

    # --- INICIALIZAR LA BASE DE DATOS ---
    # Se registra el comando init-db aquí
    from . import db
    db.init_app(app)

    # --- REGISTRO DE MÓDULOS (BLUEPRINTS) ---
    from .modules import ordenes, presupuestos, camaras, clientes, repuestos, auth, config, caja
    app.register_blueprint(ordenes.bp)
    app.register_blueprint(presupuestos.bp)
    app.register_blueprint(camaras.bp)
    app.register_blueprint(clientes.bp)
    app.register_blueprint(repuestos.bp)
    app.register_blueprint(auth.bp)
    app.register_blueprint(config.bp)
    app.register_blueprint(caja.bp)

    # --- RUTAS PRINCIPALES ---
    @app.route('/')
    @auth.login_required  # Se usa el 'auth' importado aquí
    def index():
        return redirect(url_for('ordenes.listar'))

    # --- RUTAS DE UTILIDAD ---
    @app.route('/uploads/<path:filename>')
    def uploaded_file(filename):
        safe_path = os.path.abspath(os.path.join(app.config['UPLOAD_FOLDER'], filename))
        if not safe_path.startswith(os.path.abspath(app.config['UPLOAD_FOLDER'])):
            return "Acceso denegado", 403
        return send_from_directory(app.config['UPLOAD_FOLDER'], filename)

    @app.route('/backup')
    @auth.login_required  # Se usa el 'auth' importado aquí
    def backup_db():
        try:
            backup_dir = os.path.join(app.root_path, '..', 'backups')
            os.makedirs(backup_dir, exist_ok=True)
            db_path = app.config['DATABASE']
            if not os.path.exists(db_path):
                flash('La base de datos aún no ha sido creada.', 'warning')
                return redirect(request.referrer or url_for('index'))
            backup_filename = f"backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.db"
            backup_path = os.path.join(backup_dir, backup_filename)
            shutil.copy2(db_path, backup_path)
            flash(f'Copia de seguridad creada: {backup_filename}', 'success')
        except Exception as e:
            flash(f'Error al crear la copia de seguridad: {e}', 'danger')
        return redirect(request.referrer or url_for('index'))

    return app
