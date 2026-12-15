// ESP32 + DHT22 + low-voltage fan driver bench. Hardware validation is pending.
// Libraries: DHT sensor library by Adafruit, Adafruit Unified Sensor, PubSubClient.
#include <WiFi.h>
#include <WiFiClientSecure.h>
#include <PubSubClient.h>
#include <DHT.h>
#include <time.h>
#include "settings.h"
#include "secrets.h"

constexpr int SENSOR_PIN = 4;
constexpr int FAN_DRIVER_PIN = 25;
DHT sensor(SENSOR_PIN, DHT22);
WiFiClientSecure transport;
PubSubClient mqtt(transport);
bool fanOn = true;
unsigned long lastSample = 0;
unsigned long lastValid = 0;
unsigned long lastReconnect = 0;
unsigned long sequence = 0;
uint32_t bootId = 0;

void setup() {
  Serial.begin(115200);
  pinMode(FAN_DRIVER_PIN, OUTPUT);
  digitalWrite(FAN_DRIVER_PIN, HIGH);  // request cooling until a valid sample arrives
  sensor.begin();
  bootId = esp_random();
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  transport.setCACert(BROKER_CA);
  transport.setHandshakeTimeout(3);
  mqtt.setServer(MQTT_HOST, 8883);
  mqtt.setBufferSize(768);
  mqtt.setSocketTimeout(3);
  configTime(0, 0, "pool.ntp.org", "time.google.com");
}

void loop() {
  unsigned long now = millis();
  if (now - lastValid > STALE_MS) fanOn = true;
  if (now - lastSample >= SAMPLE_MS) {
    lastSample = now;
    float temperature = sensor.readTemperature();
    if (isfinite(temperature) && temperature >= -40 && temperature <= 80) {
      lastValid = now;
      if (temperature >= CRITICAL_C) fanOn = true;
      else if (temperature <= STOP_C) fanOn = false;
      time_t epoch = time(nullptr);
      if (mqtt.connected() && epoch > 1700000000) {
        struct tm utc;
        gmtime_r(&epoch, &utc);
        char timestamp[32], topic[100], payload[400];
        strftime(timestamp, sizeof(timestamp), "%Y-%m-%dT%H:%M:%SZ", &utc);
        snprintf(topic, sizeof(topic), "smartdc/%s/telemetry", DEVICE_ID);
        snprintf(payload, sizeof(payload), "{\"device_id\":\"%s\",\"message_id\":\"%lu-%lu\",\"timestamp\":\"%s\",\"temperature_c\":%.2f,\"cpu_pct\":null,\"source\":\"device\"}", DEVICE_ID, (unsigned long)bootId, sequence++, timestamp, temperature);
        mqtt.publish(topic, payload, false);  // PubSubClient publishing is QoS 0
      }
    }
    digitalWrite(FAN_DRIVER_PIN, fanOn ? HIGH : LOW);
  }
  // Bound network retries; the local decision remains in this firmware.
  if (WiFi.status() == WL_CONNECTED && time(nullptr) > 1700000000 && !mqtt.connected() && now - lastReconnect > 10000) {
    lastReconnect = now;
    mqtt.connect(DEVICE_ID, MQTT_USER, MQTT_PASSWORD);
  }
  if (mqtt.connected()) mqtt.loop();
  delay(5);
}
