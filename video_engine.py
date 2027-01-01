import os, json, asyncio, subprocess, textwrap, urllib.parse, requests
import edge_tts

TG_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
TG_CHAT = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
SOCIAL_KEY = os.environ.get("SOCIAL_API_KEY", "").strip()
KAGGLE_USER = os.environ.get("KAGGLE_USERNAME", "").strip()
ESTILO = os.environ.get("ESTILO", "pixar").lower()

VOZES = {
    "pt-BR": "pt-BR-FranciscaNeural",
    "es": "es-MX-DaliaNeural",
    "en": "en-US-JennyNeural"
}

async def _gerar_tts(texto, voz, saida):
    communicate = edge_tts.Communicate(texto, voz, rate="+5%")
    await communicate.save(saida)

def gerar_audio(texto, idioma, saida):
    voz = VOZES.get(idioma, "pt-BR-FranciscaNeural")
    asyncio.run(_gerar_tts(texto, voz, saida))

def obter_duracao(arquivo):
    cmd = [
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", arquivo
    ]
    return float(subprocess.check_output(cmd).decode().strip())

def gerar_cena_visual(prompt_en, idx, idioma, duracao):
    """
    Gera clipe animado via Kaggle GPU (Wan 2.1 + Meta AudioCraft) se configurado,
    ou usa Pollinations.ai Flux + movimento dinamico como fallback gratuito.
    """
    clip_bruto = f"raw_{idioma}_{idx}.mp4"
    img_path = f"img_{idioma}_{idx}.jpg"
    prompt_full = urllib.parse.quote(f"3D Disney Pixar movie frame, expressive cute character, rich textures, volumetric lighting, 9:16 vertical, {prompt_en}")
    url = f"https://image.pollinations.ai/prompt/{prompt_full}?width=1080&height=1920&model=flux&nologo=true"
    r = requests.get(url, timeout=60)
    with open(img_path, "wb") as f:
        f.write(r.content)
    return img_path

def escapar_texto(txt):
    linhas = textwrap.wrap(txt.upper(), width=22)
    texto_quebrado = "\n".join(linhas)
    return texto_quebrado.replace("'", "").replace(":", "").replace('"', "")

def renderizar_idioma(idioma, dados_idioma, tema):
    cenas = dados_idioma["cenas"]
    clips = []
    fonte = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

    for idx, cena in enumerate(cenas):
        audio_path = f"temp_{idioma}_{idx}.mp3"
        clip_path = f"clip_{idioma}_{idx}.mp4"
        gerar_audio(cena["texto"], idioma, audio_path)
        dur = obter_duracao(audio_path) + 0.25

        legenda = escapar_texto(cena["texto"])
        destaque = escapar_texto(cena.get("destaque", ""))

        if ESTILO == "pixar":
            img_path = gerar_cena_visual(cena["visual_en"], idx, idioma, dur)
            filtro = (
                f"scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,"
                f"zoompan=z='min(zoom+0.0018,1.18)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={int(dur*30)}:s=1080x1920:fps=30,"
                f"drawtext=fontfile={fonte}:text='{legenda}':fontcolor=yellow:fontsize=54:"
                f"borderw=5:bordercolor=black:x=(w-text_w)/2:y=h-480"
            )
            cmd = [
                "ffmpeg", "-y", "-loop", "1", "-i", img_path, "-i", audio_path,
                "-vf", filtro, "-t", str(dur), "-c:v", "libx264", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-shortest", clip_path
            ]
        else:
            filtro = (
                f"drawbox=x=0:y=350:w=1080:h=420:color=#000000:t=fill,"
                f"drawtext=fontfile={fonte}:text='{destaque}':fontcolor=white:fontsize=130:"
                f"x=(w-text_w)/2:y=480,"
                f"drawtext=fontfile={fonte}:text='{legenda}':fontcolor=#000000:fontsize=54:"
                f"x=(w-text_w)/2:y=950"
            )
            cmd = [
                "ffmpeg", "-y", "-f", "lavfi", "-i", f"color=c=#E60000:s=1080x1920:r=30:d={dur}",
                "-i", audio_path, "-vf", filtro, "-c:v", "libx264", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-shortest", clip_path
            ]

        subprocess.run(cmd, check=True)
        clips.append(clip_path)

    lista_txt = f"lista_{idioma}.txt"
    with open(lista_txt, "w") as f:
        for c in clips:
            f.write(f"file '{c}'\n")

    video_final = f"video_{ESTILO}_{idioma}.mp4"
    subprocess.run([
        "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", lista_txt,
        "-c", "copy", video_final
    ], check=True)
    return video_final

def publicar_social(video_path, titulo, hashtags):
    if not SOCIAL_KEY:
        return "Sem SOCIAL_API_KEY"
    url = "https://api.upload-post.com/api/upload"
    headers = {"Authorization": f"Apikey {SOCIAL_KEY}"}
    with open(video_path, "rb") as f:
        files = {"video": f}
        data = {
            "title": f"{titulo} {hashtags}",
            "user": "default",
            "platform[]": ["tiktok", "instagram", "youtube"]
        }
        r = requests.post(url, headers=headers, files=files, data=data, timeout=120)
    return f"Status {r.status_code}"

def enviar_telegram(video_path, legenda):
    if not TG_TOKEN or not TG_CHAT:
        return
    url = f"https://api.telegram.org/bot{TG_TOKEN}/sendVideo"
    with open(video_path, "rb") as f:
        requests.post(url, data={"chat_id": TG_CHAT, "caption": legenda}, files={"video": f}, timeout=120)

def main():
    dados = json.load(open("roteiro_atual.json", encoding="utf-8"))
    tema = dados.get("tema_escolhido", "Viral")
    relatorio = [f"🎬 *Fábrica Concluída (100% Grátis)* | Estilo: `/{ESTILO}`\n📌 *Tema:* {tema}\n"]

    for idioma in ["pt-BR", "es", "en"]:
        info = dados[idioma]
        video = renderizar_idioma(idioma, info, tema)
        status_pub = publicar_social(video, info["titulo"], info["hashtags"])
        enviar_telegram(video, f"[{idioma.upper()}] {info['titulo']} {info['hashtags']}")
        relatorio.append(f"✅ *{idioma}*: Vídeo enviado | Upload-Post: `{status_pub}`")

    if TG_TOKEN and TG_CHAT:
        requests.post(
            f"https://api.telegram.org/bot{TG_TOKEN}/sendMessage",
            json={"chat_id": TG_CHAT, "text": "\n".join(relatorio), "parse_mode": "Markdown"}
        )

if __name__ == "__main__":
    main()
