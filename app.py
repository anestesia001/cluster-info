import os
import socket
import time
import logging
from threading import Lock

from flask import Flask, jsonify, request

app = Flask(__name__)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s"
)

APP_NAME = "cluster-info"
APP_VERSION = os.getenv("APP_VERSION", "1.0.0")
HOSTNAME = socket.gethostname()
START_TIME = time.time()

ready = True
healthy = True
request_count = 0

lock = Lock()


@app.before_request
def before_request():
    global request_count

    if request.path not in ("/health", "/ready"):
        with lock:
            request_count += 1


@app.after_request
def after_request(response):
    if request.path not in ("/health", "/ready"):
        app.logger.info(
            "%s %s status=%s pod=%s",
            request.method,
            request.path,
            response.status_code,
            HOSTNAME
        )

    response.headers["X-Pod-Name"] = HOSTNAME
    response.headers["X-App-Version"] = APP_VERSION

    return response


@app.get("/")
def index():
    return jsonify({
        "application": APP_NAME,
        "version": APP_VERSION,
        "pod": HOSTNAME,
        "message": "Hello from Kubernetes!"
    })


@app.get("/info")
def info():
    return jsonify({
        "application": APP_NAME,
        "version": APP_VERSION,
        "pod": HOSTNAME,
        "ip": socket.gethostbyname(HOSTNAME),
        "uptime_seconds": int(time.time() - START_TIME),
        "namespace": os.getenv("POD_NAMESPACE", "unknown"),
        "node": os.getenv("NODE_NAME", "unknown")
    })


@app.get("/health")
def health():
    if not healthy:
        return jsonify({
            "status": "unhealthy",
            "pod": HOSTNAME
        }), 500

    return jsonify({
        "status": "healthy",
        "pod": HOSTNAME
    }), 200


@app.get("/ready")
def readiness():
    if not ready:
        return jsonify({
            "status": "not ready",
            "pod": HOSTNAME
        }), 503

    return jsonify({
        "status": "ready",
        "pod": HOSTNAME
    }), 200


@app.get("/stats")
def stats():
    with lock:
        count = request_count

    return jsonify({
        "pod": HOSTNAME,
        "requests": count,
        "uptime_seconds": int(time.time() - START_TIME)
    })


@app.post("/ready/disable")
def disable_readiness():
    global ready

    ready = False

    app.logger.warning("Readiness disabled")

    return jsonify({
        "pod": HOSTNAME,
        "ready": ready
    })


@app.post("/ready/enable")
def enable_readiness():
    global ready

    ready = True

    app.logger.info("Readiness enabled")

    return jsonify({
        "pod": HOSTNAME,
        "ready": ready
    })


@app.post("/health/disable")
def disable_health():
    global healthy

    healthy = False

    app.logger.error("Health check disabled")

    return jsonify({
        "pod": HOSTNAME,
        "healthy": healthy
    })


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=8000
    )
