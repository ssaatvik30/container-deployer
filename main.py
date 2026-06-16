# Entry point — run with:  uvicorn main:app --reload
#
# Endpoints:
#   GET  /health              → Is this API alive?
#   POST /deploy              → Transfer files + build + run, return container ID
#   GET  /status/{id}         → Check a container's live status on staging
#   POST /stop/{id}           → Stop a running container on staging

import logging
from fastapi import FastAPI, HTTPException
from models import DeployRequest, DeployResponse, StatusResponse, StopResponse
from deployer import deploy, get_container_status, stop_container
from config import settings

# Logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(name)s  %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)

# App
app = FastAPI(
    title="Container Deploy API",
    description=(
        "Push `./files/` to a staging server, build a Docker image from it, "
        "run the container, and get back the Container ID + status."
    ),
    version="1.0.0",
)


# Routes
@app.get("/health", tags=["Meta"])
def health():
    return {"status": "ok", "staging_host": settings.staging_host}


@app.post("/deploy", response_model=DeployResponse, tags=["Deploy"])
def deploy_to_staging(body: DeployRequest):
    logger.info(
        "Deploy requested → image: %s:%s  ports: %s→%s",
        settings.docker_image_name, body.image_tag,
        body.host_port, body.container_port,
    )

    result = deploy(
        image_tag=body.image_tag,
        host_port=body.host_port,
        container_port=body.container_port,
    )

    if not result["success"]:
        logger.error("Deploy failed: %s", result["message"])
        raise HTTPException(status_code=500, detail=result["message"])

    logger.info("Deploy OK → container: %s", result.get("container_id"))
    return result


@app.get("/status/{container_id}", response_model=StatusResponse, tags=["Deploy"])
def container_status(container_id: str):
    result = get_container_status(container_id)

    if not result["success"]:
        raise HTTPException(status_code=404, detail=result["message"])

    return result


@app.post("/stop/{container_id}", response_model=StopResponse, tags=["Deploy"])
def stop(container_id: str):
    result = stop_container(container_id)

    if not result["success"]:
        raise HTTPException(status_code=500, detail=result["message"])

    return result
