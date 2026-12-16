const alertBox = document.getElementById("alert-box")
const alertImg = document.getElementById("alert-img")
const alertTitle = document.getElementById("alert-title")
const alertMessage = document.getElementById("alert-message")

const NAME = "NPCs (Non-Playable-Chatters)"

const CONFIG = {
    follow: {
        img: "./assets/NEW_FOLLOW.webp",
        title: (u) => `<span>${u}</span> se une a los<br/> <span class="highlight">${NAME}</span>`,
        defaultDuration: 4500
    },
    sub: {
        img: "./assets/NEW_SUB.webp",
        title: (u, tier) => `<span>${u}</span> se suscribió${tier ? ` (${tier})`: ""}`,
        defaultDuration: 4500
    },
    tts: {
        img: "./assets/TTS.webp",
        title: (u) => `<span>${u}</span> nos comunica:`,
        defaultDuration: 5000
    }
}

const soundSources = [
    {
        src: "./assets/sfx/mouse.mp3",
        weight: 65
    },
    {
        src: "./assets/sfx/mug_break.mp3",
        weight: 30
    },
    {
        src: "./assets/sfx/quack.mp3",
        weight: 5
    }
]

const queue = [];
const endedIds = new Set();
let isPlaying = false; //TTS
let currentAlertId = null;
let finishCurrentSignal = null;
let ws = null
let isFirstRender = true;

const get_sound_src_by_random = (items = []) => {
    const totalWeight = items.reduce((sum, item) => sum + item.weight, 0);


    let random = Math.random() * totalWeight


    for(const item of items) {
        if (random < item.weight) return item;

        random -= item.weight
    }
}


function connectWS() {
    ws = new WebSocket(`ws://${window.location.host}/actions/notifications/ws`);

    ws.onmessage = async (event) => {
        const data = JSON.parse(event.data)

        if(data.event === "notification") {
            if (isFirstRender) {
                isFirstRender = false;
                await sleep(500)
            }

            queue.push(data)
            // procesar el queue
            processQueue()
        } 
        else if (data.event === "notification_end") { // TTS ends
            if(data.id && currentAlertId === data.id && finishCurrentSignal) {
                //Actualiza el finish o lo ejecuta
                finishCurrentSignal()
                finishCurrentSignal = null
            }
            else if (data.id) {
                endedIds.add(data.id)
            }
        }
    }

    ws.onerror = () => ws.close()
    ws.onclose = () => setTimeout(connectWS, 3000)

}

const waitForSignal = (timeoutMs = 30000) => {
    return new Promise((resolve) => {
        const timer = setTimeout(() => {
            finishCurrentSignal = null
            resolve()
        }, timeoutMs)

        finishCurrentSignal = () => {
            clearTimeout(timer)
            resolve()
        }
    })
}
let isEmptyTimeout = null;

const processQueue = async () => {
    if(isPlaying) return;

    if(queue.length === 0) {
        if(ws && ws.readyState === WebSocket.OPEN && !isEmptyTimeout){
            isEmptyTimeout = setTimeout(() => {
                isEmptyTimeout = null
                ws.send("queue_empty")
            }, 5000);
        }
        return
    }

    if(isEmptyTimeout) {
        clearTimeout(isEmptyTimeout)
        isEmptyTimeout = null;
    }
    
    isPlaying = true;
    const item = queue.shift();
    const conf = CONFIG[item.type] || CONFIG.follow;
    currentAlertId = item.id || null;

    alertImg.src = `${conf.img}?t=${Date.now()}`;
    alertBox.className = `alert-box ${item.type}`;
    alertTitle.innerHTML = conf.title(escapeHtml(item.user), escapeHtml(item.tier) || "")

    const trimmedText = (item.message || "").trim().slice(0, 220);
    alertMessage.textContent = trimmedText

    requestAnimationFrame(() => alertBox.classList.remove("hidden"));

    // TTS
    if(item.wait_signal) {
        if(!endedIds.has(item.id)) {
            // Funcion para esperar a la signal
            await waitForSignal()
        }
        endedIds.delete(item.id)
    }
    else {
        const displayMs = item.duration_ms || conf.defaultDuration
        const {src} = get_sound_src_by_random(soundSources)
        await Promise.all([
            playSound(src),
            sleep(displayMs)
        ])
    }

    currentAlertId = null;
    alertBox.classList.add("hidden");
    await sleep(300);

    isPlaying = false;
    processQueue()

}


const playSound = (src="./assets/sfx/mouse.mp3") => {
    return new Promise((resolve) => {
        const audio = new Audio(src);
        audio.volume = 1 // Dependera del audio
        audio.onended = resolve
        audio.onerror = resolve
        audio.play().catch(resolve)
    })
}

const sleep = (ms) => new Promise((r) => setTimeout(r, ms))

const escapeHtml = (txt = "") => {
    return txt?.replaceAll(/[&<>"']/g, (c) => ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#39;"
    }[c]));
}

connectWS()