"""Baixa do Hugging Face, na partida do worker, só os arquivos do modelo pedido, direto para /opt/ComfyUI/models (disco local).
Se o worker tiver o disco de rede montado com o arquivo, usa de lá (extra_model_paths) e não baixa. Criado em 03/12/2026."""
import os, time
from concurrent.futures import ThreadPoolExecutor
from huggingface_hub import hf_hub_download
M = "/opt/ComfyUI/models"; VOL = "/runpod-volume/ComfyUI/models"
ARQ = {  # (repo, arquivo, pasta do ComfyUI, GB) — mesmos arquivos de scripts/preparar_video_novo.py
 "h3": [("Comfy-Org/MiniMax-H3", "diffusion_models/minimax_h3_fl2va_pruned_int8_convrot.safetensors", "diffusion_models", 21.0),
        ("Comfy-Org/MiniMax-H3", "text_encoders/qwen3vl_32b_minimax_h3_int8_convrot.safetensors", "text_encoders", 27.1),
        ("Comfy-Org/MiniMax-H3", "vae/minimax_h3_video_vae_int8_convrot.safetensors", "vae", 2.8),
        ("Comfy-Org/MiniMax-H3", "vae/minimax_h3_audio_vae_fp32.safetensors", "vae", 0.6),
        ("Comfy-Org/MiniMax-H3", "loras/minimax_h3_fl2v_turbo_4step_v1.0_768p_comfyui_bf16.safetensors", "loras", 2.0),
        ("lightx2v/Minimax-h3-Turbo", "minimax_h3_fl2v_turbo_8step_v1.0_comfyui_bf16.safetensors", "loras", 2.0)],
 "ltx": [("Lightricks/LTX-2.5", "diffusion_models/ltx-2.5-22b-distilled-transformer-comfy-int8-convrot.safetensors", "diffusion_models", 21.5),
         ("Lightricks/LTX-2.5", "text_encoders/gemma4-12b-with-proj-ltx-2.5-comfy-int8-convrot.safetensors", "text_encoders", 15.4),
         ("Comfy-Org/gemma-4", "text_encoders/gemma4_e2b_it_int8_convrot.safetensors", "text_encoders", 5.2),
         ("Lightricks/LTX-2.5", "vae/ltx-2.5-video-vae-bf16.safetensors", "vae", 1.5),
         ("Lightricks/LTX-2.5", "vae/ltx-2.5-audio-vae-bf16.safetensors", "vae", 0.1),
         ("Lightricks/LTX-2.5", "latent_upscale_models/ltx-2.5-latent-spatial-upscaler-x2-bf16-1.0.safetensors", "latent_upscale_models", 1.0)],
}

def _um(item):
    repo, rel, pasta, gb = item; nome = os.path.basename(rel); dest = f"{M}/{pasta}/{nome}"
    for c in (dest, f"{VOL}/{pasta}/{nome}"):
        if os.path.exists(c) and os.path.getsize(c) > gb * 0.95e9: return 0.0
    os.makedirs(f"{M}/{pasta}", exist_ok=True); t = time.time()
    p = hf_hub_download(repo_id=repo, filename=rel, local_dir="/opt/hf", token=os.environ.get("HF_TOKEN") or None)
    os.replace(p, dest); return time.time() - t

def garantir(modelo):
    """Garante os arquivos do modelo no disco local; devolve os segundos gastos baixando (0 se já estavam)."""
    t = time.time()
    with ThreadPoolExecutor(6) as ex: gastos = list(ex.map(_um, ARQ[modelo]))
    return round(time.time() - t, 1) if any(gastos) else 0.0
