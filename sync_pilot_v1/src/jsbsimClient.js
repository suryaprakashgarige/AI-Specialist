// Lightweight WebSocket client for Python JSBSim 6-DOF bridge (ws://127.0.0.1:8765).
// Automatically falls back to the local in-browser FlightModel when offline.

export class JSBSimClient {
  constructor(url = 'ws://127.0.0.1:8765') {
    this.url = url;
    this.ws = null;
    this.connected = false;
    this.latestState = null;
    this.onStatusChange = null;
    this._reconnectTimer = null;
    this.epoch = 0;
  }

  connect() {
    if (this.ws) return;
    try {
      const ws = new WebSocket(this.url);
      this.ws = ws;

      ws.addEventListener('open', () => {
        this.connected = true;
        if (this.onStatusChange) this.onStatusChange(true);
      });

      ws.addEventListener('message', (evt) => {
        try {
          const parsed = JSON.parse(evt.data);
          if (parsed && typeof parsed.epoch === 'number' && parsed.epoch !== this.epoch) {
            return; // Discard stale packets from before the latest reset / aircraft switch
          }
          this.latestState = parsed;
        } catch {
          // ignore malformed packet
        }
      });

      ws.addEventListener('close', () => {
        this.ws = null;
        this.connected = false;
        this.latestState = null;
        if (this.onStatusChange) this.onStatusChange(false);
        this._scheduleReconnect();
      });

      ws.addEventListener('error', () => {
        ws.close();
      });
    } catch {
      this.ws = null;
      this._scheduleReconnect();
    }
  }

  _scheduleReconnect() {
    if (this._reconnectTimer) return;
    this._reconnectTimer = setTimeout(() => {
      this._reconnectTimer = null;
      this.connect();
    }, 3000);
  }

  send(payload) {
    if (this.ws && this.connected && this.ws.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify(payload));
    }
  }

  sendControls(ctrl) {
    this.send({ type: 'controls', ...ctrl });
  }

  sendReset(spawn, airport) {
    this.epoch += 1;
    this.latestState = null;
    this.send({ type: 'reset', spawn, airport, epoch: this.epoch });
  }

  sendAircraft(aircraft, spawn, airport) {
    this.epoch += 1;
    this.latestState = null;
    this.send({ type: 'aircraft', aircraft, spawn, airport, epoch: this.epoch });
  }
}
