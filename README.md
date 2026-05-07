# Power Timer

Aplicación de escritorio para Windows que permite programar un temporizador personalizado para apagar, suspender o reiniciar el ordenador automáticamente.

## Funcionalidades

- Cuenta regresiva configurable en horas, minutos y segundos
- Opciones de acción al finalizar: apagar, suspender o reiniciar
- Pausa y reanudación del temporizador en cualquier momento
- Se minimiza a la bandeja del sistema y sigue funcionando en segundo plano
- Recuerda la última configuración usada al volver a abrir la aplicación

## Requisitos

- Windows 10 o superior
- Python 3.8 o superior (solo si ejecutas desde el código fuente)

## Instalación y uso

Si solo quieres usar la aplicación, descarga el archivo `PowerTimer.exe` de la carpeta `dist` y ejecútalo directamente, sin instalar nada más.

Si prefieres ejecutarlo desde el código fuente, instala las dependencias con:

```
pip install pystray pillow
```

Y arranca la aplicación con:

```
python temporizador.py
```

## Compilar a ejecutable

Para generar el archivo `.exe` tú mismo, instala PyInstaller y ejecuta:

```
pip install pyinstaller
pyinstaller --onefile --windowed --name "PowerTimer" --icon "icono.ico" --clean temporizador.py
```

El ejecutable se generará en la carpeta `dist`.

## Tecnologías

Desarrollado en Python usando tkinter para la interfaz gráfica, pystray para la bandeja del sistema y PyInstaller para la compilación a ejecutable.
