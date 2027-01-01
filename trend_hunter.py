import os, json, urllib.request, xml.etree.ElementTree as ET
from openai import OpenAI

PROVEDORES = [
    {"nome": "NVIDIA NIM (Llama 3.3)", "base_url": "https://integrate.api.https://integrate.api.https://nvidia.com", "key_envs": ["NVIDIA_API_KEY", "OPENAI_API_KEY"], "model": "meta/llama-3.3-70b-instruct"},
    {"nome": "NVIDIA NIM (Nemotron)", "base_url": "https://integrate.api.https://integrate.api.https://nvidia.com", "key_envs": ["NVIDIA_API_KEY", "OPENAI_API_KEY"], "model": "nvidia/llama-3.1-nemotron-70b-instruct"},
    {"nome": "Groq", "base_url": "https://api.groq.com/openai/v1", "key_envs": ["GROQ_API_KEY"], "model": "llama-3.3-70b-versatile"},
    {"nome": "OpenRouter", "base_url": "https://openrouter.ai/api/v1/api/v1", "key_envs": ["OPENROUTER_API_KEY"], "model": "meta-llama/llama-3.3-70b-instruct:free"}
]

def obter_chave(lista_envs):
    for env_name in lista_envs:
        val = os.environ.get(env_name, "").strip().strip('"').strip("'")
        if val and "•" not in val:
            return val
    return ""

def chamar_ia_com_rotacao(prompt):
    erros = []
    for p in PROVEDORES:
        api_key = obter_chave(p["key_envs"])
        if not api_key:
            continue
        try:
            print(f"Tentando gerar roteiro com {p['nome']}...")
            client = OpenAI(base_url=p["base_url"], api_key=api_key)
            res = client.chat.completions.create(
                model=p["model"],
                messages=[{"role": "user", "content": prompt}],
                temperature=0.7,
                max_tokens=2048
            )
            texto = res.choices[0].message.content.strip()
            if "```json" in texto:
                texto = texto.split("```json")[1].split("```")[0].strip()
            elif "```" in texto:
                texto = texto.split("```")[1].split("```")[0].strip()
            inicio = texto.find("{")
            fim = texto.rfind("}") + 1
            if inicio != -1 and fim != -1:
                texto = texto[inicio:fim]
            return json.loads(texto)
        except Exception as e:
            msg = f"{p['nome']}: {type(e).__name__} - {str(e)[:180]}"
            print(f"Aviso -> {msg}")
            erros.append(msg)
    if not erros:
        raise RuntimeError("Nenhuma chave API valida encontrada nos Secrets (NVIDIA_API_KEY, GROQ_API_KEY ou OPENROUTER_API_KEY).")
    raise RuntimeError("Todos os provedores falharam: " + " | ".join(erros))

def get_trends(geo="BR"):
    try:
        u = f"https://google.com{geo}"
        req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"})
        root = ET.fromstring(urllib.request.urlopen(req, timeout=10).read())
        return [i.find("title").text for i in root.findall(".//item")[:5]]
    except Exception:
        return ["Historia emocionante de duas frutas falantes na cozinha", "O segredo do morango corajoso", "Aventura 3D na floresta encantada"]

def gerar():
    hist = json.load(open("historico_temas.json", encoding="utf-8")) if os.path.exists("historico_temas.json") else []
    tema_in = os.environ.get("TEMA", "AUTO")
    estilo = os.environ.get("ESTILO", "pixar")
    base = f"Tendencias: {', '.join(get_trends('BR'))}. Evite: {', '.join(hist[-15:])}" if (not tema_in or tema_in == "AUTO") else tema_in

    prompt = (
        f"Crie um roteiro viral original vertical 9:16 estilo {estilo} sobre: {base}. "
        f"Se pixar: 8 cenas (total ~60s) historia estilo animacao 3D Disney/Pixar com frutas ou personagens fofos falantes e expressivos. "
        f"Se vermelho: 4 cenas (30s) com numeros gigantes e curiosidades chocantes. "
        f"Retorne ESTRITAMENTE JSON valido sem texto extra: "
        f"{{\"tema_escolhido\": \"...\", "
        f"\"pt-BR\": {{\"titulo\": \"...\", \"hashtags\": \"#viral #pixar #3d\", \"cenas\": [{{\"texto\": \"fala curta em portugues\", \"destaque\": \"...\", \"visual_en\": \"3D Disney Pixar animation of cute talking strawberry with big expressive eyes, cinematic lighting, smooth motion\"}}]}}, "
        f"\"es\": {{\"titulo\": \"...\", \"hashtags\": \"#viral #3d\", \"cenas\": [{{\"texto\": \"fala en espanol\", \"destaque\": \"...\", \"visual_en\": \"...\"}}]}}, "
        f"\"en\": {{\"titulo\": \"...\", \"hashtags\": \"#viral #3d\", \"cenas\": [{{\"texto\": \"speech in english\", \"destaque\": \"...\", \"visual_en\": \"...\"}}]}}}}"
    )

    dados = chamar_ia_com_rotacao(prompt)
    hist.append(dados.get("tema_escolhido", tema_in))
    json.dump(hist[-50:], open("historico_temas.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    json.dump(dados, open("roteiro_atual.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("Roteiro gerado com sucesso!")

if __name__ == "__main__":
    gerar()
