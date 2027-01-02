# Build from a dedicated context containing one reviewed MODEL wheel and its hashed runtime export.
FROM python:3.13-slim-bookworm@sha256:e7eb637a371cde6969075753238611dfda78dc9eeea4b5790708ebf4f1addee7
RUN apt-get update && apt-get install -y --no-install-recommends libstdc++6 \
    && rm -rf /var/lib/apt/lists/*
COPY runtime.txt /runtime.txt
RUN python -m pip install --no-cache-dir --only-binary=:all: --require-hashes -r /runtime.txt
COPY modellang_core-*.whl /wheels/
RUN python -m pip install --no-cache-dir --no-index --no-deps /wheels/*.whl \
    && python -m pip check
ENV PYTHONDONTWRITEBYTECODE=1
USER 10001:10001
RUN python -c "import z3" && model --version
# The Node.js client appends "sdk" and sends JSON Lines over stdin.
ENTRYPOINT ["model"]
CMD ["sdk"]
