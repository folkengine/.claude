import { query } from "../db/pool.js";

export const list = async ({ limit = 100 } = {}) =>
  (await query("select * from floors order by id limit $1", [Math.min(Number(limit), 500)])).rows;
export const get = async (id) => (await query("select * from floors where id = $1", [id])).rows[0];
export const create = async (body) =>
  (await query("insert into floors (name, floor_id) values ($1, $2) returning *", [body.name, body.floorId ?? null])).rows[0];
export const remove = async (id) => query("delete from floors where id = $1", [id]);
