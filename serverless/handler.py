#!/usr/bin/env python3
"""Atendente do RunPod Serverless: recebe um pedido, roda o fluxo oficial do ComfyUI e devolve o vídeo (MP4 em base64).
Modelos no disco de rede, montado em /runpod-volume (ComfyUI/models). Converte o template na hora com o /object_info do
próprio ComfyUI, então a versão dos nós sempre bate.

Entrada (job["input"]):
  modelo:   "h3" (MiniMax H3) | "ltx" (LTX-2.5)
  prompt:   texto (inglês funciona melhor)
  imagem:   opcional, PNG/JPG em base64 -> imagem para vídeo (sem ela: texto para vídeo)
  largura, altura, segundos, seed, fps: opcionais (padrão do fluxo oficial)
Saída: {"video_b64", "arquivo", "segundos_gerando", "modelo", "modo"}"""
import base64, json, os, random, subprocess, sys, time, urllib.request, urllib.error
import runpod

sys.path.insert(0, "/opt/serverless"); from converter2 import converter; import modelos
C = "http://127.0.0.1:8188"; FLUXOS = "/opt/serverless/fluxos"
# nome da entrada do subgrafo de cada fluxo para cada parâmetro
CAMPOS = {
    ("h3", "t2v"):  {"arq": "video_minimax_h3_t2v", "prompt": "prompt", "largura": "width", "altura": "height", "segundos": "value_1", "seed": "noise_seed"},
    ("h3", "i2v"):  {"arq": "video_minimax_h3_i2v", "prompt": "prompt", "largura": "width", "altura": "height", "segundos": "value_1", "seed": "noise_seed"},
    ("ltx", "t2v"): {"arq": "video_ltx2_5_t2v", "prompt": "text", "segundos": "value_1", "largura": "value_2", "altura": "value_3", "seed": "noise_seed", "fps": "value_4"},
    ("ltx", "i2v"): {"arq": "video_ltx2_5_i2v", "prompt": "value", "segundos": "value_2", "largura": "value_3", "altura": "value_4", "seed": "noise_seed", "fps": "value_5"},
}
OI = None; T_COMFY = None

def req(metodo, caminho, corpo=None, t=60, tipo="application/json"):
    dados = corpo if isinstance(corpo, (bytes, type(None))) else json.dumps(corpo).encode()
    r = urllib.request.Request(C + caminho, data=dados, method=metodo, headers={"Content-Type": tipo})
    with urllib.request.urlopen(r, timeout=t) as x: return json.loads(x.read() or b"{}")

def subir_comfy():
    global OI, T_COMFY; t = time.time()
    subprocess.Popen([sys.executable, "main.py", "--listen", "127.0.0.1", "--port", "8188", "--disable-auto-launch"],
                     cwd="/opt/ComfyUI", stdout=open("/tmp/comfy.log", "a"), stderr=subprocess.STDOUT)
    for _ in range(600):
        try: OI = req("GET", "/object_info"); T_COMFY = round(time.time() - t, 1); return
        except Exception: time.sleep(0.5)
    raise RuntimeError("ComfyUI nao subiu: " + open("/tmp/comfy.log").read()[-2000:])

def enviar_imagem(b64):
    nome = f"entrada_{int(time.time()*1000)}.png"; bnd = "----cc" + str(random.random())[2:]
    corpo = (f"--{bnd}\r\nContent-Disposition: form-data; name=\"image\"; filename=\"{nome}\"\r\nContent-Type: image/png\r\n\r\n").encode() \
        + base64.b64decode(b64) + f"\r\n--{bnd}\r\nContent-Disposition: form-data; name=\"overwrite\"\r\n\r\ntrue\r\n--{bnd}--\r\n".encode()
    return req("POST", "/upload/image", corpo, tipo=f"multipart/form-data; boundary={bnd}")["name"]

def handler(job):
    e = job["input"]; t0 = time.time()
    modelo = e.get("modelo", "ltx"); modo = "i2v" if e.get("imagem") else "t2v"
    cfg = CAMPOS.get((modelo, modo))
    if not cfg: return {"error": f"modelo desconhecido: {modelo}"}
    t_baixar = modelos.garantir(modelo); t1 = time.time()
    ov = {"prefixo": f"video/{modelo}_{modo}_{int(time.time()*1000)}"}  # prefixo único: o ComfyUI não reaproveita o resultado anterior
    if modelo == "h3": ov["clip_name"] = "qwen3vl_32b_minimax_h3_int8_convrot.safetensors"  # int8 roda em A40/H100
    for k in ("prompt", "largura", "altura", "segundos", "seed", "fps"):
        if e.get(k) is not None and k in cfg: ov[cfg[k]] = e[k]
    if modo == "i2v": ov["imagem"] = enviar_imagem(e["imagem"])
    grafo = converter(json.load(open(f"{FLUXOS}/{cfg['arq']}.json")), OI, ov)
    try: pid = req("POST", "/prompt", {"prompt": grafo, "client_id": "serverless"})["prompt_id"]
    except urllib.error.HTTPError as x: return {"error": "fluxo recusado", "detalhe": x.read().decode()[:3000]}
    while True:
        h = req("GET", f"/history/{pid}").get(pid)
        if h and h.get("status", {}).get("completed"): break
        if h and h.get("status", {}).get("status_str") == "error": return {"error": "falhou no ComfyUI", "detalhe": json.dumps(h["status"])[:3000]}
        time.sleep(1)
    for saida in h["outputs"].values():
        for chave in ("videos", "images", "gifs"):
            for arq in saida.get(chave, []):
                cam = os.path.join("/opt/ComfyUI/output", arq.get("subfolder", ""), arq["filename"])
                if cam.endswith(".mp4"):
                    b = open(cam, "rb").read(); os.remove(cam)
                    return {"video_b64": base64.b64encode(b).decode(), "arquivo": arq["filename"], "segundos_gerando": round(time.time() - t1, 1), "segundos_baixando": t_baixar, "segundos_comfy_subir": T_COMFY, "modelo": modelo, "modo": modo}
    return {"error": "sem video na saida", "detalhe": json.dumps(h["outputs"])[:2000]}

if __name__ == "__main__":
    subir_comfy()
    runpod.serverless.start({"handler": handler})
