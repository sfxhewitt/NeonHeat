// Lists the levels that are really there, so the game only offers what it can load. Runs before every build.
import { existsSync, readdirSync, writeFileSync } from 'node:fs';
const dir = new URL('../public/assets/levels/', import.meta.url).pathname;
const order = ['lantern', 'choir', 'tower', 'helipad'];
const have = readdirSync(dir).filter((d) => existsSync(`${dir}${d}/level.json`));
const levels = order.filter((id) => have.includes(id));
writeFileSync(`${dir}index.json`, `${JSON.stringify({ levels })}\n`);
console.info(`levels: ${levels.join(', ') || 'none'}`);
