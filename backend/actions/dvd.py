import math
from fastapi import APIRouter, BackgroundTasks
import threading
import random
from typing import Tuple
from obs_client_manager import obs_manager
from overlay_manager import overlay_manager
import time

router = APIRouter(prefix="/actions/dvd", tags=["Actions"])


DVD_SCENE = "FX_DVD"
BOUNCING_ELEMENT = "DVD"
FILTER_NAME = "dvd_color" if BOUNCING_ELEMENT == "DVD" else None

SFX_CONFIG = {
    "corner_hit": {
        "name": "SFX_DVD_DONE",
        "duration": 7.0
    }
}


BASE_SPEED = 5.0
FPS = 40

CORNER_THRESHOLD = 3.5 # Ajuste por cercania

# SECUENCIA blanco amarillo naranja rojo morado azul verde amarillo blanco ida y luego vuelta
COLORS = [0xFFFFFF, 0xFFF0DB, 0xFFD0A1, 0xF8B668, 0xEAD36A, 0xBCDA7A, 0x8BC98A, 0x62BDA4, 0x58B3C5, 0x73A7DC, 0x9096D9, 0xB18DD3, 0xD59DCB, 0xF7D6E8, 0xFFFFFF]
is_reverse = False

## ORIGINALMENTE AQUI TENDRIAMOS LAS VARIABLES PARA LA PREVIA Y ETC, pero no ----> CREDITOS NAT y DURIN

_stop_event = threading.Event()
_loop_thread: threading.Thread | None = None
_state_lock = threading.Lock()

_redeem_expires_at:float | None = None

def _get_nearest_corner(x:float, y:float, max_x: float, max_y: float) -> float:
    corners = [(0.0,0.0), (max_x, 0.0), (0.0, max_y), (max_x, max_y)]
    return min((math.hypot(x-cx, y-cy) for cx, cy in corners))

def _nudge_velocity(dx:float, dy:float) -> Tuple[float, float]:
    angle = math.atan2(dy, dx) + random.uniform(-0.07, 0.07) # Super chiqui
    new_dx = math.cos(angle) * BASE_SPEED
    new_dy = math.sin(angle) * BASE_SPEED

    if abs(new_dx) < 1.5 or abs(new_dy) < 1.5:
        return dx, dy

    return new_dx, new_dy

def bounce_dvd():
    global is_reverse
    color_index = 0
    with obs_manager.with_lock() as client:
        video = client.get_video_settings() # baseWidth baseHeight

        canvas_w = video.base_width
        canvas_h = video.base_height

        bouncing_element_id = client.get_scene_item_id(DVD_SCENE, BOUNCING_ELEMENT).scene_item_id

        transform = client.get_scene_item_transform(DVD_SCENE, bouncing_element_id).scene_item_transform

        bouncing_element_w = transform['width']
        bouncing_element_h = transform['height']


        max_x = max(1.0, canvas_w - bouncing_element_w)
        max_y = max(1.0, canvas_h - bouncing_element_h)

        x = random.uniform(0, max_x)
        y = random.uniform(0, max_y)


        # Modificar posicion incial de bouncing_element_id
        client.set_scene_item_transform(DVD_SCENE, bouncing_element_id, {"positionX": x, "positionY": y})


        sfx_id = client.get_scene_item_id(DVD_SCENE, SFX_CONFIG["corner_hit"]["name"]).scene_item_id

        sfx_item = {
            "id": sfx_id,
            "duration": SFX_CONFIG["corner_hit"]["duration"],
            "stopWhen": None
        }

        client.set_scene_item_enabled(DVD_SCENE, item_id=sfx_id, enabled=False)

        if FILTER_NAME is not None:
            client.set_source_filter_settings(
                source_name=BOUNCING_ELEMENT,
                filter_name=FILTER_NAME,
                settings={
                    "color_multiply": COLORS[color_index]
                },
                overlay=True
            )


    # Direccion
    dx = (BASE_SPEED / math.sqrt(2)) * random.choice([-1, 1])
    dy = (BASE_SPEED / math.sqrt(2)) * random.choice([-1, 1])

    frame_delay = 1.0 / FPS

    try:
        while not _stop_event.is_set():
            now = time.perf_counter() # Esto es para apagar el 

            x += dx
            y += dy

            hit_x = hit_y = False

            if x <= 0:
                x, dx, hit_x = 0.0, abs(dx), True
            elif x >= max_x:
                x, dx, hit_x = max_x, -abs(dx), True

            if y <= 0:
                y, dy, hit_y = 0.0, abs(dy), True
            elif y >= max_y:
                y, dy, hit_y = max_y, -abs(dy), True
            

            dist_to_corner = _get_nearest_corner(x, y, max_x, max_y)

            trigger_sound = False
            change_color = False
            if hit_x or hit_y:

                if dist_to_corner <= CORNER_THRESHOLD:
                    x = 0.0 if x < max_x / 2 else max_x # Cual es la esquina 
                    y = 0.0 if y < max_y / 2 else max_y
                    # Trigger Sound
                    trigger_sound = True
                    


                # Nudge : Cambio en el angulo de rebote
                dx, dy = _nudge_velocity(dx, dy)

                # Change color
                change_color = True

            with obs_manager.with_lock() as client:

                if sfx_item['stopWhen'] is not None and now >= sfx_item["stopWhen"]:
                    client.set_scene_item_enabled(DVD_SCENE, sfx_item["id"], False)
                    sfx_item["stopWhen"] = None


                if trigger_sound:
                    client.set_scene_item_enabled(DVD_SCENE, sfx_item["id"], False) # Si esta prendido apagamos para que el sonido empiece
                    client.set_scene_item_enabled(DVD_SCENE, sfx_item["id"], True)

                    sfx_item["stopWhen"] = now + sfx_item["duration"]


                # Change Color every bounce

                if FILTER_NAME is not None and change_color:

                    if color_index == 0: is_reverse = False
                    elif color_index == len(COLORS) - 1: is_reverse = True

                    factor = -1 if is_reverse else +1
                    color_index += factor
                    client.set_source_filter_settings(
                        source_name=BOUNCING_ELEMENT,
                        filter_name=FILTER_NAME,
                        settings={
                            "color_multiply": COLORS[color_index]
                        },
                        overlay=True
                    )
                    change_color = False




                client.set_scene_item_transform(DVD_SCENE, bouncing_element_id, {"positionX": x, "positionY": y})


            elapsed = time.perf_counter() - now

            if(elapsed < frame_delay):
                time.sleep(frame_delay - elapsed)


    finally:
        with obs_manager.with_lock() as client:
            client.set_scene_item_enabled(DVD_SCENE, item_id=sfx_id, enabled=False)
    
    
def _stop_worker():
    global _loop_thread

    with _state_lock:
        _stop_event.set()

        thread = _loop_thread
        _loop_thread = None

    if thread is not None and thread.is_alive():
        thread.join(timeout=1.0)
        
def _start_worker():
    global _loop_thread

    with _state_lock:
        if _loop_thread is not None and _loop_thread.is_alive():
            return {"status": "running"}
    
        _stop_event.clear()
        _loop_thread = threading.Thread(daemon=True, target=bounce_dvd)
        _loop_thread.start()
        

def _run_redeem(duration: float):
    global _redeem_expires_at

    with _state_lock:
        now = time.perf_counter()

        if _redeem_expires_at is not None and _redeem_expires_at > now:
            _redeem_expires_at += duration # Se acumula el tiempo
            return

        _redeem_expires_at = now + duration

    _start_worker()

    overlay_manager.mount(DVD_SCENE)
    # with obs_manager.with_lock() as client:
    #     current_scene = client.get_current_program_scene().scene_name
    #     # Instanciarlo en escena
    #     id = client.create_scene_item(current_scene, DVD_SCENE, True).scene_item_id

    #     ## Y que pasa si cambio de escena? --- Borrar de la escena anterior, y trasladar a la escena actual
    
    
    try:
        while True:
            with _state_lock:
                remaining = (_redeem_expires_at or 0) - time.perf_counter()

            if remaining <= 0:
                break
            time.sleep(min(0.5, remaining))
    finally:
        with _state_lock:
            _redeem_expires_at = None
        _stop_worker()
        overlay_manager.unmount(DVD_SCENE)

        


@router.post("/start")
def start_dvd():
    _start_worker()
    
    return {"status": "ok"}

@router.post("/stop")
def stop_dvd():
    _stop_worker()

    return {"status": "ok"}


@router.post("/redeem")
def redeem_dvd(background_tasks: BackgroundTasks, duration: float = 300.0):
    background_tasks.add_task(_run_redeem, duration)
    return {"status": "ok", "duration": duration}