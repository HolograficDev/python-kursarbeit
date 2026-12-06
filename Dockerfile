FROM python:3.12-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
WORKDIR /app

FROM base AS test
COPY requirements-dev.txt .
RUN pip install --no-cache-dir -r requirements-dev.txt
COPY . .
CMD ["python", "-m", "pytest", "-q"]

FROM base AS runtime
RUN apt-get update && apt-get install -y --no-install-recommends \
        libgl1 libegl1 libglib2.0-0 libdbus-1-3 libfontconfig1 \
        libxkbcommon0 libxkbcommon-x11-0 libxcb-cursor0 libxcb-icccm4 \
        libxcb-image0 libxcb-keysyms1 libxcb-randr0 libxcb-render-util0 \
        libxcb-shape0 libxcb-xinerama0 libxcb-xkb1 fonts-dejavu-core \
        xvfb x11vnc novnc websockify supervisor \
    && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY markov_lab ./markov_lab
COPY docker/supervisord.conf /etc/supervisor/conf.d/markov.conf
ENV DISPLAY=:99 \
    QT_QPA_PLATFORM=xcb \
    XDG_RUNTIME_DIR=/tmp/runtime-root \
    MARKOV_DATA_DIR=/data
RUN mkdir -p /data /tmp/runtime-root && chmod 700 /tmp/runtime-root
VOLUME ["/data"]
EXPOSE 6080
CMD ["supervisord", "-n", "-c", "/etc/supervisor/conf.d/markov.conf"]
