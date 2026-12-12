// FIXTURE sketch: temperature display with an OLED screen (Arduino Uno).
// Wiring: OLED + SHT31 share I2C (SDA=A4, SCL=A5), both powered from 5V/GND.
// FIXTURE: the OLED address (0x3C) depends on the module; some use 0x3D.

#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>
#include <Adafruit_SHT31.h>

const uint8_t SCREEN_WIDTH = 128;
const uint8_t SCREEN_HEIGHT = 64;
const uint8_t OLED_ADDRESS = 0x3C;   // FIXTURE
const uint8_t SHT31_ADDRESS = 0x44;  // library default (SHT31_DEFAULT_ADDR)

Adafruit_SSD1306 display(SCREEN_WIDTH, SCREEN_HEIGHT, &Wire, -1);
Adafruit_SHT31 sht31;

void setup() {
  Serial.begin(9600);
  if (!display.begin(SSD1306_SWITCHCAPVCC, OLED_ADDRESS)) {
    Serial.println(F("OLED not found"));
    for (;;) {}
  }
  if (!sht31.begin(SHT31_ADDRESS)) {
    Serial.println(F("SHT31 not found"));
  }
  display.setTextColor(SSD1306_WHITE);
}

void loop() {
  float t = sht31.readTemperature();
  float h = sht31.readHumidity();

  display.clearDisplay();
  display.setTextSize(1);
  display.setCursor(0, 0);
  display.println(F("Temperature"));
  display.setTextSize(2);
  display.setCursor(0, 16);
  if (isnan(t)) {
    display.println(F("--.- C"));
  } else {
    display.print(t, 1);
    display.println(F(" C"));
  }
  display.setTextSize(1);
  display.setCursor(0, 48);
  display.print(F("Humidity "));
  if (!isnan(h)) {
    display.print(h, 0);
    display.print(F("%"));
  }
  display.display();
  delay(1000);
}
