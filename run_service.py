"""Executable entry point for the legal matter SSE service."""

import uvicorn


if __name__ == "__main__":
    uvicorn.run("legal_intake_service:app", host="127.0.0.1", port=8000)
