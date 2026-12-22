"""Transcribe una grabación y saca una imagen cada vez que cambia la pantalla.

Todo se ejecuta en este ordenador. Uso y opciones: README.md o --help.
"""
import argparse
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent


def segundos(texto):
    """Convierte '90', '12:30' o '1:02:30' en segundos."""
    total = 0.0
    for parte in texto.split(":"):
        total = total * 60 + float(parte)
    return total


def reloj(s, sep=":"):
    s = int(s)
    return f"{s // 3600:02d}{sep}{s // 60 % 60:02d}{sep}{s % 60:02d}"


def sacar_imagenes(video, destino, desde, hasta, cada, umbral):
    """Guarda un fotograma cuando la pantalla cambia respecto al último guardado."""
    import av
    import numpy as np

    destino.mkdir(parents=True, exist_ok=True)
    guardadas, anterior, siguiente = [], None, desde
    with av.open(str(video)) as cont:
        if not cont.streams.video:
            print("El fichero no tiene vídeo: no se sacan imágenes.")
            return guardadas
        pista = cont.streams.video[0]
        pista.codec_context.thread_type = "AUTO"
        if desde:
            cont.seek(int(desde * av.time_base))
        for f in cont.decode(pista):
            if f.time is None or f.time < siguiente:
                continue
            if hasta is not None and f.time > hasta:
                break
            siguiente = f.time + cada
            mini = f.reformat(width=320, height=180, format="gray").to_ndarray().astype(np.int16)
            # % de píxeles que cambian de forma apreciable
            if anterior is not None and (np.abs(mini - anterior) > 25).mean() * 100 < umbral:
                continue
            anterior = mini
            ruta = destino / f"{reloj(f.time, '-')}.jpg"
            f.to_image().save(ruta, quality=88)
            guardadas.append((f.time, ruta.name))
    return guardadas


def leer_audio(video, desde, hasta, ritmo):
    """Audio en mono del tramo pedido (no usa el lector de faster-whisper, que falla con av 19)."""
    import av
    import numpy as np

    trozos = []
    conversor = av.AudioResampler(format="s16", layout="mono", rate=ritmo)
    with av.open(str(video)) as cont:
        if not cont.streams.audio:
            raise SystemExit("El fichero no tiene audio.")
        for f in cont.decode(cont.streams.audio[0]):
            if hasta is not None and f.time is not None and f.time > hasta:
                break
            trozos += [x.to_ndarray().reshape(-1) for x in conversor.resample(f)]
        trozos += [x.to_ndarray().reshape(-1) for x in conversor.resample(None)]
    audio = np.concatenate(trozos).astype(np.float32) / 32768
    return audio[int(desde * ritmo): int(hasta * ritmo) if hasta is not None else None]


def transcribir(video, desde, hasta, idioma, modelo, terminos):
    from faster_whisper import WhisperModel

    print(f"Cargando el modelo '{modelo}' (la primera vez se descarga)...", flush=True)
    motor = WhisperModel(modelo, device="cpu", compute_type="int8",
                         download_root=str(RAIZ / "modelos"))
    ritmo = 16000
    audio = leer_audio(video, desde, hasta, ritmo)
    trozos, _ = motor.transcribe(
        audio, language=idioma, vad_filter=True, beam_size=5,
        condition_on_previous_text=False, hotwords=terminos or None)
    lista = {x.strip().lower() for x in terminos.split(",") if x.strip()}
    for t in trozos:
        inicio, texto = t.start + desde, t.text.strip()
        partes = [x.strip(" .").lower() for x in texto.split(",")]
        # Con audio dudoso, el modelo a veces repite la lista de términos en vez de lo dicho
        if len(partes) > 3 and sum(x in lista for x in partes) > len(partes) / 2:
            texto = "_[no se entiende]_"
        print(f"[{reloj(inicio)}] {texto}", flush=True)
        yield inicio, texto


def main():
    for salida in (sys.stdout, sys.stderr):
        salida.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("video", type=Path, help="grabación (mp4, mkv, m4a, mp3...)")
    p.add_argument("--desde", type=segundos, default=0.0, help="inicio, p. ej. 12:30")
    p.add_argument("--hasta", type=segundos, help="fin, p. ej. 25:00")
    p.add_argument("--idioma", default="es")
    p.add_argument("--modelo", default="medium", help="small, medium, large-v3...")
    p.add_argument("--terminos", type=Path, default=RAIZ / "terminos.txt",
                   help="fichero con nombres propios y siglas, para que los reconozca")
    p.add_argument("--sin-audio", action="store_true", help="solo imágenes")
    p.add_argument("--sin-imagenes", action="store_true", help="solo transcripción")
    p.add_argument("--cada", type=float, default=2.0, help="segundos entre comprobaciones de pantalla")
    p.add_argument("--umbral", type=float, default=3.0,
                   help="%% de la pantalla que debe cambiar para guardar otra imagen")
    p.add_argument("--salida", type=Path, help="carpeta de resultados")
    a = p.parse_args()

    if not a.video.is_file():
        p.error(f"no existe el fichero: {a.video}")
    if a.hasta is not None and a.hasta <= a.desde:
        p.error("--hasta tiene que ser posterior a --desde")

    nombre = re.sub(r"[^\w-]+", "-", a.video.stem).strip("-")
    salida = a.salida or RAIZ / "salidas" / nombre
    salida.mkdir(parents=True, exist_ok=True)

    if not a.sin_imagenes:
        imagenes = sacar_imagenes(a.video, salida / "imagenes", a.desde, a.hasta, a.cada, a.umbral)
        print(f"{len(imagenes)} imágenes en {salida / 'imagenes'}", flush=True)

    if not a.sin_audio:
        terminos = ""
        if a.terminos.is_file():
            lineas = a.terminos.read_text(encoding="utf-8").splitlines()
            terminos = ", ".join(l.strip() for l in lineas if l.strip() and not l.startswith("#"))
        tramo = f"{reloj(a.desde, '')}-{reloj(a.hasta, '') if a.hasta is not None else 'fin'}"
        ruta = salida / f"transcripcion-{tramo}.md"
        with ruta.open("w", encoding="utf-8") as fich:
            fich.write(f"# {a.video.stem}\n\n_Transcripción automática ({a.modelo}). "
                       "Puede tener errores y no distingue quién habla._\n\n")
            for inicio, texto in transcribir(a.video, a.desde, a.hasta, a.idioma, a.modelo, terminos):
                fich.write(f"**{reloj(inicio)}** {texto}\n\n")
                fich.flush()
        print(f"Transcripción en {ruta}")


if __name__ == "__main__":
    main()
