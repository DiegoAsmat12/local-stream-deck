import logging
import os
from dotenv import load_dotenv
import obsws_python as obs
from overlay_manager import overlay_manager
import time

logger = logging.getLogger(__name__)

load_dotenv()

class OBSEventManager:

    def __init__(self):
        self.host = os.getenv("OBS_HOST", "localhost")
        self.port = int(os.getenv("OBS_PORT", 4455))
        self.password = os.getenv("OBS_PASSWORD", "")
        self._client: obs.EventClient | None = None

    def start(self):
        if self._client is not None:
            return
        # Setup retries
        self._client = obs.EventClient(
            host = self.host,
            port = self.port,
            password = self.password,
            timeout=3,
            # subs=2 # Que es Subs ------- Subs es la capa a la que tenemos acceso capa por defecto 0, acceso a todo
        )

        time.sleep(2)
        self._client.callback.register(self.on_current_program_scene_changed) # Podriamos crear una lista de eventos que queremos activos, para inicializar

    def stop(self):
        
        if self._client is not None:
            try:
                self._client.disconnect()
            except Exception:
                logger.error("Algo paso al desconectar el cliente.")
            self._client = None


    def on_current_program_scene_changed(self, data): # CurrentProgramSceneChanged
        overlay_manager.migrate_to(data.scene_name)



obs_event_manager = OBSEventManager()