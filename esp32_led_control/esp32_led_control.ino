/*
 * =====================================================
 *  5-Finger Independent LED Control — ESP32
 *  Index  finger → D13
 *  Middle finger → D12
 *  Ring   finger → D14
 *  Pinky  finger → D26
 *  Thumb          → D25
 *  Multiple fingers = multiple LEDs on simultaneously
 *  WiFi: Amrita-5G-301 | Pass: Amrita@2025
 * =====================================================
 */

#include <WiFi.h>
#include <WebServer.h>
const char* ssid     = "Amrita_haridwar";
const char* password = "Password@123";

#define LED_INDEX  13
#define LED_MIDDLE 12
#define LED_RING   14
#define LED_PINKY  27
#define LED_THUMB  26

const int LED_PINS[5] = {LED_INDEX, LED_MIDDLE, LED_RING, LED_PINKY, LED_THUMB};

WebServer server(80);
int currentMask = 0;   // 5-bit: bit0=index, bit1=middle, bit2=ring, bit3=pinky, bit4=thumb

// -------------------------------------------------------
// Apply 5-bit mask to all 5 LEDs
// -------------------------------------------------------
void applyMask(int mask) {
  mask = constrain(mask, 0, 31);  // 5 bits = 0 to 31
  currentMask = mask;
  for (int i = 0; i < 5; i++) {
    digitalWrite(LED_PINS[i], (mask >> i) & 1 ? HIGH : LOW);
  }
  Serial.printf("[ESP32] Mask=%d (bin=%05d) → D13=%d D12=%d D14=%d D26=%d D25=%d\n",
    mask,
    // print binary manually
    (mask>>4&1)*10000 + (mask>>3&1)*1000 + (mask>>2&1)*100 + (mask>>1&1)*10 + (mask&1),
    (mask>>0)&1, (mask>>1)&1, (mask>>2)&1, (mask>>3)&1, (mask>>4)&1
  );
}

void handleSet() {
  if (server.hasArg("mask")) {
    applyMask(server.arg("mask").toInt());
    server.send(200, "text/plain", "OK:" + String(currentMask));
  } else {
    server.send(400, "text/plain", "Missing ?mask=");
  }
}

void handleOff() {
  applyMask(0);
  server.send(200, "text/plain", "ALL_OFF");
}

void handleStatus() {
  server.send(200, "text/plain", String(currentMask));
}

void handleRoot() {
  String html = "<html><body style='font-family:sans-serif;text-align:center;padding:40px'>";
  html += "<h2>ESP32 5-Finger LED Control</h2>";
  html += "<p>Current mask: <b>" + String(currentMask) + "</b></p>";
  html += "<p>D13=" + String((currentMask>>0)&1) +
          " D12=" + String((currentMask>>1)&1) +
          " D14=" + String((currentMask>>2)&1) +
          " D26=" + String((currentMask>>3)&1) +
          " D25=" + String((currentMask>>4)&1) + "</p>";
  html += "<p><a href='/set?mask=31'>All ON</a> | <a href='/off'>All OFF</a></p>";
  html += "</body></html>";
  server.send(200, "text/html", html);
}

// -------------------------------------------------------
void setup() {
  // Set all LOW before pinMode to avoid glitch at boot
  for (int i = 0; i < 5; i++) {
    digitalWrite(LED_PINS[i], LOW);
    pinMode(LED_PINS[i], OUTPUT);
    digitalWrite(LED_PINS[i], LOW);
  }

  Serial.begin(115200);
  delay(200);
  Serial.println("[ESP32] Pins D13,D12,D14,D33,D32 ready");

  WiFi.begin(ssid, password);
  Serial.print("[ESP32] Connecting");
  int attempts = 0;
  while (WiFi.status() != WL_CONNECTED) {
    delay(500); Serial.print(".");
    if (++attempts > 40) { Serial.println("\nFailed! Restarting..."); ESP.restart(); }
  }
  Serial.println("\n[ESP32] Connected! IP: " + WiFi.localIP().toString());

  server.on("/",       handleRoot);
  server.on("/set",    handleSet);
  server.on("/off",    handleOff);
  server.on("/status", handleStatus);

  server.begin();
  Serial.println("[ESP32] Server ready!");
}

void loop() {
  server.handleClient();
}
