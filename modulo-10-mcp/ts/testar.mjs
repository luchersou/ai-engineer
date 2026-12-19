// `npm test` passa por aqui. No Windows, um terminal aberto em "c:\..." (minusculo) faz o vitest
// carregar duas copias de si mesmo, e nenhum teste roda. Este lancador so troca para "C:\...".
import { spawnSync } from "node:child_process";
import { join } from "node:path";

const raiz = process.cwd().replace(/^[a-z]:/, (d) => d.toUpperCase());
const vitest = join(raiz, "node_modules", "vitest", "vitest.mjs");
const { status } = spawnSync(process.execPath, [vitest, "run", ...process.argv.slice(2)], { cwd: raiz, stdio: "inherit" });
process.exit(status ?? 1);
