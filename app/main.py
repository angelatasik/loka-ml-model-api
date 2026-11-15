from fastapi import FastAPI

app = FastAPI(
    title="Loka ML Model API",
    description="REST API in front of the ML model",
    version="0.1.0",
)
