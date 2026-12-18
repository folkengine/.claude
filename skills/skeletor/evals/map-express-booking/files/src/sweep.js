import { releaseNoShows } from "./services/bookings.js";
import { end } from "./db/pool.js";

const freed = await releaseNoShows(new Date());
console.log(`freed ${freed} desks`);
await end();
