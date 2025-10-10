#include <ESP8266WiFi.h>
#include <ESP8266WebServer.h>

const char* ssid = "ESP_Audio";
const char* password = "12345678";

ESP8266WebServer server(80);

const int ledPin = LED_BUILTIN;
const int sampleRate = 8000; // Hz
const int burstDuration = 5; // seconds

void sendWavHeader(WiFiClient &client, uint32_t numSamples) {
  client.write("RIFF", 4);
  uint32_t chunkSize = 36 + numSamples;
  client.write((const uint8_t*)&chunkSize, 4);
  client.write("WAVE", 4);

  client.write("fmt ", 4);
  uint32_t subchunk1Size = 16;
  client.write((const uint8_t*)&subchunk1Size, 4);
  uint16_t audioFormat = 1;
  client.write((const uint8_t*)&audioFormat, 2);
  uint16_t numChannels = 1;
  client.write((const uint8_t*)&numChannels, 2);
  uint32_t sampleRateLE = sampleRate;
  client.write((const uint8_t*)&sampleRateLE, 4);
  uint32_t byteRate = sampleRate * numChannels * 1; // 8-bit mono
  client.write((const uint8_t*)&byteRate, 4);
  uint16_t blockAlign = 1;
  client.write((const uint8_t*)&blockAlign, 2);
  uint16_t bitsPerSample = 8;
  client.write((const uint8_t*)&bitsPerSample, 2);

  client.write("data", 4);
  client.write((const uint8_t*)&numSamples, 4);
}

void handleAudio() {
  WiFiClient client = server.client();
  client.println("HTTP/1.1 200 OK");
  client.println("Content-Type: audio/wav");
  client.println("Cache-Control: no-cache");
  client.println();

  uint32_t numSamples = sampleRate * burstDuration;
  sendWavHeader(client, numSamples);

  Serial.println("Audio burst gestart");
  digitalWrite(ledPin, LOW);

  unsigned long sampleInterval = 1000000UL / sampleRate; // microseconds per sample
  unsigned long nextSampleTime = micros();

  for (uint32_t i = 0; i < numSamples && client.connected(); i++) {
    int val = analogRead(A0) >> 2; // 10-bit → 8-bit
    client.write(val);

    // Wait until the next sample time
    nextSampleTime += sampleInterval;
    while ((long)(micros() - nextSampleTime) < 0) {
      yield(); // keep Wi-Fi alive
    }
  }

  digitalWrite(ledPin, HIGH);
  Serial.println("Audio burst gestopt");
}

void setup() {
  pinMode(ledPin, OUTPUT);
  digitalWrite(ledPin, HIGH);

  WiFi.mode(WIFI_AP);
  WiFi.softAP(ssid, password);

  Serial.begin(115200);
  Serial.print("ESP8266 IP: ");
  Serial.println(WiFi.softAPIP());

  server.on("/audio", handleAudio);
  server.begin();
}

void loop() {
  server.handleClient();
}
