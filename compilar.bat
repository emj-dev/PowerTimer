@echo off
:: =========================================================
::  Power Timer - Script de compilación a .exe
::  Ejecutar este archivo en la misma carpeta que temporizador.py
:: =========================================================

echo.
echo ========================================
echo   Power Timer - Compilando a .exe...
echo ========================================
echo.

:: Verificar que Python está instalado
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python no encontrado. Instálalo desde https://python.org
    pause
    exit /b 1
)

:: Instalar dependencias necesarias
echo [1/4] Instalando PyInstaller...
pip install pyinstaller --quiet

echo [2/4] Instalando Pillow (para el icono de la bandeja)...
pip install pillow --quiet

echo [3/4] Instalando pystray (para la bandeja del sistema)...
pip install pystray --quiet

echo [4/4] Compilando la aplicación...
echo.

:: Comando de compilación PyInstaller
:: --onefile     → genera un único .exe
:: --windowed    → sin consola de fondo (modo GUI)
:: --name        → nombre del ejecutable final
:: --clean       → limpia archivos temporales anteriores

pyinstaller ^
  --onefile ^
  --windowed ^
  --name "PowerTimer" ^
  --clean ^
  temporizador.py

echo.
if exist "dist\PowerTimer.exe" (
    echo ========================================
    echo   ¡Compilación exitosa!
    echo   Ejecutable: dist\PowerTimer.exe
    echo ========================================
    echo.
    echo Puedes copiar dist\PowerTimer.exe a cualquier
    echo carpeta o acceso directo en Windows.
) else (
    echo [ERROR] La compilación falló. Revisa los mensajes anteriores.
)

pause
