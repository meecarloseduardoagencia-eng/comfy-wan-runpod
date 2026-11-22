#!/usr/bin/env python3
"""Roda DENTRO do pod. Lê jobs.json e executa em sequência no ComfyUI (Wan 2.2 5B):
  {"tipo":"imagem","prompt","w","h","steps","saida"}  -> PNG (1 quadro)
  {"tipo":"video","prompt","w","h","length","steps","primeiro_quadro"(opcional),"saida"} -> MP4 (24 fps)
'saida' e 'primeiro_quadro' são nomes de arquivo em /root/saida/. Imprime 'FEITO <saida> <segundos>' por job."""
import json, os, random, shutil, subprocess, sys, time, urllib.request, urllib.error, glob
OUT = "/root/saida"; C = os.environ.get("COMFY_DIR", "/root/work/ComfyUI"); os.makedirs(OUT, exist_ok=True)
NEG = "色调艳丽，过曝，静态，细节模糊不清，字幕，风格，作品，画作，画面，静止，整体发灰，最差质量，低质量，JPEG压缩残留，丑陋的，残缺的，多余的手指，画得不好的手部，画得不好的脸部，畸形的，毁容的，形态畸形的肢体，手指融合，静止不动的画面，杂乱的背景，三条腿，背景人很多，倒着走, text, watermark, logo, subtitles"
def req(m, p, b=None):
    r = urllib.request.Request("http://127.0.0.1:8188" + p, method=m, data=json.dumps(b).encode() if b else None, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(r, timeout=60) as x: return json.loads(x.read())
    except urllib.error.HTTPError as e: print("HTTP", e.code, e.read().decode()[:1500]); sys.exit(2)
def fluxo_zimage(j):
    """Z-Image Turbo (Tongyi-MAI, Apache 2.0): 8 passos, cfg 1. Fluxo oficial do ComfyUI (template image_z_image_turbo)."""
    w, h = j.get("w", 1280), j.get("h", 720)
    wf = {
     "1": {"class_type": "UNETLoader", "inputs": {"unet_name": "z_image_turbo_bf16.safetensors", "weight_dtype": "default"}},
     "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": "qwen_3_4b_fp8_mixed.safetensors", "type": "lumina2", "device": "default"}},
     "3": {"class_type": "VAELoader", "inputs": {"vae_name": "ae.safetensors"}},
     "4": {"class_type": "ModelSamplingAuraFlow", "inputs": {"model": ["1", 0], "shift": 3}},
     "5": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["2", 0], "text": j["prompt"]}},
     "6": {"class_type": "ConditioningZeroOut", "inputs": {"conditioning": ["5", 0]}},
     "7": {"class_type": "EmptySD3LatentImage", "inputs": {"width": w, "height": h, "batch_size": 1}},
     "8": {"class_type": "KSampler", "inputs": {"model": ["4", 0], "positive": ["5", 0], "negative": ["6", 0], "latent_image": ["7", 0],
            "seed": j.get("seed", random.randint(1, 2**31)), "steps": j.get("steps", 8), "cfg": 1.0, "sampler_name": "res_multistep", "scheduler": "simple", "denoise": 1}},
     "9": {"class_type": "VAEDecode", "inputs": {"samples": ["8", 0], "vae": ["3", 0]}},
    }
    pref = "job_" + os.path.splitext(os.path.basename(j["saida"]))[0]
    wf["10"] = {"class_type": "SaveImage", "inputs": {"images": ["9", 0], "filename_prefix": f"saida/{pref}"}}
    return wf, pref
def fluxo(j):
    video = j["tipo"] == "video"; w, h = j.get("w", 1280), j.get("h", 704)
    lat = {"vae": ["39", 0], "width": w, "height": h, "length": j.get("length", 121 if video else 1), "batch_size": 1}
    wf = {
     "37": {"class_type": "UNETLoader", "inputs": {"unet_name": "wan2.2_ti2v_5B_fp16.safetensors", "weight_dtype": "default"}},
     "38": {"class_type": "CLIPLoader", "inputs": {"clip_name": "umt5_xxl_fp8_e4m3fn_scaled.safetensors", "type": "wan", "device": "default"}},
     "39": {"class_type": "VAELoader", "inputs": {"vae_name": "wan2.2_vae.safetensors"}},
     "48": {"class_type": "ModelSamplingSD3", "inputs": {"model": ["37", 0], "shift": 8}},
     "6": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["38", 0], "text": j["prompt"]}},
     "7": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["38", 0], "text": NEG}},
     "3": {"class_type": "KSampler", "inputs": {"model": ["48", 0], "positive": ["6", 0], "negative": ["7", 0], "latent_image": ["55", 0],
            "seed": j.get("seed", random.randint(1, 2**31)), "steps": j.get("steps", 20), "cfg": 5, "sampler_name": "uni_pc", "scheduler": "simple", "denoise": 1}},
     "8": {"class_type": "VAEDecode", "inputs": {"samples": ["3", 0], "vae": ["39", 0]}},
    }
    pref = "job_" + os.path.splitext(os.path.basename(j["saida"]))[0]
    if j.get("primeiro_quadro"):
        shutil.copy(f"{OUT}/{j['primeiro_quadro']}", f"{C}/input/{j['primeiro_quadro']}")
        wf["60"] = {"class_type": "LoadImage", "inputs": {"image": j["primeiro_quadro"]}}
        wf["61"] = {"class_type": "ImageScale", "inputs": {"image": ["60", 0], "upscale_method": "lanczos", "width": w, "height": h, "crop": "center"}}
        lat["start_image"] = ["61", 0]
    wf["55"] = {"class_type": "Wan22ImageToVideoLatent", "inputs": lat}
    if video:
        wf["57"] = {"class_type": "CreateVideo", "inputs": {"images": ["8", 0], "fps": 24}}
        wf["58"] = {"class_type": "SaveVideo", "inputs": {"video": ["57", 0], "filename_prefix": f"saida/{pref}", "format": "auto", "codec": "auto"}}
    else:
        wf["58"] = {"class_type": "SaveImage", "inputs": {"images": ["8", 0], "filename_prefix": f"saida/{pref}"}}
    return wf, pref
for j in json.load(open(sys.argv[1])):
    t0 = time.time(); wf, pref = (fluxo_zimage(j) if j["tipo"] == "zimage" else fluxo(j))
    pid = req("POST", "/prompt", {"prompt": wf, "client_id": "cc"})["prompt_id"]
    while True:
        h = req("GET", f"/history/{pid}")
        if pid in h:
            st = h[pid].get("status", {})
            if st.get("status_str") == "error": print("ERRO:", json.dumps(st)[:1500]); sys.exit(3)
            if st.get("completed") or h[pid].get("outputs"): break
        time.sleep(4)
    achados = sorted(glob.glob(f"{C}/output/saida/{pref}_*"))
    if not achados: print("ERRO: saida nao encontrada", pref); sys.exit(4)
    shutil.copy(achados[-1], f"{OUT}/{j['saida']}")
    print(f"FEITO {j['saida']} {time.time()-t0:.0f}s", flush=True)
