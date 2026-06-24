FROM python:3.11-slim
WORKDIR /workspace
COPY app/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app/ app/
ENV PYTHONPATH=/workspace
CMD ["python3", "app/mcp_server.py"]
