import os
from flask import current_app
from werkzeug.utils import secure_filename
from datetime import datetime
from PIL import Image  # ¡Importamos la librería de imágenes!


def allowed_file(filename):
    # Asegurarse de que ALLOWED_EXTENSIONS existe en la configuración, si no, usar un valor por defecto.
    allowed = current_app.config.get('ALLOWED_EXTENSIONS', {'png', 'jpg', 'jpeg', 'gif'})
    return '.' in filename and \
        filename.rsplit('.', 1)[1].lower() in allowed


def save_image(file, subfolder, prefix, record_id):
    """
    Función mejorada que recibe un archivo, lo redimensiona, lo comprime,
    lo convierte a JPG y lo guarda en el disco.
    """
    if not file or file.filename == '' or not allowed_file(file.filename):
        return None

    try:
        # 1. Abrir la imagen en memoria con Pillow
        img = Image.open(file.stream)

        # 2. Redimensionar si es necesario, manteniendo la proporción
        max_size = (640, 480)  # <-- ¡CAMBIO APLICADO AQUÍ!
        img.thumbnail(max_size, Image.Resampling.LANCZOS)  # Usamos un mejor algoritmo de redimensionado

        # 3. Preparar el nombre del archivo final con extensión .jpg
        original_filename = secure_filename(file.filename)
        # Quitar la extensión original para reemplazarla por .jpg
        filename_base = os.path.splitext(original_filename)[0]

        unique_filename = f"{prefix}_{record_id}_{datetime.now().strftime('%Y%m%d%H%M%S')}_{filename_base}.jpg"

        upload_path = os.path.join(current_app.config['UPLOAD_FOLDER'], subfolder)
        os.makedirs(upload_path, exist_ok=True)

        full_path = os.path.join(upload_path, unique_filename)

        # 4. Convertir a RGB si es necesario (ej. si es un PNG con transparencia)
        if img.mode in ("RGBA", "P"):
            img = img.convert("RGB")

        # 5. Guardar la imagen optimizada
        img.save(
            full_path,
            'JPEG',  # Guardar siempre como JPEG
            quality=85,  # Nivel de compresión (1-95)
            optimize=True  # Optimización extra
        )

        # Devuelve la ruta relativa usando barras inclinadas (/) para compatibilidad web
        return os.path.join(subfolder, unique_filename).replace("\\", "/")

    except Exception as e:
        print(f"Error al procesar la imagen: {e}")
        # Si algo falla (ej. archivo corrupto), no hacemos nada y devolvemos None
        return None