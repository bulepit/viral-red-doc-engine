import os, json, urllib.request, xml.etree.ElementTree as ET
from openai import OpenAI

client = OpenAI(api_key=os.environ["OPENAI_API_KEY"])

def get_trends(geo="BR"):
    try:
        u = f"https://google.com{geo}"
        req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"})
        root = ET.fromstring(urllib.request.urlopen(req, timeout=10).read())
        return [i.find("title").text for i in root.findall(".//item")[:5]]
    except Exception:
        return ["Tecnologia militar secreta", "Curiosidades historicas chocantes", "Historia de superacao animal"]

def gerar():
    hist = json.load(open("historico_temas.json", encoding="utf-8")) if os.path.exists("historico_temas.json") else []
    tema_in = os.environ.get("TEMA", "AUTO")
    estilo = os.environ.get("ESTILO", "vermelho")
    base = f"Tendencias: {', '.join(get_trends('BR') + get_trends('US'))}. Evite: {', '.join(hist[-15:])}" if (not tema_in or tema_in == "AUTO") else tema_in
    prompt = f"Crie um roteiro viral original 9:16 estilo {estilo} sobre: {base}. Se vermelho: 4 cenas (30s) com numeros gigantes e curiosidades chocantes. Se pixar: 10 cenas (60s) historia emocionante estilo animacao 3D Pixar. Retorne APENAS JSON valido: {{\"tema_escolhido\": \"...\", \"pt-BR\": {{\"titulo\": \"...\", \"hashtags\": \"#viral\", \"cenas\": [{{\"texto\": \"narracao em portugues do Brasil\", \"destaque\": \"...\", \"visual_en\": \"...\"}}]}}, \"es\": {{\"titulo\": \"...\", \"hashtags\": \"#viral\", \"cenas\": [{{\"texto\": \"narracion en espanol\", \"destaque\": \"...\", \"visual_en\": \"...\"}}]}}, \"en\": {{\"titulo\": \"...\", \"hashtags\": \"#viral\", \"cenas\": [{{\"texto\": \"narration in english\", \"destaque\": \"...\", \"visual_en\": \"...\"}}]}}}}"
    res = client.chat.completions.create(model="gpt-4o-mini", messages=[{"role": "user", "content": prompt}], response_format={"type": "json_object"})
    dados = json.loads(res.choices[0].message.content)
    hist.append(dados.get("tema_escolhido", tema_in))
    json.dump(hist[-50:], open("historico_temas.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    json.dump(dados, open("roteiro_atual.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)

if __name__ == "__main__":
    gerar()

