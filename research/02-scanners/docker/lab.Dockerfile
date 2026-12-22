# Deney 2: örnek üretme ve "gerçekten çalışıyor mu" doğrulama ortamı
FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016
RUN pip install --no-cache-dir torch==2.15.0 --index-url https://download.pytorch.org/whl/cpu \
 && pip install --no-cache-dir numpy joblib safetensors gguf jinja2 \
 && pip freeze > /lab_freeze.txt
WORKDIR /work
