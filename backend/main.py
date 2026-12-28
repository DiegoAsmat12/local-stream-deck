from contextlib import asynccontextmanager
from fastapi import FastAPI, staticfiles, Request
from fastapi.middleware.cors import CORSMiddleware
from obs_client_manager import obs_manager
from obs_event_manager import obs_event_manager
from tts_manager import tts_manager
from actions import actions_router
from actions import tts as tts_actions
from utils.tts.qwen_tts_manager import qwen_tts_manager
from actions import notifications as notifications_actions


from pathlib import Path

STATIC_DIR = Path(__file__).resolve().parent / "static"

@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        obs_manager.connect()
        obs_event_manager.start()
        # Load Qwen
        qwen_tts_manager.load()
        # await tts_manager.start(tts_actions.generator_function_voicebox, notifications_actions.send_notification, notifications_actions.end_notification) # Definir accion pre local qwen
        await tts_manager.start(qwen_tts_manager.generate, notifications_actions.send_notification, notifications_actions.end_notification) # Definir accion
    except Exception as ex:
        print(f"⚠️ OBS not ready on startup (will auto-connect on first action): {ex}")
    yield
    obs_event_manager.stop()
    obs_manager.disconnect()
    await tts_manager.stop()


app = FastAPI(title="Local Stream Deck Backend", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    # allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"]
)

@app.middleware("http")
async def disable_static_cache(request: Request, call_next):
    response = await call_next(request)
    if(request.url.path.startswith("/static")):
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"

    return response

app.include_router(actions_router)
app.mount("/static", staticfiles.StaticFiles(directory=STATIC_DIR, html=True), name="static")

@app.get("/health")
def health():
    return {"status": "ok"}




if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)