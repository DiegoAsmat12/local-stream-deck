const stage = document.getElementById("main")

const pets = new Map() // Almacenar a nuestros chatters
const STAGE_WIDTH = 1920
let animationFrameId = null;

const spawnPet = ({user, display_name, color, pet, reroll}) => {
    if(pets.has(user)) {
        const p = pets.get(user)
        console.log(reroll)
        if(reroll < 5) {
            
            
            p.sprite.classList.remove("duck");
            p.sprite.classList.remove("mug");
            p.sprite.classList.remove("mouse");

            p.sprite.classList.add(pet)
        }
        return;
    }

    const container = document.createElement("div");
    container.className = "pet-container";

    const bubble = document.createElement("div");
    bubble.className = "speech-bubble";

    const nameTag = document.createElement("div");
    nameTag.className = "pet-name";
    nameTag.textContent = display_name;
    nameTag.style.color = color || "#ffffff";


    const sprite = document.createElement("div")
    sprite.className = (`pet-sprite ${pet}`) // pet: ["mouse", "mug", "duck"]

    container.append(bubble, nameTag, sprite)

    stage.appendChild(container)

    const startX = Math.random() * (STAGE_WIDTH - 300) + 200;

    pets.set(user, {
        el: container,
        sprite: sprite,
        bubble: bubble,
        bubbleTimer: null,
        x: startX,
        targetX: startX,
        speed: 3 + Math.random() * 2,
        isWalking: false,
        nextMoveAt: performance.now() + 1000 + Math.random() * 1500
    })
}

const removePet = (user) => {
    const p = pets.get(user)

    if(!p) return;
    p.el.classList.add("despawn");

    setTimeout(() => {
        p.el.remove()
        pets.delete(user)
    }, 350)
}

const showBubble = (user, text) => {
    const p = pets.get(user)
    if(!p) return;

    p.bubble.textContent = text;
    p.bubble.classList.add("visible")

    clearTimeout(p.bubbleTimer);
    p.bubbleTimer = setTimeout(() => {
        p.bubble.classList.remove("visible")
    }, 6000)
}


const tick = (now) => {
    for(const p of pets.values()) {
        if(now >= p.nextMoveAt) {
            const shouldWalk = Math.random() > 0.50;

            if(shouldWalk) {
                p.targetX = Math.random() * (STAGE_WIDTH - 300) + 200;
            }
            p.nextMoveAt = now + 1000 + Math.random() * 1500
        }

        const dist = p.targetX - p.x

        if(Math.abs(dist) > 2) {
            p.x += Math.sign(dist) * p.speed;
            p.sprite.style.transform = dist < 0 ? "scaleX(-1)": "scaleX(1)";

            if(!p.isWalking) {
                p.sprite.classList.add("walking")
                p.isWalking = true;
            }
        } 
        else if (p.isWalking) {
            p.sprite.classList.remove("walking");
            p.isWalking = false;
        }

        p.el.style.transform = `translateX(${p.x}px)`
    }
    requestAnimationFrame(tick)
}


const connectWS = () => {
    const ws = new WebSocket(`ws://${window.location.host}/actions/chat-pets/ws`);

    ws.onmessage = (event) => {
        const data = JSON.parse(event.data);
        console.log(data)
        if(data.event === "redeem") spawnPet(data);
        if(data.event === "message") showBubble(data.user, data.message);
        if(data.event === "kill") removePet(data.user);
    }

    ws.onclose = () => setTimeout(connectWS, 2000)
}
// Creditos a adan_ayala_
const startAnimation = () => animationFrameId ??= requestAnimationFrame(tick);
const stopAnimation = () => ( animationFrameId !== null && cancelAnimationFrame(animationFrameId), animationFrameId = null ); 
startAnimation();
connectWS()