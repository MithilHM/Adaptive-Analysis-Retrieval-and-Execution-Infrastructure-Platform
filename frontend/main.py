from fastapi import FastAPI
from fastapi.responses import HTMLResponse

app = FastAPI(title="AARE-X Frontend Placeholder")

@app.get("/", response_class=HTMLResponse)
def home():
    return """
    <html>
        <head>
            <title>AARE-X v2 Placeholder</title>
            <style>
                body { background-color: #0A0B0D; color: #E8EAED; font-family: sans-serif; text-align: center; padding-top: 50px; }
                h1 { color: #00D4FF; }
            </style>
        </head>
        <body>
            <h1>AARE-X v2 Frontend</h1>
            <p>This is a placeholder frontend server running on port 3001.</p>
        </body>
    </html>
    """

@app.get("/health")
@app.get("/api/v1/health")
def health():
    return {"status": "ok"}
