from fastapi import FastAPI

app = FastAPI(title="shopapi")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
