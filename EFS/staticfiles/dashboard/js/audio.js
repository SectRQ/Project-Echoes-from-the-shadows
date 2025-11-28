let ws = null;
let audioContext = null;

function connectAudio() {
    const status = document.getElementById("audio-status");
    const wsUrl = "ws://" + window.location.host + "/ws/audio/";

    ws = new WebSocket(wsUrl);
    ws.binaryType = "arraybuffer";

    ws.onopen = () => {
        status.innerText = "Connected";
        if (!audioContext) {
            audioContext = new AudioContext();
        }
        console.log("WebSocket open:", wsUrl);
    };

    ws.onmessage = (event) => {
        if (!audioContext) return;

        const arrayBuffer = event.data;
        // convert int16 PCM -> float32
        const sampleCount = arrayBuffer.byteLength / 2;
        const floatBuffer = new Float32Array(sampleCount);
        const dv = new DataView(arrayBuffer);
        for (let i = 0; i < sampleCount; i++) {
            floatBuffer[i] = dv.getInt16(i * 2, true) / 32768;
        }

        const audioBuffer = audioContext.createBuffer(1, floatBuffer.length, 44100);
        audioBuffer.getChannelData(0).set(floatBuffer);

        // play buffer
        const src = audioContext.createBufferSource();
        src.buffer = audioBuffer;
        src.connect(audioContext.destination);
        src.start();
    };

    ws.onclose = () => { status.innerText = "Disconnected"; console.log("WS closed"); };
    ws.onerror = (e) => { status.innerText = "Error"; console.error("WS error", e); };
}

document.getElementById("start-btn").onclick = connectAudio;
document.getElementById("stop-btn").onclick = () => ws?.close();
