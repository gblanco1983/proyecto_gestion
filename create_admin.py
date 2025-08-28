import sqlite3
import os
from werkzeug.security import generate_password_hash

# --- CONFIGURACIÓN ---
# Asegúrate de que esta ruta apunte correctamente a tu base de datos.
# Se construye la ruta para encontrar la DB dentro de la carpeta 'instance'.
DB_PATH = os.path.join('instance', 'gestion_web.db')


def create_admin_user():
    """
    Script para crear un usuario administrador directamente en la base de datos.
    """
    print("--- Creación de Usuario Administrador ---")

    # 1. Verificar si la base de datos existe
    if not os.path.exists(DB_PATH):
        print(f"Error: La base de datos no se encontró en la ruta '{DB_PATH}'.")
        print(
            "Por favor, ejecuta la aplicación principal ('python main.py') al menos una vez para que se cree la base de datos.")
        return

    # 2. Pedir datos al usuario
    nombre = input("Nombre completo del administrador: ").strip()
    telefono = input("Teléfono (opcional): ").strip()
    usuario = input("Nombre de usuario para iniciar sesión: ").strip()

    while True:
        password = input("Contraseña: ").strip()
        password_confirm = input("Confirme la contraseña: ").strip()
        if password == password_confirm:
            if password:  # Asegurarse de que no esté vacía
                break
            else:
                print("La contraseña no puede estar vacía. Por favor, intente de nuevo.")
        else:
            print("Las contraseñas no coinciden. Por favor, intente de nuevo.")

    if not all([nombre, usuario, password]):
        print("El nombre, usuario y contraseña no pueden estar vacíos. Operación cancelada.")
        return

    # 3. Conectarse a la base de datos
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()

        # 4. Verificar si el usuario ya existe
        cursor.execute("SELECT id FROM usuarios WHERE usuario = ?", (usuario,))
        if cursor.fetchone():
            print(f"Error: El nombre de usuario '{usuario}' ya existe. Operación cancelada.")
            conn.close()
            return

        # 5. Insertar el nuevo usuario administrador
        hashed_password = generate_password_hash(password)
        cargo = "Administrador"

        cursor.execute(
            """INSERT INTO usuarios (nombre, telefono, usuario, password, cargo)
               VALUES (?, ?, ?, ?, ?)""",
            (nombre, telefono, usuario, hashed_password, cargo)
        )

        conn.commit()
        print("\n¡Éxito!")
        print(f"Usuario administrador '{usuario}' creado correctamente.")

    except sqlite3.Error as e:
        print(f"Error en la base de datos: {e}")
    finally:
        if 'conn' in locals() and conn:
            conn.close()


if __name__ == '__main__':
    create_admin_user()