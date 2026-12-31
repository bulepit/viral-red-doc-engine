import os, json, urllib.request, urllib.parse, subprocess, textwrap, requests

ELEVEN_KEY = os.environ["ELEVENLABS_API_KEY"]
TG_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
TG_CHAT = os.environ["TELEGRAM_CHAT_ID"]
SOCIAL_KEY = os.environ.get("SOCIAL_API_KEY", "")
ESTILO = os.environ.get("ESTILO", "vermelho").lower()

VOICE_ID = "pNInz6obpgDQGcFmaJgB" # Adam (Multilingual v2)

def gerar_audio(texto, saida):
    url = f"https://elevenlabs.io{VOICE_ID}"
    headers = {
        "xi-api-key": ELEVEN_KEY,
        "Content-Type": "application/json"
    }
    payload = {
        "text": texto,
        "model_id": "eleven_multilingual_v2",
        "voice_settings": {"stability": 0.5, "similarity_boost": 0.75}
    }
    r = requests.post(url, json=payload, headers=headers, timeout=30)
    r.raise_for_status()
    with open(saida, "wb") as f:
        f.write(r.content)

def obter_duracao(arquivo):
    cmd = [
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", arquivo
    ]
    return float(subprocess.check_output(cmd).decode().strip())

def gerar_imagem_pixar(prompt_en, saida):
    prompt_full = urllib.parse.quote(f"3D Pixar animation style, cute, cinematic lighting, vertical 9:16, {prompt_en}")
    url = f"https://pollinations.ai{prompt_full}?width=1080&height=1920&model=flux&nologo=true"
    r = requests.get(url, timeout=60)
    with open(saida, "wb") as f:
        f.write(r.content)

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
        gerar_audio(cena["texto"], audio_path)
        dur = obter_duracao(audio_path) + 0.3

        legenda = escapar_texto(cena["texto"])
        destaque = escapar_texto(cena.get("destaque", ""))

        if ESTILO == "pixar":
            img_path = f"img_{idioma}_{idx}.jpg"
            gerar_imagem_pixar(cena["visual_en"], img_path)
            filtro = (
                f"scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,"
                f"zoompan=z='min(zoom+0.0015,1.15)':d={int(dur*30)}:s=1080x1920:fps=30,"
                f"drawtext=fontfile={fonte}:text='{legenda}':fontcolor=white:fontsize=52:"
                f"borderw=4:bordercolor=black:x=(w-text_w)/2:y=h-450"
            )
            cmd = [
                "ffmpeg", "-y", "-loop", "1", "-i", img_path, "-i", audio_path,
                "-vf", filtro, "-t", str(dur), "-c:v", "libx264", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-shortest", clip_path
            ]
        else:
            # Estilo /vermelho: Fundo #E60000, silhueta/faixa preta #000000 e numeros gigantes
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
    url = "https://upload-post.com"
    headers = {"Authorization": f"Apikey {SOCIAL_KEY}"}
    with open(video_path, "rb") as f:
        files = {"video": f}
        data = {
            "title": f"{titulo} {hashtags}",
            "platform[]": ["tiktok", "instagram", "youtube"]
        }
        r = requests.post(url, headers=headers, files=files, data=data, timeout=120)
    return f"Status {r.status_code}"

def enviar_telegram(video_path, legenda):
    url = f"https://telegram.org{TG_TOKEN}/sendVideo"
    with open(video_path, "rb") as f:
        requests.post(url, data={"chat_id": TG_CHAT, "caption": legenda}, files={"video": f}, timeout=120)

def main():
    dados = json.load(open("roteiro_atual.json", encoding="utf-8"))
    tema = dados.get("tema_escolhido", "Viral")
    relatorio = [f"🎬 *Fábrica Concluída* | Estilo: `/{ESTILO}`\n📌 *Tema:* {tema}\n"]

    for idioma in ["pt-BR", "es", "en"]:
        info = dados[idioma]
        video = renderizar_idioma(idioma, info, tema)
        status_pub = publicar_social(video, info["titulo"], info["hashtags"])
        enviar_telegram(video, f"[{idioma.upper()}] {info['titulo']} {info['hashtags']}")
        relatorio.append(f"✅ *{idioma}*: Vídeo enviado | Upload-Post: `{status_pub}`")

    requests.post(
        f"https://telegram.org{TG_TOKEN}/sendMessage",
        json={"chat_id": TG_CHAT, "text": "\n".join(relatorio), "parse_mode": "Markdown"}
    )

if __name__ == "__main__":
    main()
