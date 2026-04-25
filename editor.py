from moviepy import *
import os
import subprocess

def generar_carpeta_video():
    base = "videos"
    if not os.path.exists(base):
        os.makedirs(base)

    i = 1
    while True:
        carpeta = os.path.join(base, f"video_{i}")
        if not os.path.exists(carpeta):
            os.makedirs(carpeta)
            return carpeta
        i += 1

# Descargar video
def descargar_video(url):
    print("Descargando video...")

    carpeta = generar_carpeta_video() 
    ruta_video = os.path.join(carpeta, "video.mp4")

    subprocess.run([
        "yt-dlp",
        "-f", "bestvideo+bestaudio/best",  
        "--merge-output-format", "mp4",    
        url,
        "-o", ruta_video
    ])

    print(f"Guardado como: {carpeta}")
    return ruta_video, carpeta

# Convertir tiempo a segundos
def convertir_tiempo(tiempo):
    try:
        if ":" in tiempo:
            m, s = tiempo.split(":")
            return int(m) * 60 + int(s)
        else:
            return int(tiempo)
    except:
        return None



# Pedir cortes
def pedir_cortes():
    cortes = []

    print("\nIngresa los cortes (ej: 10-20 o 1:30-2:00)")
    print("Escribe 'fin' para terminar\n")

    while True:
        entrada = input("Corte: ")

        if entrada.lower() == "fin":
            break

        if "-" not in entrada:
            print("Formato incorrecto")
            continue

        inicio_str, fin_str = entrada.split("-")

        inicio = convertir_tiempo(inicio_str.strip())
        fin = convertir_tiempo(fin_str.strip())

        if inicio is None or fin is None:
            print("Tiempo inválido")
            continue

        if inicio >= fin:
            print("El inicio debe ser menor")
            continue

        cortes.append((inicio, fin))
        print("Corte agregado")

    return cortes



# Convertir clip a vertical
def convertir_vertical(clip):
    # Redimensionar manteniendo todo el video
    clip = clip.resized(width=1080)

    # Crear fondo negro vertical
    fondo = CompositeVideoClip(
        [clip.with_position("center")],
        size=(1080, 1920)
    )

    return fondo

# Generar clips (cada uno vertical)
def generar_clips(video_path, cortes, carpeta):

    video = VideoFileClip(video_path)

    for i, (inicio, fin) in enumerate(cortes, start=1):
        print(f"Procesando clip {i}...")

        clip = video.subclipped(inicio, fin)

        # convertir a vertical
        clip = convertir_vertical(clip)

        nombre = os.path.join(carpeta, f"clip_{i}.mp4")

        clip.write_videofile(nombre, fps=24)

        print(f"Guardado: {nombre}")


# Programa principal
def main():
    url = input("Pega el link de YouTube: ")

    archivo, carpeta = descargar_video(url)

    cortes = pedir_cortes()

    if not cortes:
        print("No ingresaste cortes")
        return

    generar_clips(archivo, cortes, carpeta)



# Ejecutar
if __name__ == "__main__":
    main()


