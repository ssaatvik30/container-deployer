# This module does the real work:
#   1. Open an SSH connection to the staging server
#   2. Transfer ./files/ over SFTP
#   3. docker build  →  docker run
#   4. Return container ID + status

import logging
from pathlib import Path
import paramiko
from config import settings

logger = logging.getLogger(__name__)

LOCAL_FILES_DIR = Path(__file__).parent / "files"

# SSH
def _get_ssh_client() -> paramiko.SSHClient:
    client = paramiko.SSHClient()

    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())

    connect_kwargs: dict = {
        "hostname": settings.staging_host,
        "port":     settings.staging_port,
        "username": settings.staging_user,
        "timeout":  30,
    }

    if settings.staging_key_path:
        connect_kwargs["key_filename"] = settings.staging_key_path
        logger.info("SSH → using key-based auth")
    else:
        connect_kwargs["password"] = settings.staging_password
        logger.info("SSH → using password auth")

    client.connect(**connect_kwargs)
    return client


def _run(ssh: paramiko.SSHClient, command: str) -> tuple[str, str, int]:
    logger.debug("remote$ %s", command)
    _, stdout, stderr = ssh.exec_command(command)
    exit_code = stdout.channel.recv_exit_status()
    out = stdout.read().decode("utf-8").strip()
    err = stderr.read().decode("utf-8").strip()

    if exit_code != 0 and err:
        logger.warning("stderr: %s", err)

    return out, err, exit_code


# Transfer
def _upload_directory(ssh: paramiko.SSHClient, local_dir: Path, remote_dir: str) -> None:
    sftp = ssh.open_sftp()
    logger.info("Uploading %s → %s", local_dir, remote_dir)

    for item in sorted(local_dir.rglob("*")):
        relative   = item.relative_to(local_dir)                     # e.g. subdir/app.py
        remote_path = f"{remote_dir}/{relative}".replace("\\", "/")  # posix path on Linux

        if item.is_dir():
            try:
                sftp.mkdir(remote_path)
            except IOError:
                pass   # already exists — that's fine

        elif item.is_file():
            sftp.put(str(item), remote_path)
            logger.debug("  ✓ %s", relative)

    sftp.close()
    logger.info("Upload complete")


# API
def deploy(
    image_tag:      str = "latest",
    host_port:      int = 8080,
    container_port: int = 8080,
) -> dict:
    image_name     = settings.docker_image_name
    image_full     = f"{image_name}:{image_tag}"          # e.g. staged-app:latest
    container_name = image_name                           # keep it predictable
    remote_dir     = f"{settings.remote_deploy_path}/{image_name}"

    if not LOCAL_FILES_DIR.is_dir():
        return {
            "success": False,
            "message": f"Local files directory not found: {LOCAL_FILES_DIR}",
        }

    # Connect
    try:
        ssh = _get_ssh_client()
    except Exception as exc:
        return {"success": False, "message": f"SSH connection failed: {exc}"}

    try:
        # Ensure remote dir exists
        _run(ssh, f"mkdir -p {remote_dir}")

        # Upload files
        _upload_directory(ssh, LOCAL_FILES_DIR, remote_dir)

        # Build image
        logger.info("Building %s", image_full)
        out, _, code = _run(ssh, f"docker build -t {image_full} {remote_dir} 2>&1")
        if code != 0:
            return {"success": False, "message": f"docker build failed:\n{out}"}

        logger.info("Build OK")

        # Tear down old container (ignore errors if it doesn't exist) ─
        logger.info("Removing old container '%s' (if any)", container_name)
        _run(ssh, f"docker stop {container_name} 2>/dev/null || true")
        _run(ssh, f"docker rm   {container_name} 2>/dev/null || true")

        # Run new container
        run_cmd = (
            f"docker run -d"
            f" --name {container_name}"
            f" -p {host_port}:{container_port}"
            f" --restart unless-stopped"
            f" {image_full}"
        )
        logger.info("Running: %s", run_cmd)
        out, err, code = _run(ssh, run_cmd)

        if code != 0:
            return {"success": False, "message": f"docker run failed:\n{err}"}

        container_id = out[:12]

        # Verify it's running
        status_out, _, _ = _run(
            ssh,
            f"docker inspect --format='{{{{.State.Status}}}}' {container_id}",
        )

        logger.info("Container %s → %s", container_id, status_out)

        return {
            "success":      True,
            "container_id": container_id,
            "status":       status_out,
            "image":        image_full,
            "message":      f"Deployed to {settings.staging_host}:{host_port}",
        }

    except Exception as exc:
        logger.exception("Unexpected deploy error")
        return {"success": False, "message": f"Unexpected error: {exc}"}

    finally:
        ssh.close()   # always release the connection


def get_container_status(container_id: str) -> dict:
    """
    SSH in and inspect a single container.
    Uses --format to pull just the fields we need (avoids parsing full JSON).
    """
    try:
        ssh = _get_ssh_client()
    except Exception as exc:
        return {
            "success": False, "container_id": container_id,
            "message": f"SSH failed: {exc}",
        }

    try:
        fmt = "{{.State.Status}}|{{.Config.Image}}|{{.State.StartedAt}}"
        out, _, code = _run(ssh, f"docker inspect --format='{fmt}' {container_id}")

        if code != 0:
            return {
                "success": False, "container_id": container_id,
                "message": "Container not found",
            }

        parts = out.split("|")
        return {
            "success":      True,
            "container_id": container_id,
            "status":       parts[0] if len(parts) > 0 else "unknown",
            "image":        parts[1] if len(parts) > 1 else "unknown",
            "started_at":   parts[2] if len(parts) > 2 else "unknown",
            "message":      "OK",
        }
    finally:
        ssh.close()


def stop_container(container_id: str) -> dict:
    try:
        ssh = _get_ssh_client()
    except Exception as exc:
        return {"success": False, "container_id": container_id, "message": f"SSH failed: {exc}"}

    try:
        _, err, code = _run(ssh, f"docker stop {container_id}")
        if code != 0:
            return {
                "success": False, "container_id": container_id,
                "message": f"docker stop failed: {err}",
            }
        return {
            "success": True, "container_id": container_id,
            "message": f"Container {container_id} stopped",
        }
    finally:
        ssh.close()
