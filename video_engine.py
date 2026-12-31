import os, json, urllib.request, urllib.parse, subprocess, requests

ESTILO = os.environ.get("ESTILO", "vermelho")
ELEVEN_KEY = os.environ["ELEVENLABS_API_KEY"]
TG_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
TG_CHAT = os.environ["TELEGRAM_CHAT_ID"]
SOCIAL_KEY = os.environ.get("SOCIAL_API_KEY", "")

roteiro = json.load(open("roteiro_atual.json", encoding="utf-8"))
os.makedirs("build", exist_ok=True)

bgm_path = "build/bgm.mp3"
bgm_url = "https://pixabay.com" if ESTILO == "vermelho" else "https://pixabay.com"
try:
    urllib.request.urlretrieve(bgm_url, bgm_path)
except Exception:
    bgm_path = None

for i, c in enumerate(roteiro["pt-BR"]["cenas"]):
    img = f"build/img_{i}.jpg"
    q = urllib.parse.quote(c["visual_en"] + (", 3d pixar animation style, volumetric lighting, 8k" if ESTILO == "pixar" else ", minimalist black silhouette isolated, high contrast"))
    img_url = "https://image." + "pollinations.ai/prompt/" + q + "?width=1080&height=1920&nologo=true"
    urllib.request.urlretrieve(img_url, img)
    if ESTILO == "vermelho":
        subprocess.run(["ffmpeg", "-y", "-i", img, "-vf", "scale=900:-1,format=gray,lutrgb=r='if(gt(val,128),230,0)':g='if(gt(val,128),0,0)':b='if(gt(val,128),0,0)',pad=1080:1920:(ow-iw)/2:(oh-ih)/2:color=#E60000", f"build/proc_{i}.jpg"], check=True)
    else:
        os.replace(img, f"build/proc_{i}.jpg")

links = []
el_url = "https://api." + "elevenlabs.io/v1/text-to-speech/pNInz6obpgDQGcFmaJgB"
tg_url = "https://api." + "telegram.org/bot" + TG_TOKEN
soc_url = "https://api." + "https://upload-post.com"

def fmt_time(sec):
    h, m, s = int(sec // 3600), int((sec % 3600) // 60), sec % 60
    return f"{h:02d}:{m:02d}:{int(s):02d},{int((s - int(s))*1000):03d}"

for lang in ["pt-BR", "es", "en"]:
    d, clips = roteiro[lang], []
    for i, c in enumerate(d["cenas"]):
        ap = f"build/aud_{lang}_{i}.mp3"
        open(ap, "wb").write(requests.post(el_url, headers={"xi-api-key": ELEVEN_KEY, "Content-Type": "application/json"}, json={"text": c["texto"], "model_id": "eleven_multilingual_v2"}).content)
        dur = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", ap]).decode().strip())
        palavras = c["texto"].split()
        blocos = [" ".join(palavras[j:j+3]) for j in range(0, len(palavras), 3)]
        srt_path = f"build/sub_{lang}_{i}.srt"
        with open(srt_path, "w", encoding="utf-8") as sf:
            step = dur / max(len(blocos), 1)
            for idx, b in enumerate(blocos):
                sf.write(f"{idx+1}\n{fmt_time(idx*step)} --> {fmt_time((idx+1)*step)}\n{b.upper()}\n\n")
        cp = f"build/clip_{lang}_{i}.mp4"
        zoom = "zoompan=z='min(zoom+0.0015,1.2)':d=180:s=1080x1920" if ESTILO == "pixar" else "scale=1080:1920"
        txt = c["destaque"].replace("'", "").replace(":", "")
        cor_sub = "&H000000&" if ESTILO == "vermelho" else "&H00FFFF&"
        borda_sub = "&H0000FF&" if ESTILO == "vermelho" else "&H000000&"
        vf = f"{zoom},drawtext=text='{txt}':fontcolor={'black' if ESTILO=='vermelho' else 'white'}:fontsize=100:x=(w-text_w)/2:y=h*0.22:borderw=4:bordercolor={'red' if ESTILO=='vermelho' else 'black'},subtitles={srt_path}:force_style='Alignment=2,MarginV=380,Fontsize=20,Bold=1,PrimaryColour={cor_sub},OutlineColour={borda_sub},Outline=3'"
        subprocess.run(["ffmpeg", "-y", "-loop", "1", "-i", f"build/proc_{i}.jpg", "-i", ap, "-vf", vf, "-c:v", "libx264", "-tune", "stillimage", "-c:a", "aac", "-shortest", "-pix_fmt", "yuv420p", cp], check=True)
        clips.append(f"file 'clip_{lang}_{i}.mp4'")
    open(f"build/list_{lang}.txt", "w").write("\n".join(clips))
    raw_mp4 = f"build/raw_{ESTILO}_{lang}.mp4"
    mp4 = f"build/video_{ESTILO}_{lang}.mp4"
    subprocess.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", f"build/list_{lang}.txt", "-c", "copy", raw_mp4], check=True)
    if bgm_path and os.path.exists(bgm_path):
        subprocess.run(["ffmpeg", "-y", "-i", raw_mp4, "-stream_loop", "-1", "-i", bgm_path, "-filter_complex", "[1:a]volume=0.12[bg];[0:a][bg]amix=inputs=2:duration=first[a]", "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", mp4], check=True)
    else:
        os.replace(raw_mp4, mp4)
    requests.post(f"{tg_url}/sendVideo", data={"chat_id": TG_CHAT, "caption": f"🎬 [{lang}] {d['titulo']}\n{d['hashtags']}"}, files={"video": open(mp4, "rb")})
    if SOCIAL_KEY and len(SOCIAL_KEY) > 10:
        try:
            resp = requests.post(soc_url, headers={"Authorization": f"Apikey {SOCIAL_KEY}"}, data={"title": d["titulo"], "description": d["hashtags"], "platforms": "instagram,tiktok,youtube"}, files={"video": open(mp4, "rb")})
            links.append(f"✅ {lang}: Publicado ({resp.status_code})")
        except Exception as e:
            links.append(f"⚠️ {lang}: {e}")

requests.post(f"{tg_url}/sendMessage", json={"chat_id": TG_CHAT, "text": f"🚀 Lote concluido! Tema: {roteiro['tema_escolhido']}\n" + "\n".join(links)})
