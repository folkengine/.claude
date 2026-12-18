import { WebSocketServer } from "ws";
import { events } from "./services/bookings.js";

// Browsers send {"watch": <floorId>} and then get {"deskId", "day", "state"} for that floor.
export function attachLive(server) {
  const wss = new WebSocketServer({ server, path: "/live" });
  wss.on("connection", (socket) => {
    let floor = null;
    socket.on("message", (raw) => {
      try { floor = JSON.parse(raw).watch ?? null; } catch { socket.close(1003); }
    });
    const push = (e) => e.floorId === floor && socket.send(JSON.stringify({ deskId: e.deskId, day: e.day, state: e.state }));
    events.on("change", push);
    socket.on("close", () => events.off("change", push));
  });
}
