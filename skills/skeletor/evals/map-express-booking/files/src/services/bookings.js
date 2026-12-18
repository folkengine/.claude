import { EventEmitter } from "node:events";
import { query } from "../db/pool.js";
import { sendMail } from "./mail.js";

export const events = new EventEmitter();
const GRACE_MINUTES = 45;

export const forUser = async (userId) =>
  (await query("select id, desk_id, day, checked_in_at from bookings where user_id = $1 and day >= current_date order by day", [userId])).rows;

export async function book(user, deskId, day) {
  const { rows } = await query(
    "insert into bookings (desk_id, user_id, day) values ($1, $2, $3) on conflict (desk_id, day) do nothing returning id, desk_id, day, (select floor_id from desks where id = $1) as floor_id",
    [deskId, user.id, day],
  );
  if (!rows[0]) return null;
  events.emit("change", { floorId: rows[0].floor_id, deskId, day, state: "taken" });
  await sendMail(user.email, "Desk booked", `Desk ${deskId} on ${day}`);
  return rows[0];
}

export async function checkIn(userId, id) {
  const { rows } = await query("update bookings set checked_in_at = now() where id = $1 and user_id = $2 returning id, desk_id, day, checked_in_at", [id, userId]);
  if (!rows[0]) throw Object.assign(new Error("no such booking"), { status: 404, expose: true });
  return rows[0];
}

export const cancel = (userId, id) => query("delete from bookings where id = $1 and user_id = $2", [id, userId]);

export async function releaseNoShows(now) {
  const { rowCount } = await query(
    "delete from bookings where day = $1::date and checked_in_at is null and $1::timestamptz > day + interval '9 hours' + make_interval(mins => $2)",
    [now, GRACE_MINUTES],
  );
  return rowCount;
}
