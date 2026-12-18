import pg from "pg";

const pool = new pg.Pool({ connectionString: process.env.DATABASE_URL, max: 8 });
export const query = (text, params) => pool.query(text, params);
export const end = () => pool.end();
