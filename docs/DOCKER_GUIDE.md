# Docker Deployment Guide - Sapphire Wellness Coach

This guide explains how to build and run the Sapphire Wellness Coach using Docker.

## Prerequisites

1. **Docker** installed on your system
   - Download from: https://www.docker.com/get-started
   - Verify: `docker --version`

2. **Docker Compose** (usually included with Docker Desktop)
   - Verify: `docker-compose --version`

3. **OpenAI API Key** — required to start the service
   - Obtain from https://platform.openai.com/api-keys

4. **Knowledge Agent** (optional, for general wellness queries)
   - Should be running at `http://localhost:10001`

## Quick Start

### Option 1: Using Docker Compose (Recommended)

```bash
# Build and start the service
docker-compose up -d

# View logs
docker-compose logs -f

# Stop the service
docker-compose down
```

### Option 2: Using Docker CLI

```bash
# Build the image
docker build -t sapphire-wellness-coach .

# Run the container
docker run -d \
  --name wellness-coach \
  -p 8005:8005 \
  -e OPENAI_API_KEY=sk-your-key-here \
  -e OPENAI_MODEL=gpt-4o-mini \
  -e KNOWLEDGE_AGENT_URL=http://host.docker.internal:10001 \
  --add-host=host.docker.internal:host-gateway \
  sapphire-wellness-coach

# View logs
docker logs -f wellness-coach

# Stop the container
docker stop wellness-coach
docker rm wellness-coach
```

## Configuration

### Environment Variables

Configure the application by setting environment variables in `docker-compose.yml`:

```yaml
environment:
  # OpenAI Configuration (required)
  - OPENAI_API_KEY=sk-your-key-here
  - OPENAI_MODEL=gpt-4o-mini
  
  # API Configuration
  - API_HOST=0.0.0.0
  - API_PORT=8005
  
  # CORS Configuration
  - FRONTEND_URL=http://localhost:5173
  
  # Knowledge Agent Configuration
  - KNOWLEDGE_AGENT_URL=http://host.docker.internal:10001
```

### Accessing Host Services

The container needs to access services running on your host machine (Knowledge Agent).

**Windows/Mac:**
- Use `host.docker.internal` (already configured in docker-compose.yml)

**Linux:**
- Uncomment `network_mode: host` in docker-compose.yml
- OR use `--network=host` with docker run

## Verify Deployment

### 1. Check Container Status
```bash
docker-compose ps
```

### 2. Health Check
```bash
curl http://localhost:8004/health
```

Expected response:
```json
{
  "status": "healthy",
  "llm_provider": "OpenAI",
  "model": "gpt-4o-mini"
}
```

### 3. Test Chat Endpoint
```bash
curl -X POST http://localhost:8004/api/wellness-coach/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "Hello!", "history": []}'
```

### 4. View API Documentation
Open in browser: http://localhost:8004/docs

## Troubleshooting

### Container won't start

**Check logs:**
```bash
docker-compose logs wellness-coach
```

**Common issues:**
1. Port 8004 already in use
   - Change port in docker-compose.yml: `"8005:8004"`

2. Missing OpenAI API key
   - Set `OPENAI_API_KEY` in your `docker-compose.yml` or via `--env` flag
   - Verify with: `docker inspect wellness-coach | grep OPENAI_API_KEY`

### Cannot access host services

**Windows/Mac:**
```bash
# Test from inside container
docker exec wellness-coach curl http://host.docker.internal:11434/api/tags
```

**Linux:**
```bash
# Use host network mode
docker run --network=host ...
```

### Out of memory

**Increase Docker memory:**
- Docker Desktop → Settings → Resources → Memory
- Recommended: 4GB minimum

## Development

### Rebuild after code changes

```bash
# Rebuild and restart
docker-compose up -d --build

# Or with Docker CLI
docker build -t sapphire-wellness-coach .
docker stop wellness-coach
docker rm wellness-coach
docker run -d ... sapphire-wellness-coach
```

### Debug mode

```bash
# Run with interactive shell
docker run -it --rm \
  -p 8005:8005 \
  -e OPENAI_API_KEY=sk-your-key-here \
  --add-host=host.docker.internal:host-gateway \
  sapphire-wellness-coach \
  /bin/bash
```

## Production Deployment

### Security Considerations

1. **Use secrets for sensitive data:**
   ```yaml
   secrets:
     openai_api_key:
       external: true
   ```

2. **Enable HTTPS:**
   - Use a reverse proxy (nginx, traefik)
   - Configure SSL certificates

3. **Limit resources:**
   ```yaml
   deploy:
     resources:
       limits:
         cpus: '2'
         memory: 4G
   ```

4. **Use specific image tags:**
   ```dockerfile
   FROM python:3.11.7-slim
   ```

### Multi-stage Build (Optional)

For smaller images, use multi-stage builds:

```dockerfile
# Builder stage
FROM python:3.11-slim as builder
WORKDIR /app
COPY requirements.txt .
RUN pip install --user --no-cache-dir -r requirements.txt

# Runtime stage
FROM python:3.11-slim
WORKDIR /app
COPY --from=builder /root/.local /root/.local
COPY . .
ENV PATH=/root/.local/bin:$PATH
CMD ["python", "main.py"]
```

## Monitoring

### View real-time logs
```bash
docker-compose logs -f wellness-coach
```

### Container stats
```bash
docker stats wellness-coach
```

### Health checks
```bash
docker inspect wellness-coach | grep -A 10 Health
```

## Cleanup

### Remove containers and images
```bash
# Stop and remove containers
docker-compose down

# Remove images
docker rmi sapphire-wellness-coach

# Remove all unused images
docker image prune -a
```

## Support

For issues or questions:
- Check logs: `docker-compose logs`
- Verify OpenAI key: set `OPENAI_API_KEY` in environment
- Check Docker docs: https://docs.docker.com/

---

**Note:** Ensure the Knowledge Agent is running on your host machine before starting the Docker container.