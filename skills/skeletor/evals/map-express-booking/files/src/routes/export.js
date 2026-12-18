import { Router } from "express";
import { query } from "../db/pool.js";

const router = Router();
router.get("/admin/export.csv", async (_req, res) => {
  const { rows } = await query("select day, desk_id, user_id from bookings order by day");
  res.type("text/csv").send(rows.map((r) => [r.day, r.desk_id, r.user_id].join(",")).join("\n"));
});
export default router;
