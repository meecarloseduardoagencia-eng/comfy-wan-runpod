# Imagem para gerar imagem/vídeo no ComfyUI (RunPod): PyTorch novo (CUDA 13) + ComfyUI já instalados no disco LOCAL do pod.
# Os modelos NÃO ficam na imagem: vêm do disco de rede montado em /workspace (extra_model_paths.yaml).
# Só software público, sem chaves.
FROM runpod/pytorch:2.4.0-py3.11-cuda12.4.1-devel-ubuntu22.04
ENV PIP_NO_CACHE_DIR=1 PIP_ROOT_USER_ACTION=ignore
RUN pip install -U torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu130
RUN git clone --depth 1 https://github.com/comfyanonymous/ComfyUI.git /opt/ComfyUI \
 && pip install -r /opt/ComfyUI/requirements.txt \
 && pip install -U huggingface_hub runpod \
 && python3 -c "import torch; v=torch.__version__; print('torch', v); assert 'cu130' in v, v" \
 && git -C /opt/ComfyUI rev-parse HEAD > /opt/COMFYUI_COMMIT
COPY extra_model_paths.yaml /opt/ComfyUI/extra_model_paths.yaml
COPY scripts/ /root/
