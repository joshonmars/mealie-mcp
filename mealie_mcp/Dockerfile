# Pinned here rather than via build.yaml, which the Supervisor may override
# with its own Python-less base image. Multi-arch, so it pulls arm64 on the Green.
FROM python:3.12-alpine3.21

# Upstream Mealie MCP server (MIT licence, Robert Diao), pinned to a reviewed commit.
ARG UPSTREAM_REPO=https://github.com/rldiao/mealie-mcp-server
ARG UPSTREAM_COMMIT=35b629f473268ad02044d12e54962c33808b4e6e

RUN apk add --no-cache tailscale ca-certificates

ADD ${UPSTREAM_REPO}/archive/${UPSTREAM_COMMIT}.tar.gz /tmp/upstream.tar.gz
RUN mkdir -p /opt/upstream \
    && tar -xzf /tmp/upstream.tar.gz -C /opt/upstream --strip-components=1 \
    && rm /tmp/upstream.tar.gz

# Same dependency set as upstream's pyproject, with mcp pinned to the version in its lock file.
RUN pip install --no-cache-dir \
        "mcp[cli]==1.30.0" \
        "httpx>=0.28.1" \
        "pydantic>=2.11.3" \
        "python-dotenv>=1.1.0"

COPY launcher.py /opt/launcher.py

ENV PYTHONPATH=/opt/upstream/src \
    PYTHONUNBUFFERED=1

CMD ["python", "/opt/launcher.py"]
