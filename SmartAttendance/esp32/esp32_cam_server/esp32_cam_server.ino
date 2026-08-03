#include <dummy.h>
#include <WebServer.h>
#include <WiFi.h>
#include <esp32cam.h>

// Disable Brownout Detector
#include "soc/soc.h"
#include "soc/rtc_cntl_reg.h"

// ---------------------------------------------------------------------
// WiFi Credentials
// ---------------------------------------------------------------------
const char* WIFI_SSID = "F";
const char* WIFI_PASS = "123456789";

WebServer server(80);

// Lower resolutions to reduce RAM and power usage
static auto hiRes = esp32cam::Resolution::find(320, 240);   // QVGA
static auto loRes = esp32cam::Resolution::find(640, 480);   // VGA

void serveJpg() {
  auto frame = esp32cam::capture();

  if (frame == nullptr) {
    Serial.println("CAPTURE FAILED");
    server.send(503, "text/plain", "Capture Failed");
    return;
  }

  server.setContentLength(frame->size());
  server.send(200, "image/jpeg");

  WiFiClient client = server.client();
  frame->writeTo(client);
}

void handleJpgLo() {
  esp32cam::Camera.changeResolution(loRes);
  serveJpg();
}

void handleJpgHi() {
  esp32cam::Camera.changeResolution(hiRes);
  serveJpg();
}

void setup() {

  // Disable Brownout Detector
  WRITE_PERI_REG(RTC_CNTL_BROWN_OUT_REG, 0);

  Serial.begin(115200);
  delay(1000);
  Serial.println();

  using namespace esp32cam;

  Config cfg;
  cfg.setPins(pins::AiThinker);

  cfg.setResolution(hiRes);   // 640x480
  cfg.setBufferCount(1);      // Lower RAM usage
  cfg.setJpeg(60);            // More compression

  bool ok = Camera.begin(cfg);

  if (!ok) {
    Serial.println("CAMERA INIT FAILED");
    while (true) {
      delay(1000);
    }
  }

  Serial.println("CAMERA OK");

  WiFi.persistent(false);
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASS);

  Serial.print("Connecting to WiFi");

  while (WiFi.status() != WL_CONNECTED) {
    delay(500);
    Serial.print(".");
  }

  Serial.println();
  Serial.println("WiFi Connected!");
  Serial.print("IP Address: ");
  Serial.println(WiFi.localIP());

  server.on("/cam-lo.jpg", handleJpgLo);
  //server.on("/cam-hi.jpg", handleJpgHi);

  server.begin();

  Serial.println("HTTP Server Started");
  Serial.print("Open: http://");
  Serial.print(WiFi.localIP());
  Serial.println("/cam-lo.jpg");
}

void loop() {
  server.handleClient();
}