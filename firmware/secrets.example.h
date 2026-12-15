// Copy to secrets.h. Keep secrets.h outside version control.
// Install the broker's CA certificate, and use a broker account limited to this device's topic.
const char* WIFI_SSID = "YOUR_WIFI";
const char* WIFI_PASSWORD = "YOUR_WIFI_PASSWORD";
const char* MQTT_HOST = "YOUR_BROKER_HOST";
const char* MQTT_USER = "YOUR_DEVICE_USER";
const char* MQTT_PASSWORD = "YOUR_DEVICE_PASSWORD";
const char* DEVICE_ID = "rack-a-01";
const char* BROKER_CA = R"CERT(-----BEGIN CERTIFICATE-----
REPLACE_WITH_YOUR_BROKER_CA
-----END CERTIFICATE-----)CERT";
