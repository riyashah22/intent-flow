FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY pyproject.toml ./
COPY agent_observatory ./agent_observatory
RUN pip install --no-cache-dir .
RUN useradd --create-home --uid 10001 agent \
    && mkdir -p /data \
    && chown -R agent:agent /app /data
USER agent
EXPOSE 8000
CMD ["uvicorn", "agent_observatory.main:app", "--host", "0.0.0.0", "--port", "8000"]
