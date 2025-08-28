#main.py
import os
from sistema_web import create_app

# Creamos la instancia de la aplicación llamando a la fábrica
app = create_app()


def check_and_init_db():
    """
    Verifica si la base de datos existe. Si no, la inicializa.
    Esto reemplaza la necesidad de correr 'flask init-db' manualmente.
    """
    # Usamos el contexto de la aplicación para acceder a la configuración y a la DB
    with app.app_context():
        db_path = app.config['DATABASE']

        # Comprobamos si el archivo de la base de datos existe
        if not os.path.exists(db_path):
            print("Base de datos no encontrada. Inicializando...")
            # Importamos el módulo de la base de datos aquí para evitar importaciones circulares
            from sistema_web import db
            db.init_db()
            print("Base de datos inicializada con éxito.")


if __name__ == '__main__':
    # 1. Verificar e inicializar la base de datos antes de arrancar
    check_and_init_db()

    # 2. Ejecutar la aplicación
    # debug=True es útil para desarrollo, ya que reinicia el servidor automáticamente con cada cambio.
    # host='0.0.0.0' permite acceder desde otros dispositivos en la misma red.
    app.run(host='0.0.0.0', port=5000, debug=True)
