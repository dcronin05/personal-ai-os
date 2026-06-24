FROM ubuntu:24.04

ENV DEBIAN_FRONTEND=noninteractive

# Update apt and install python, pip, and essential build tools
RUN apt-get update && apt-get install -y \
    python3 \
    python3-pip \
    python3-venv \
    curl \
    git \
    jq \
    ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# Set up a virtual environment so we don't conflict with system python
ENV VIRTUAL_ENV=/opt/venv
RUN python3 -m venv $VIRTUAL_ENV
ENV PATH="$VIRTUAL_ENV/bin:$PATH"

# Install the official Google Generative AI SDK (v0.3.0+) and dependencies
RUN pip install --no-cache-dir google-genai requests

# Copy our agent logic and client over
COPY youtrack_agy_server.py /app/youtrack_agy_server.py
COPY youtrack_client.py /app/youtrack_client.py

WORKDIR /app
EXPOSE 8080

CMD ["python3", "-u", "youtrack_agy_server.py"]
