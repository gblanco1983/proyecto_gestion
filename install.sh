#!/bin/bash
echo ">>> Configurando el entorno virtual..."
python3 -m venv venv
source venv/bin/activate

echo ">>> Instalando dependencias..."
pip3 install -r requirements.txt

# Establecer la variable de entorno para que Flask sepa qué app correr
export FLASK_APP=sistema_web

echo ""
echo ">>> ¡Instalación completa!"
echo ">>> Para inicializar la base de datos por PRIMERA VEZ, ejecuta:"
echo ">>> flask init-db"
echo ""
echo ">>> Para iniciar la aplicación, ejecuta:"
echo ">>> flask run --host=0.0.0.0"