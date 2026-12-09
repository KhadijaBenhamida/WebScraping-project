# Hidden API Finder in a container: the web interface, the demo shop and a headless Chromium for layer 3.
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 \
    UI_BIND=0.0.0.0 UI_NO_BROWSER=1 APIFINDER_NO_SANDBOX=1

# Chromium + its driver (layers 3 and 4 need a real browser, the rest does not)
RUN apt-get update \
 && apt-get install -y --no-install-recommends chromium chromium-driver fonts-liberation \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY pyproject.toml requirements.txt README.md ./
COPY finder ./finder
COPY demo ./demo
RUN pip install .

# not root: a browser should not run as root, and the tool never needs it
RUN useradd --create-home finder
USER finder

EXPOSE 8900
# The interface (8900) and the demo shop (8800) both start here. Use the CLI with: docker run --rm IMAGE apifinder URL --needle VALUE
CMD ["python", "-m", "demo.ui"]
