import { cpSync, createReadStream, existsSync, statSync } from "node:fs";
import { extname, join, normalize } from "node:path";
import { defineConfig } from "vite";

const dataDir = join(process.cwd(), "data");

function serveData() {
  return {
    name: "serve-data",
    configureServer(server) {
      server.middlewares.use("/data", (req, res, next) => {
        const rel = decodeURIComponent((req.url || "/").split("?")[0]).replace(/^\/+/, "");
        const file = normalize(join(dataDir, rel));
        if (!file.startsWith(dataDir) || !existsSync(file) || !statSync(file).isFile()) {
          next();
          return;
        }
        res.setHeader("Content-Type", extname(file) === ".json" ? "application/json" : "text/plain");
        createReadStream(file).pipe(res);
      });
    },
    closeBundle() {
      const dest = join(process.cwd(), "dist", "data");
      cpSync(dataDir, dest, {
        recursive: true,
        filter: (source) => !source.includes(`${dataDir}/raw`) && !source.endsWith("/raw"),
      });
    },
  };
}

export default defineConfig({
  base: "./",
  plugins: [serveData()],
  build: {
    outDir: "dist",
    emptyOutDir: true,
  },
});
