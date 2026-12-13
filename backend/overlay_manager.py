import threading
from obs_client_manager import obs_manager
import time

BROWSER_WAKEUP = {
    "FX_PETS": ("PETS", "http://127.0.0.1:8000/static/chat-pets"),
    "FX_NOTIFICATIONS": ("NOTIFICATIONS", "http://127.0.0.1:8000/static/notifications"),
}

class OverlayManager:

    # Agregamos a una diccionario de diccionarios ("FX_DVD", "FX_CINEMA") : {item_id: "", scene: ""}
    def __init__(self):
        self._lock = threading.Lock()

        self._active: dict[str, dict] = {}

    def _wake_browser(self, client, source:str):
        if source not in BROWSER_WAKEUP:
            return

        
        input_name, url = BROWSER_WAKEUP[source]

        try:
            client.set_input_settings(
                name = input_name,
                settings= {"url": f"{url}?v={int(time.time() * 1000)}"},
                overlay=True
            )
        except Exception:
            print(f"No se puede actualizar URL de {input_name}")


    def mount(self, source:str, scene:str | None = None):
        with self._lock:
            with obs_manager.with_lock() as client:
                # Si pasamos nombre de escena creamos el elemento e una escena especifica caso contrario la creamos donde estamos
                target_scene = scene or client.get_current_program_scene().scene_name

                existing = self._active.get(source)
                if existing and existing["scene"] == target_scene:
                    return existing["item_id"]

                self._wake_browser(client, source)

                item_id = client.create_scene_item(
                    scene_name = target_scene,
                    source_name = source,
                    enabled=True
                ).scene_item_id



                self._active[source] = {
                    "scene": target_scene,
                    "item_id": item_id
                }

                return item_id

    def unmount(self, source: str):
        with self._lock:
            scene_item = self._active.pop(source, None)

            if not scene_item:
                return

            with obs_manager.with_lock() as client:
                try:
                    client.remove_scene_item(
                        scene_name=scene_item['scene'],
                        item_id=scene_item['item_id']
                    )
                except Exception:
                    pass

    def migrate_to(self, new_scene: str| None = None):
        with self._lock:

            if not self._active:
                return

            with obs_manager.with_lock() as client:
                target_scene = new_scene or client.get_current_program_scene().scene_name

                for source_name, value in list(self._active.items()):
                    old_scene = value["scene"]
                    old_item_id = value["item_id"]

                    if old_scene == target_scene:
                        continue

                    new_item_id = client.create_scene_item(
                        scene_name=target_scene, source_name=source_name, enabled=True
                    ).scene_item_id

                    try:
                        client.remove_scene_item(
                            scene_name=old_scene,
                            item_id=old_item_id
                        )
                    except Exception:
                        pass


                    self._active[source_name] = {
                        "scene": target_scene,
                        "item_id": new_item_id
                    }


overlay_manager = OverlayManager()