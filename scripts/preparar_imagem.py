#!/usr/bin/env python3
"""Roda no pod criado a partir da imagem comfy-wan (ComfyUI em /opt/ComfyUI, modelos no disco /workspace).
Se faltar algum modelo no disco, baixa; liga o ComfyUI. Uso: preparar_imagem.py [wan] [zimage]"""
import os, shutil, subprocess, sys, time, urllib.request
C = "/workspace/ComfyUI"; t0 = time.time()
def pegar(repo, rel, pasta, gb):
    from huggingface_hub import hf_hub_download
    dest = f"{C}/models/{pasta}/{os.path.basename(rel)}"
    if os.path.exists(dest) and os.path.getsize(dest) > gb * 0.95e9: return
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    shutil.move(hf_hub_download(repo_id=repo, filename=rel, local_dir="/workspace/hf"), dest); print("[download]", os.path.basename(rel), flush=True)
try: urllib.request.urlopen("http://127.0.0.1:8188/system_stats", timeout=2)
except Exception:
    subprocess.Popen("cd /opt/ComfyUI && nohup python3 main.py --listen 127.0.0.1 --port 8188 > /root/comfy.log 2>&1 &", shell=True)
modelos = sys.argv[1:] or ["wan"]
if "wan" in modelos:
    R = "Comfy-Org/Wan_2.2_ComfyUI_Repackaged"
    pegar(R, "split_files/diffusion_models/wan2.2_ti2v_5B_fp16.safetensors", "diffusion_models", 10.0)
    pegar(R, "split_files/text_encoders/umt5_xxl_fp8_e4m3fn_scaled.safetensors", "text_encoders", 6.74)
    pegar(R, "split_files/vae/wan2.2_vae.safetensors", "vae", 1.41)
if "zimage" in modelos:
    R = "Comfy-Org/Z-Image-Turbo"
    pegar(R, "split_files/diffusion_models/z_image_turbo_bf16.safetensors", "diffusion_models", 12.31)
    pegar(R, "split_files/text_encoders/qwen_3_4b_fp8_mixed.safetensors", "text_encoders", 5.63)
    pegar(R, "split_files/vae/ae.safetensors", "vae", 0.34)
shutil.rmtree("/workspace/hf", ignore_errors=True)
print(f"[pronto] {time.time()-t0:.0f} s", flush=True)
