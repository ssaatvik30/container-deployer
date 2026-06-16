# models.py

from pydantic import BaseModel, Field
from typing import Optional

class DeployRequest(BaseModel):
    image_tag: str = Field(
        default="latest",
        description="Docker image tag, e.g. 'v1.2' or 'latest'"
    )
    host_port: int = Field(
        default=8080,
        description="Port to expose on the staging server host"
    )
    container_port: int = Field(
        default=8080,
        description="Port the app listens on inside the container (matches EXPOSE in Dockerfile)"
    )

    model_config = {
        "json_schema_extra": {
            "example": {
                "image_tag": "latest",
                "host_port": 8080,
                "container_port": 8080,
            }
        }
    }


class DeployResponse(BaseModel):
    success: bool
    container_id: Optional[str] = None
    status: Optional[str] = None
    image: Optional[str] = None
    message: str


class StatusResponse(BaseModel):
    success: bool
    container_id: str
    status: Optional[str] = None
    image: Optional[str] = None
    started_at: Optional[str] = None
    message: str


class StopResponse(BaseModel):
    success: bool
    container_id: str
    message: str
