# comfy-wan

Imagem Docker (RunPod) com PyTorch novo (CUDA 13) e ComfyUI já instalados, para gerar imagem e vídeo com o Wan 2.2 5B.
Os modelos (~18 GB) NÃO estão na imagem: baixam em segundos na primeira partida (`preparar.py`).
Sem chaves nem dados de cliente. Imagem: `ghcr.io/<dono>/comfy-wan:latest`.

## Serverless (vídeo: MiniMax H3 e LTX-2.5) — 03/12/2026
`Dockerfile.serverless` gera `ghcr.io/<dono>/comfy-wan:serverless`: ComfyUI + `serverless/handler.py` (atendente do RunPod Serverless).
Modelos no disco de rede (`/runpod-volume/ComfyUI/models`), baixados com `scripts/preparar_video_novo.py h3|ltx|tudo`.
Pedido: `{"input": {"modelo": "h3"|"ltx", "prompt": "...", "imagem": "<base64 opcional>", "largura", "altura", "segundos", "seed"}}` → MP4 em base64.
Fluxos oficiais do Comfy-Org em `serverless/fluxos/`, convertidos na hora por `serverless/converter2.py`.
