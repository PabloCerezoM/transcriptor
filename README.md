# Transcriptor de reuniones

Convierte una grabación en algo que se puede leer:

- una **transcripción** con la hora de cada frase;
- una **imagen** cada vez que cambia la pantalla compartida.

Todo se ejecuta en este ordenador: ni el vídeo ni el audio se envían a ningún sitio. Si después pasas las imágenes o el texto a un asistente de IA, eso sí se le envía.

## Instalación

Necesita Python (probado con 3.13 en Windows). Desde esta carpeta:

```powershell
python -m venv .venv
```

```powershell
.venv\Scripts\python -m pip install -r requirements.txt
```

El primer uso descarga el modelo de voz (`medium`, unos 1,5 GB) desde Hugging Face.

## Uso

Desde esta carpeta:

```powershell
.venv\Scripts\python transcribir.py "C:\ruta\grabacion.mp4"
```

Los resultados quedan en `salidas\<nombre del vídeo>\`. Las imágenes se llaman como el momento del vídeo (`00-08-50.jpg` = 8 min 50 s), para cruzarlas con la transcripción.

| Opción | Para qué |
|---|---|
| `--desde 12:30 --hasta 25:00` | Procesar solo un tramo |
| `--sin-audio` | Solo imágenes (segundos) |
| `--sin-imagenes` | Solo transcripción |
| `--modelo small` | Más rápido y menos preciso. `large-v3`, al revés. El primer uso de cada modelo lo descarga |
| `--umbral 1` | Guardar más imágenes (cambios más pequeños). Por defecto, 3 |
| `--idioma en` | Otro idioma. Por defecto, español |
| `--salida carpeta` | Elegir dónde se guarda |

Para que reconozca nombres propios y siglas, copia `terminos.ejemplo.txt` como `terminos.txt` y añade los tuyos, uno por línea. `terminos.txt` no se sube al repositorio.

## Límites
- **No distingue quién habla.** Las imágenes ayudan: Teams resalta a la persona que está hablando.
- La transcripción puede tener errores: comprueba cifras y nombres.
- Usa el procesador, sin tarjeta gráfica, así que las reuniones largas tardan. No lances varias transcripciones a la vez: cada una carga el modelo entero y el equipo se queda sin memoria.
- Si repite nombres de `terminos.txt` que nadie ha dicho, prueba con `--terminos ninguno`.

## Privacidad
`salidas\` puede contener datos personales y de clientes. Bórrala cuando ya no haga falta y no la subas a ningún repositorio (ya está en `.gitignore`).
