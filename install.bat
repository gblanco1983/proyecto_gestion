@echo off
echo >>> Configurando el entorno virtual...
python -m venv venv

echo >>> Activando entorno e instalando dependencias...
call venv\Scripts\activate.bat
pip install -r requirements.txt

rem El archivo de base de datos se creara con el comando 'flask init-db'

echo.
echo >>> ¡Instalacion completa!
echo >>> Para inicializar la base de datos por PRIMERA VEZ, ejecuta:
echo >>>   set FLASK_APP=sistema_web
echo >>>   flask init-db
echo.
echo >>> Para iniciar la aplicacion, ejecuta:
echo >>>   flask run
pause