
# Container Deploy API

A small FastAPI service that lets you trigger a full deploy to a staging server with a single HTTP call — it transfers your files, builds a Docker image, runs the container, and hands back the Container ID and status.

```
POST /deploy  →  { "container_id": "a3f8c...", "status": "running" }
```

----------

## How it works

```
Dev                                   Staging Server
─────────────────                     ──────────────────────────
 FastAPI (this app)
     │
     │  1. SFTP: upload ./files/  ──►  /opt/deployments/staged-app/
     │                                        │
     │  2. SSH: docker build      ──►  builds image staged-app:latest
     │                                        │
     │  3. SSH: docker run -d     ──►  container starts on :8080
     │                                        │
     │  4. SSH: docker inspect    ◄──  "running"
     │
     └─ returns { container_id, status }
```

----------

## Project layout

```
deploy-api/
├── main.py          ← FastAPI routes
├── deployer.py      ← SSH + file transfer + Docker logic
├── config.py        ← Settings from .env
├── models.py        ← Request/Response shapes (Pydantic)
├── requirements.txt ← Dependencies for THIS deploy API
├── .env.example     ← Copy → .env, fill in your values
│
└── files/           ← What gets deployed to staging
    ├── Dockerfile
    ├── app.py       ← Sample FastAPI app (replace with yours)
    └── requirements.txt
```

----------

## Quick start

### 1. Install dependencies (on your dev machine)

bash

```bash
pip install -r requirements.txt
```

### 2. Configure staging credentials

bash

```bash
vi .env
# Edit .env with your staging server IP, SSH user, and password/key
```

### 3. Make sure Docker is installed on the staging server

bash

```bash
ssh user@staging-host "docker --version"
```

### 4. Start the deploy API

bash

```bash
uvicorn main:app --reload
```

### 5. Trigger a deploy

bash

```bash
curl -X POST http://localhost:8000/deploy \
     -H "Content-Type: application/json" \
     -d '{"image_tag": "latest", "host_port": 8080, "container_port": 8080}'
```

**Response:**

json

```json
{
  "success": true,
  "container_id": "a3f8c1d2e4b5",
  "status": "running",
  "image": "staged-app:latest",
  "message": "Deployed to 192.168.1.100:8080"
}
```

### 6. Check container status later

bash

```bash
curl http://localhost:8000/status/a3f8c1d2e4b5
```

### 7. Stop the container

bash

```bash
curl -X POST http://localhost:8000/stop/a3f8c1d2e4b5
```

----------
## Replacing the sample app

The `files/` folder is what gets shipped to staging. To deploy your own app:

1.  Put your code in `files/`
2.  Update `files/Dockerfile` to match your app's build steps
3.  Update `files/requirements.txt` with your app's dependencies
4.  Call `POST /deploy` — done

----------

