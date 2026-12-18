import { Router } from "express";
import * as service from "../services/bookings.js";

const router = Router();

router.get("/mine", async (req, res) => res.json(await service.forUser(req.user.id)));

router.post("/", async (req, res) => {
  const { deskId, day } = req.body;
  if (!/^\d{4}-\d{2}-\d{2}$/.test(day ?? "")) return res.status(400).json({ error: "bad day" });
  const booking = await service.book(req.user, Number(deskId), day);
  booking ? res.status(201).json(booking) : res.status(409).json({ error: "desk is taken" });
});

router.post("/:id/checkin", async (req, res) => res.json(await service.checkIn(req.user.id, Number(req.params.id))));

router.delete("/:id", async (req, res) => {
  await service.cancel(req.user.id, Number(req.params.id));
  res.status(204).end();
});

export default router;
