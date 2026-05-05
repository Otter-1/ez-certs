from fastapi import FastAPI

app = FastAPI()

@app.get("/")
def health_check():
    return {"status": "FastAPI engine is running in Docker!", "service": "Certificate Generator"}