# Deney 2: duyarlılık varyantları (adil kurulum)
FROM sec02-scanners:1
RUN python -m venv /opt/fickling_torch && /opt/fickling_torch/bin/pip install --no-cache-dir \
      torch==2.15.0 torchvision --index-url https://download.pytorch.org/whl/cpu \
 && /opt/fickling_torch/bin/pip install --no-cache-dir "fickling[torch]==0.1.13" \
 && /opt/fickling_torch/bin/pip freeze > /opt/fickling_torch/freeze.txt \
 && python -m venv /opt/modelscan_np1 && /opt/modelscan_np1/bin/pip install --no-cache-dir "modelscan==0.8.8" "numpy<2" \
 && /opt/modelscan_np1/bin/pip freeze > /opt/modelscan_np1/freeze.txt
