// Bonbon Intranet: ESP32 als eigenes WLAN + Bruecke zum PC ueber USB.
// Alle Zugangsdaten kommen vom PC-Programm und werden im Flash gespeichert.
#include <WiFi.h>
#include <WiFiUdp.h>
#include <Preferences.h>
#include <esp_rom_crc.h>

enum { HELLO = 1, CONFIG, OPEN, DATA, CLOSE, ACK, BAUD, SCAN, PING, STATUS, OPENED };
const int MAXP = 1024, SLOTS = 8;
struct Slot { bool used; uint8_t id; WiFiClient c; } slots[SLOTS];
WiFiServer web(80, 8);
WiFiUDP dns;
Preferences prefs;
String apSsid, apPass, staSsid, staPass;
uint8_t rx[MAXP + 10];
int got = 0;
uint8_t nextId = 128;
uint32_t lastStatus = 0;

void send(uint8_t type, uint8_t id, const uint8_t *p, uint16_t n) {
  uint8_t h[6] = {0xA5, 0x5A, type, id, (uint8_t)n, (uint8_t)(n >> 8)};
  uint32_t crc = esp_rom_crc32_le(0, h + 2, 4);
  if (n) crc = esp_rom_crc32_le(crc, p, n);
  Serial.write(h, 6);
  if (n) Serial.write(p, n);
  Serial.write((uint8_t *)&crc, 4);
}

void startWifi() {
  WiFi.persistent(false);
  WiFi.mode(WIFI_AP_STA);
  WiFi.setSleep(false);
  const char *name = apSsid.length() ? apSsid.c_str() : "Bonbon-Intranet";
  WiFi.softAP(name, apPass.length() >= 8 ? apPass.c_str() : NULL, 1, 0, 8);
  if (staSsid.length()) WiFi.begin(staSsid.c_str(), staPass.c_str());
  else WiFi.disconnect();
}

Slot *find(uint8_t id) {
  for (auto &s : slots) if (s.used && s.id == id) return &s;
  return NULL;
}
Slot *freeSlot() {
  for (auto &s : slots) if (!s.used) return &s;
  return NULL;
}
void drop(Slot &s) { s.c.stop(); s.used = false; }

void handle(uint8_t type, uint8_t id, uint8_t *p, uint16_t n) {
  if (type == HELLO) {
    for (auto &s : slots) if (s.used) drop(s);
    send(HELLO, 0, (const uint8_t *)"Intranet1", 9);
  } else if (type == CONFIG) {
    String *f[4] = {&apSsid, &apPass, &staSsid, &staPass};
    const char *keys[4] = {"as", "ap", "ss", "sp"};
    bool changed = false;
    int pos = 0;
    for (int i = 0; i < 4; i++) {
      String v;
      while (pos < n && p[pos]) v += (char)p[pos++];
      pos++;
      if (v != *f[i]) { *f[i] = v; prefs.putString(keys[i], v); changed = true; }
    }
    if (changed) { WiFi.softAPdisconnect(); startWifi(); }
  } else if (type == OPEN) {
    Slot *s = freeSlot();
    char *host = (char *)p;
    p[n] = 0;
    int l = strlen(host);
    if (s && l < n && s->c.connect(host, atoi(host + l + 1), 5000)) {
      s->used = true; s->id = id; send(OPENED, id, NULL, 0);
    } else send(CLOSE, id, NULL, 0);
  } else if (type == DATA) {
    Slot *s = find(id);
    if (s && s->c.write(p, n) != n) { drop(*s); send(CLOSE, id, NULL, 0); }
  } else if (type == CLOSE) {
    Slot *s = find(id);
    if (s) drop(*s);
  } else if (type == BAUD && n == 4) {
    uint32_t b;
    memcpy(&b, p, 4);
    send(BAUD, 0, p, 4);
    Serial.flush();
    Serial.updateBaudRate(b);
  } else if (type == SCAN) {
    int c = WiFi.scanNetworks();
    String list;
    for (int i = 0; i < c && list.length() < MAXP - 40; i++) list += WiFi.SSID(i) + "\n";
    WiFi.scanDelete();
    send(SCAN, 0, (const uint8_t *)list.c_str(), list.length());
  } else if (type == PING) {
    send(PING, 0, p, n);
  }
}

void readSerial() {
  int budget = 4096;
  while (budget-- > 0 && Serial.available()) {
    uint8_t b = Serial.read();
    if (got == 0 && b != 0xA5) continue;
    if (got == 1 && b != 0x5A) { got = 0; continue; }
    rx[got++] = b;
    if (got < 6) continue;
    uint16_t n = rx[4] | (rx[5] << 8);
    if (n > MAXP) { got = 0; continue; }
    if (got < n + 10) continue;
    uint32_t crc;
    memcpy(&crc, rx + 6 + n, 4);
    got = 0;
    if (crc != esp_rom_crc32_le(0, rx + 2, n + 4)) continue;
    uint16_t size = n + 10;
    handle(rx[2], rx[3], rx + 6, n);
    send(ACK, 0, (uint8_t *)&size, 2);
  }
}

// Jeder Domainname zeigt auf den ESP32; welche Seite kommt, entscheidet der PC
void serveDns() {
  int len = dns.parsePacket();
  if (len <= 0) return;
  uint8_t q[300];
  if (len > 260) { dns.flush(); return; }
  dns.read(q, len);
  if (len < 17 || (q[2] & 0x80) || q[5] != 1) return;
  int e = 12;
  while (e < len && q[e]) e += q[e] + 1;
  if (e + 5 > len) return;
  bool isA = q[e + 1] == 0 && q[e + 2] == 1;
  int end = e + 5;
  q[2] = 0x81; q[3] = 0x80;
  q[6] = 0; q[7] = isA ? 1 : 0;
  q[8] = q[9] = q[10] = q[11] = 0;
  if (isA) {
    IPAddress ip = WiFi.softAPIP();
    uint8_t a[16] = {0xC0, 0x0C, 0, 1, 0, 1, 0, 0, 0, 30, 0, 4, ip[0], ip[1], ip[2], ip[3]};
    memcpy(q + end, a, 16);
    end += 16;
  }
  dns.beginPacket(dns.remoteIP(), dns.remotePort());
  dns.write(q, end);
  dns.endPacket();
}

void setup() {
  Serial.setRxBufferSize(16384);
  Serial.setTxBufferSize(4096);
  Serial.begin(115200);
  prefs.begin("intranet");
  apSsid = prefs.getString("as", "");
  apPass = prefs.getString("ap", "");
  staSsid = prefs.getString("ss", "");
  staPass = prefs.getString("sp", "");
  startWifi();
  web.begin();
  dns.begin(53);
}

void loop() {
  readSerial();
  serveDns();
  Slot *f = freeSlot();
  if (f && web.hasClient()) {
    f->c = web.accept();
    f->used = true;
    f->id = nextId;
    nextId = nextId == 255 ? 128 : nextId + 1;
    send(OPEN, f->id, NULL, 0);
  }
  static uint8_t buf[MAXP];
  for (auto &s : slots) {
    if (!s.used) continue;
    int n = s.c.available();
    if (n > 0) {
      n = s.c.read(buf, min(n, MAXP));
      if (n > 0) send(DATA, s.id, buf, n);
    } else if (!s.c.connected()) {
      send(CLOSE, s.id, NULL, 0);
      drop(s);
    }
    readSerial();
  }
  if (millis() - lastStatus > 2000) {
    lastStatus = millis();
    String t = String(WiFi.status() == WL_CONNECTED) + "|" + WiFi.localIP().toString() + "|" + WiFi.softAPgetStationNum();
    send(STATUS, 0, (const uint8_t *)t.c_str(), t.length());
  }
}
