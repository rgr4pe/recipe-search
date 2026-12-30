FROM ghcr.io/astral-sh/uv:python3.13-bookworm-slim
WORKDIR /app
COPY pyproject.toml uv.lock README.md ./
COPY src src
RUN uv sync --frozen --no-dev
ENV HOST=0.0.0.0
EXPOSE 9926
CMD ["uv", "run", "--no-sync", "find-recipes-web"]
