# Build from a dedicated context containing one reviewed MODEL wheel and its hashed runtime export.
FROM python:3.13-slim-trixie@sha256:8ecf205d1da0963036b80808e1d91b2a92c6eb305ecf9e663b5b4934e33d0f1f

# The pinned base includes libstdc++6 for Z3. Keep build inputs out of image layers.
RUN --mount=type=bind,source=runtime.txt,target=/runtime.txt \
    python -m pip install --no-cache-dir --only-binary=:all: --require-hashes -r /runtime.txt
RUN --network=none --mount=type=bind,target=/wheels \
    python -m pip install --no-cache-dir --no-index --no-deps /wheels/modellang_core-*.whl \
    && python -m pip check \
    && python -m pip uninstall -y pip \
    && rm -rf /usr/local/lib/python3.13/ensurepip
ENV PYTHONDONTWRITEBYTECODE=1
USER 10001:10001
RUN python -c "import z3" && model --version

# The Node.js client appends "sdk" and sends JSON Lines over stdin.
ENTRYPOINT ["model"]
CMD ["sdk"]
