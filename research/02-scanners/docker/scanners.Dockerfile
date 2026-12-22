# Deney 2: tarayıcılar, her biri kendi venv'inde, sabit sürüm
FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016
RUN for t in picklescan==1.0.5 modelscan==0.8.8 fickling==0.1.13 modelaudit==0.2.61; do \
      n=${t%%==*}; python -m venv /opt/$n && /opt/$n/bin/pip install --no-cache-dir "$t" \
      && /opt/$n/bin/pip freeze > /opt/$n/freeze.txt; done
WORKDIR /work
