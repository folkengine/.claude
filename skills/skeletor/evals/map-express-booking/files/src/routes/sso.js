import { Router } from "express";
import { exchangeCode, loginUrl } from "../services/identity.js";

const router = Router();
router.get("/login", (_req, res) => res.redirect(loginUrl()));
router.get("/callback", async (req, res) => {
  req.session.user = await exchangeCode(req.query.code);
  res.redirect("/");
});
router.post("/logout", (req, res) => {
  req.session = null;
  res.status(204).end();
});
export default router;
