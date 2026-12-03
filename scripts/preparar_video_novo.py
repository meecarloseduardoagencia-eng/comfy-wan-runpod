#!/usr/bin/env python3
"""Roda NO POD: baixa os modelos de vídeo novos para /workspace/ComfyUI/models (disco de rede). Idempotente.
Uso: preparar_video_novo.py h3 | ltx | tudo
- h3  = MiniMax H3 (texto/imagem -> vídeo com áudio), arquivos do fluxo oficial do ComfyUI (video_minimax_h3_*.json), codificador int8. ~55 GB.
       LICENÇA: proibido usar nos EUA, UE, Reino Unido e Coreia -> pod e disco só em data center fora deles (ex.: CA-MTL-1).
       Exibir "MiniMax H3" em produto/serviço comercial que use o modelo (cláusula IV.2).
- ltx = LTX-2.5 22B destilado int8 (texto/imagem -> vídeo com áudio), fluxo oficial video_ltx2_5_*.json. ~45 GB.
       Repositório com aceite (gated): precisa de HF_TOKEN de uma conta que aceitou a licença.
Tamanhos conferidos na API do Hugging Face em 03/12/2026."""
import os, shutil, sys, time
W = "/workspace"; V = f"{W}/venv"; PY = f"{V}/bin/python"; C = f"{W}/ComfyUI"
if os.path.exists(PY) and os.path.abspath(sys.prefix) != os.path.abspath(V): os.execv(PY, [PY] + sys.argv)
from huggingface_hub import hf_hub_download

H3 = [  # (repo, arquivo, pasta do ComfyUI, GB)
    ("Comfy-Org/MiniMax-H3", "diffusion_models/minimax_h3_fl2va_pruned_int8_convrot.safetensors", "diffusion_models", 21.0),
    ("Comfy-Org/MiniMax-H3", "text_encoders/qwen3vl_32b_minimax_h3_int8_convrot.safetensors", "text_encoders", 27.1),  # int8: roda em A40/H100 (nvfp4 é para Blackwell)
    ("Comfy-Org/MiniMax-H3", "vae/minimax_h3_video_vae_int8_convrot.safetensors", "vae", 2.8),
    ("Comfy-Org/MiniMax-H3", "vae/minimax_h3_audio_vae_fp32.safetensors", "vae", 0.6),
    ("Comfy-Org/MiniMax-H3", "loras/minimax_h3_fl2v_turbo_4step_v1.0_768p_comfyui_bf16.safetensors", "loras", 2.0),
    ("lightx2v/Minimax-h3-Turbo", "minimax_h3_fl2v_turbo_8step_v1.0_comfyui_bf16.safetensors", "loras", 2.0),
]
LTX = [
    ("Lightricks/LTX-2.5", "diffusion_models/ltx-2.5-22b-distilled-transformer-comfy-int8-convrot.safetensors", "diffusion_models", 21.5),
    ("Lightricks/LTX-2.5", "text_encoders/gemma4-12b-with-proj-ltx-2.5-comfy-int8-convrot.safetensors", "text_encoders", 15.4),
    ("Comfy-Org/gemma-4", "text_encoders/gemma4_e2b_it_int8_convrot.safetensors", "text_encoders", 5.2),
    ("Lightricks/LTX-2.5", "vae/ltx-2.5-video-vae-bf16.safetensors", "vae", 1.5),
    ("Lightricks/LTX-2.5", "vae/ltx-2.5-audio-vae-bf16.safetensors", "vae", 0.1),
    ("Lightricks/LTX-2.5", "latent_upscale_models/ltx-2.5-latent-spatial-upscaler-x2-bf16-1.0.safetensors", "latent_upscale_models", 1.0),
]
GRUPOS = {"h3": H3, "ltx": LTX, "tudo": H3 + LTX}

def baixar(lista):
    tok = os.environ.get("HF_TOKEN")
    for repo, rel, pasta, gb in lista:
        dest = f"{C}/models/{pasta}/{os.path.basename(rel)}"
        if os.path.exists(dest) and os.path.getsize(dest) > gb * 0.95e9: print("[ok]", os.path.basename(rel), "ja no disco"); continue
        os.makedirs(os.path.dirname(dest), exist_ok=True); t = time.time()
        shutil.move(hf_hub_download(repo_id=repo, filename=rel, local_dir=f"{W}/hf", token=tok), dest)
        print(f"[download] {os.path.basename(rel)} {gb} GB em {time.time()-t:.0f} s", flush=True)
    shutil.rmtree(f"{W}/hf", ignore_errors=True)
    os.system(f"df -h {W} | tail -1")

if __name__ == "__main__":
    g = sys.argv[1] if len(sys.argv) > 1 else ""
    if g not in GRUPOS: print(__doc__); sys.exit(1)
    print(f"baixando {g}: ~{sum(x[3] for x in GRUPOS[g]):.0f} GB", flush=True); baixar(GRUPOS[g])
