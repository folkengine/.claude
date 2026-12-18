import http from "node:http";
import express from "express";
import cookieSession from "cookie-session";
import { requireLogin, requireRole } from "./middleware/guard.js";
import { mountResource } from "./routes/resource.js";
import bookings from "./routes/bookings.js";
import sso from "./routes/sso.js";
import { attachLive } from "./live.js";
import * as floors from "./services/floors.js";
import * as desks from "./services/desks.js";

export const app = express();
app.use(express.json({ limit: "32kb" }));
app.use(cookieSession({ name: "deskly", keys: [process.env.SESSION_KEY ?? "dev"], maxAge: 8 * 3600e3 }));
app.use(express.static("public"));

app.use("/sso", sso);
app.use("/api", requireLogin);
app.use("/api/bookings", bookings);
mountResource(app, "/api/floors", floors, { write: requireRole("facilities") });
mountResource(app, "/api/desks", desks, { write: requireRole("facilities") });

app.get("/ready", async (_req, res) => {
  await desks.list({ limit: 1 });
  res.send("ok");
});

app.use((err, _req, res, _next) => {
  res.status(err.status ?? 500).json({ error: err.expose ? err.message : "server error" });
});

if (import.meta.url === `file://${process.argv[1]}`) {
  const server = http.createServer(app);
  attachLive(server);
  server.listen(process.env.PORT ?? 3000);
}
