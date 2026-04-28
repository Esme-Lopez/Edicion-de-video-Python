"""
video_editor.py
---------------
Herramienta CLI para descargar videos de YouTube y generar clips verticales.
"""

from __future__ import annotations

import logging
import os
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from moviepy import CompositeVideoClip, VideoFileClip

# ──────────────────────────── Configuración de logging ────────────────────────

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger(__name__)

# ──────────────────────────── Constantes ──────────────────────────────────────

BASE_DIR = Path("videos")
OUTPUT_WIDTH = 1080
OUTPUT_HEIGHT = 1920
OUTPUT_FPS = 24
YT_DLP_FORMAT = "bestvideo+bestaudio/best"

# ──────────────────────────── Excepciones personalizadas ──────────────────────


class VideoEditorError(Exception):
    """Error base de la aplicación."""


class DescargaError(VideoEditorError):
    """Falla al descargar el video."""


class TiempoInvalidoError(VideoEditorError):
    """El tiempo ingresado no tiene un formato reconocible."""


class CorteInvalidoError(VideoEditorError):
    """El corte no cumple las reglas de validación."""


# ──────────────────────────── Modelos de datos ────────────────────────────────


@dataclass(frozen=True)
class Corte:
    """Representa un segmento de tiempo del video."""

    inicio: int
    fin: int

    def __post_init__(self) -> None:
        if self.inicio < 0 or self.fin < 0:
            raise CorteInvalidoError("Los tiempos no pueden ser negativos.")
        if self.inicio >= self.fin:
            raise CorteInvalidoError(
                f"El inicio ({self.inicio}s) debe ser menor que el fin ({self.fin}s)."
            )

    @property
    def duracion(self) -> int:
        return self.fin - self.inicio

    def __str__(self) -> str:
        return f"{self.inicio}s -> {self.fin}s ({self.duracion}s)"


@dataclass
class ResultadoClip:
    """Resultado del procesamiento de un clip."""

    numero: int
    ruta: Path
    corte: Corte
    exitoso: bool = True
    error: Optional[str] = None


# ──────────────────────────── Gestión de carpetas ─────────────────────────────


def obtener_carpeta_destino() -> Path:
    """Crea y retorna una carpeta única dentro de BASE_DIR."""
    BASE_DIR.mkdir(parents=True, exist_ok=True)

    for i in range(1, 10_000):
        carpeta = BASE_DIR / f"video_{i}"
        if not carpeta.exists():
            carpeta.mkdir()
            log.debug("Carpeta de destino creada: %s", carpeta)
            return carpeta

    raise VideoEditorError("No se pudo crear una carpeta de destino disponible.")


# ──────────────────────────── Descarga ────────────────────────────────────────


def descargar_video(url: str) -> tuple[Path, Path]:
    """
    Descarga un video de YouTube usando yt-dlp.

    Returns:
        Tupla (ruta_video, carpeta_destino).
    """
    log.info("Iniciando descarga: %s", url)

    carpeta = obtener_carpeta_destino()
    ruta_video = carpeta / "video.mp4"

    comando = [
        sys.executable, "-m", "yt_dlp",
        "-f", YT_DLP_FORMAT,
        "--merge-output-format", "mp4",
        "--no-playlist",
        "--restrict-filenames",
        url,
        "-o", str(ruta_video),
    ]

    try:
        resultado = subprocess.run(
            comando,
            check=True,
            capture_output=True,
            text=True,
        )
        log.debug("yt-dlp stdout: %s", resultado.stdout[-500:])
    except FileNotFoundError as exc:
        raise DescargaError(
            "yt-dlp no esta instalado. Instalalo con: pip install yt-dlp"
        ) from exc
    except subprocess.CalledProcessError as exc:
        raise DescargaError(
            f"yt-dlp termino con error {exc.returncode}:\n{exc.stderr}"
        ) from exc

    # Buscar el archivo aunque yt-dlp haya cambiado el nombre
    archivos_mp4 = list(carpeta.glob("*.mp4"))
    if not archivos_mp4:
        raise DescargaError(f"No se encontro ningun .mp4 en: {carpeta}")

    ruta_video = archivos_mp4[0]
    log.info("Video guardado en: %s", ruta_video)
    return ruta_video, carpeta


# ──────────────────────────── Parseo de tiempo ────────────────────────────────


def parsear_tiempo(valor: str) -> int:
    """
    Convierte una cadena de tiempo a segundos.
    Formatos aceptados: "90", "1:30", "1:30:00"
    """
    partes = valor.strip().split(":")

    try:
        if len(partes) == 1:
            return int(partes[0])
        elif len(partes) == 2:
            minutos, segundos = partes
            return int(minutos) * 60 + int(segundos)
        elif len(partes) == 3:
            horas, minutos, segundos = partes
            return int(horas) * 3600 + int(minutos) * 60 + int(segundos)
        else:
            raise TiempoInvalidoError(f"Formato de tiempo no reconocido: '{valor}'")
    except ValueError as exc:
        raise TiempoInvalidoError(
            f"El valor '{valor}' contiene caracteres no numericos."
        ) from exc


def parsear_corte(entrada: str) -> Corte:
    """Parsea una cadena de corte con formato 'inicio-fin'."""
    if "-" not in entrada:
        raise CorteInvalidoError(
            f"Formato incorrecto: '{entrada}'. Usa 'inicio-fin' (ej: 10-20 o 1:30-2:00)."
        )

    partes = entrada.split("-", maxsplit=1)
    inicio = parsear_tiempo(partes[0])
    fin = parsear_tiempo(partes[1])

    return Corte(inicio=inicio, fin=fin)


# ──────────────────────────── Interfaz de entrada de cortes ───────────────────


def solicitar_cortes() -> list[Corte]:
    """Solicita al usuario los cortes de manera interactiva."""
    cortes: list[Corte] = []

    print("\nIngresa los cortes del video")
    print("Formato: inicio-fin  (ej: 1:30-2:00)")
    print("Escribe 'fin' para terminar\n")

    while True:
        try:
            entrada = input(f"  Corte #{len(cortes) + 1}: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nEntrada cancelada.")
            break

        if entrada.lower() in {"fin", "exit", "q", ""}:
            break

        try:
            corte = parsear_corte(entrada)
            cortes.append(corte)
            log.info("Corte agregado: %s", corte)
        except (CorteInvalidoError, TiempoInvalidoError) as exc:
            log.warning("Formato invalido: %s", exc)

    return cortes


# ──────────────────────────── Procesamiento de video ──────────────────────────


def convertir_a_vertical(clip: VideoFileClip) -> CompositeVideoClip:
    """Escala y centra el clip dentro de un fondo negro 1080x1920."""
    escala = OUTPUT_WIDTH / clip.w
    nuevo_alto = clip.h * escala

    if nuevo_alto > OUTPUT_HEIGHT:
        clip_redim = clip.resized(height=OUTPUT_HEIGHT)
    else:
        clip_redim = clip.resized(width=OUTPUT_WIDTH)

    return CompositeVideoClip(
        [clip_redim.with_position("center")],
        size=(OUTPUT_WIDTH, OUTPUT_HEIGHT),
    )


def procesar_clip(
    video: VideoFileClip,
    corte: Corte,
    numero: int,
    carpeta: Path,
) -> ResultadoClip:
    """Extrae, convierte a vertical y guarda un clip individual."""
    ruta_salida = carpeta / f"clip_{numero}.mp4"

    try:
        log.info("Procesando clip %d: %s ...", numero, corte)

        sub = video.subclipped(corte.inicio, corte.fin)
        clip_vertical = convertir_a_vertical(sub)
        clip_vertical.write_videofile(
            str(ruta_salida),
            fps=OUTPUT_FPS,
            logger=None,
        )

        log.info("Clip %d guardado: %s", numero, ruta_salida)
        return ResultadoClip(numero=numero, ruta=ruta_salida, corte=corte)

    except Exception as exc:
        log.error("Error en clip %d: %s", numero, exc)
        return ResultadoClip(
            numero=numero,
            ruta=ruta_salida,
            corte=corte,
            exitoso=False,
            error=str(exc),
        )


def generar_clips(
    ruta_video: Path,
    cortes: list[Corte],
    carpeta: Path,
) -> list[ResultadoClip]:
    """Genera todos los clips a partir del video fuente."""
    resultados: list[ResultadoClip] = []

    with VideoFileClip(str(ruta_video)) as video:
        duracion_total = video.duration
        log.info("Video cargado - duracion total: %.1fs", duracion_total)

        for corte in cortes:
            if corte.fin > duracion_total:
                log.warning(
                    "El corte %s excede la duracion del video (%.1fs).",
                    corte,
                    duracion_total,
                )

        for i, corte in enumerate(cortes, start=1):
            resultado = procesar_clip(video, corte, i, carpeta)
            resultados.append(resultado)

    return resultados


# ──────────────────────────── Resumen final ───────────────────────────────────


def imprimir_resumen(resultados: list[ResultadoClip]) -> None:
    """Imprime un resumen del procesamiento."""
    exitosos = [r for r in resultados if r.exitoso]
    fallidos = [r for r in resultados if not r.exitoso]

    print("\n--- RESUMEN FINAL ---")
    print(f"Clips generados : {len(exitosos)}")
    print(f"Clips fallidos  : {len(fallidos)}")

    for r in exitosos:
        print(f"  [OK] {r.ruta.name}")

    if fallidos:
        for r in fallidos:
            print(f"  [ERROR] Clip {r.numero}: {r.error}")

    print("---------------------\n")


# ──────────────────────────── Punto de entrada ────────────────────────────────


def main() -> int:
    """Funcion principal del programa."""
    print("\nVideo Editor CLI\n")

    try:
        url = input("Pega el link de YouTube: ").strip()
        if not url:
            log.error("La URL no puede estar vacia.")
            return 1

        ruta_video, carpeta = descargar_video(url)

        cortes = solicitar_cortes()
        if not cortes:
            log.warning("No se ingresaron cortes. Saliendo.")
            return 0

        resultados = generar_clips(ruta_video, cortes, carpeta)
        imprimir_resumen(resultados)

        return 0 if all(r.exitoso for r in resultados) else 1

    except DescargaError as exc:
        log.error("Error de descarga: %s", exc)
        return 1
    except VideoEditorError as exc:
        log.error("Error: %s", exc)
        return 1
    except KeyboardInterrupt:
        print("\nCancelado por el usuario.")
        return 0


if __name__ == "__main__":
    sys.exit(main())
