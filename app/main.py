from fastapi import FastAPI, Response, status

app = FastAPI(
    title="Loka ML Model API",
    description="REST API in front of the ML model",
    version="0.1.0",
)


@app.get("/health_check", status_code=status.HTTP_204_NO_CONTENT)
def health_check() -> Response:
    return Response(status_code=status.HTTP_204_NO_CONTENT)
