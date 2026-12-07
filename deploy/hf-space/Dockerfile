# Serves our SECURITY_REVIEW adapter with the official kit's adapterexec, unmodified, on the
# reference-aware MiniCheck foundation. Built by Hugging Face Spaces (Docker SDK, port 7860).
FROM golang:1.25.7-bookworm AS build
ARG KIT_SHA=702b82c
RUN git clone https://github.com/telegraphprotocol/telegraph-wasm-baseline /kit \
 && cd /kit && git checkout "$KIT_SHA" \
 && CGO_ENABLED=1 go build -o /out/adapterexec ./cmd/adapterexec \
 && bash scripts/download-foundation.sh /out/foundation

FROM debian:bookworm-slim
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates && rm -rf /var/lib/apt/lists/*
COPY --from=build /out /app
COPY SECURITY_REVIEW.safetensors /app/SECURITY_REVIEW.safetensors
ENV FOUNDATION_MODEL_PATH=/app/foundation/foundation.json \
    FOUNDATION_MODEL_HASH=ec915083f2861de46875bfafee1a9c93070d81d71a91cb22689a4adb4705b726 \
    FOUNDATION_MODEL_VERSION=minicheck-deberta-v3-large \
    FOUNDATION_ENGINE_WASM_PATH=/app/foundation/foundation_engine.wasm \
    FOUNDATION_ENGINE_WASM_HASH=7927d9c857e575ac21b3f2a7b6d5b2fa0d1af8f2c8dd68ef75078ff56ef9a5e8
RUN useradd -m -u 1000 user && chown -R user /app
USER user
EXPOSE 7860
CMD ["/app/adapterexec", "--package", "/app/SECURITY_REVIEW.safetensors", "--listen", "0.0.0.0:7860"]
