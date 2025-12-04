/* ============================================================
   GLOBAL VARIABLES
   ============================================================ */
let ws = null;
let audioContext = null;

let recording = false;
let recordedChunks = [];
let recordingStartTime = 0;


/* ============================================================
   LIVE AUDIO CONNECT FUNCTION
   ============================================================ */
function connectAudio() {
    const status = document.getElementById("audio-status");
    const recStatus = document.getElementById("record-status");
    const wsUrl = "ws://" + window.location.hostname + ":8000/ws/audio/";

    ws = new WebSocket(wsUrl);
    ws.binaryType = "arraybuffer";

    ws.onopen = () => {
        status.innerText = "Connected";

        // Recorder moet veranderen naar "Listening"
        recStatus.innerText = "Listening";

        if (!audioContext) {
            audioContext = new AudioContext({ sampleRate: 44100 });
        }
    };

    ws.onmessage = (event) => {
        if (!audioContext) return;

        const arrayBuffer = event.data;

        // Save chunks while recording
        if (recording) {
            recordedChunks.push(arrayBuffer.slice(0));
        }

        // Convert to Float32
        const sampleCount = arrayBuffer.byteLength / 2;
        const floatBuffer = new Float32Array(sampleCount);
        const dv = new DataView(arrayBuffer);

        for (let i = 0; i < sampleCount; i++) {
            floatBuffer[i] = dv.getInt16(i * 2, true) / 32768;
        }

        // Play audio
        const audioBuffer = audioContext.createBuffer(1, sampleCount, 44100);
        audioBuffer.getChannelData(0).set(floatBuffer);
        const src = audioContext.createBufferSource();
        src.buffer = audioBuffer;
        src.connect(audioContext.destination);
        src.start();
    };

    ws.onclose = () => {
        status.innerText = "Disconnected";
    };

    ws.onerror = () => {
        status.innerText = "Error";
    };
}


/* ============================================================
   STOP LIVE AUDIO
   ============================================================ */
function stopAudioStream() {
    if (ws) {
        ws.close();
        ws = null;
    }
    document.getElementById("audio-status").innerText = "Disconnected";
}


/* ============================================================
   RECORDING SYSTEM
   ============================================================ */
document.getElementById("record-start-btn").onclick = () => {
    recording = true;
    recordedChunks = [];
    recordingStartTime = Date.now();

    document.getElementById("record-status").innerText = "Recording...";
};

document.getElementById("record-stop-btn").onclick = () => {
    recording = false;

    const durationSec = Math.round((Date.now() - recordingStartTime) / 1000);
    document.getElementById("record-status").innerText = "Stopped";

    const wavBlob = createWavFile(recordedChunks);
    const url = URL.createObjectURL(wavBlob);

    addRecordingToList(url, durationSec);
};


/* ============================================================
   RECORDING DISPLAY
   ============================================================ */
function addRecordingToList(url, durationSec) {
    const list = document.getElementById("recordings-list");

    const emptyMsg = document.querySelector(".no-recordings");
    if (emptyMsg) emptyMsg.remove();

    const item = document.createElement("div");
    item.className = "recording-item";
    item.style.marginBottom = "15px";

    item.innerHTML = `
        <p><strong>Recording (${durationSec}s)</strong></p>
        <audio controls src="${url}" style="width:100%;"></audio>
        <a href="${url}" download="recording.wav" style="display:block;margin-top:5px;">Download</a>
    `;

    list.appendChild(item);
}


/* ============================================================
   WAV BUILDER
   ============================================================ */
function createWavFile(chunks) {
    if (chunks.length === 0) return new Blob([], { type: "audio/wav" });

    let totalBytes = chunks.reduce((sum, buf) => sum + buf.byteLength, 0);
    let combined = new Uint8Array(totalBytes);

    let offset = 0;
    chunks.forEach(buf => {
        combined.set(new Uint8Array(buf), offset);
        offset += buf.byteLength;
    });

    const header = createWavHeader(combined.length, 1, 44100, 16);
    return new Blob([header, combined], { type: "audio/wav" });
}

function createWavHeader(pcmDataLength, channels, sampleRate, bitsPerSample) {
    const header = new ArrayBuffer(44);
    const dv = new DataView(header);

    const blockAlign = (channels * bitsPerSample) / 8;
    const byteRate = sampleRate * blockAlign;

    dv.setUint32(0, 0x46464952, true); // "RIFF"
    dv.setUint32(4, 36 + pcmDataLength, true);
    dv.setUint32(8, 0x45564157, true); // "WAVE"
    dv.setUint32(12, 0x20746d66, true); // "fmt "
    dv.setUint32(16, 16, true);         // PCM
    dv.setUint16(20, 1, true);          // PCM format
    dv.setUint16(22, channels, true);
    dv.setUint32(24, sampleRate, true);
    dv.setUint32(28, byteRate, true);
    dv.setUint16(32, blockAlign, true);
    dv.setUint16(34, bitsPerSample, true);
    dv.setUint32(36, 0x61746164, true); // "data"
    dv.setUint32(40, pcmDataLength, true);

    return header;
}


/* ============================================================
   BUTTONS
   ============================================================ */
document.getElementById("start-btn").onclick = connectAudio;
document.getElementById("stop-btn").onclick = stopAudioStream;
