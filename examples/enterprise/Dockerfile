# Build from a dedicated context containing one reviewed MODEL wheel.
FROM python:3.13-slim-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends libstdc++6 \
    && rm -rf /var/lib/apt/lists/*
COPY modellang_core-*.whl /wheels/
RUN python -m pip install --no-cache-dir --only-binary=:all: /wheels/*.whl \
    && python -m pip check
ENV PYTHONDONTWRITEBYTECODE=1
USER 10001:10001
RUN python -c "import z3" && model --version
# The Node.js client appends "sdk" and sends JSON Lines over stdin.
ENTRYPOINT ["model"]
CMD ["sdk"]
