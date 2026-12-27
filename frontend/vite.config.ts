import { defineConfig, type Plugin } from "vite";
import { gzipSync } from "node:zlib";
import react from "@vitejs/plugin-react";
import { realpathSync } from "node:fs";
import { fileURLToPath } from "node:url";

// Compress only the immutable public bundles, once, on the build machine.
// The normal files remain usable in the APK, static hosting and Range requests.
function compressedWebAssets(): Plugin {
  return {
    name: "kadian-compressed-assets",
    apply: "build",
    enforce: "post",
    generateBundle: {
      order: "post",
      handler(_, bundle) {
        for (const entry of Object.values(bundle)) {
          const parts = /^assets\/([\w-]+-[\w-]{8})\.(js|css)$/.exec(entry.fileName);
          if (!parts) continue;
          const input = Buffer.from(entry.type === "chunk" ? entry.code : entry.source);
          if (input.byteLength < 2048 || input.byteLength > 2 * 1024 * 1024) continue;
          const source = gzipSync(input, { level: 9 });
          if (source.byteLength < input.byteLength) {
            this.emitFile({ type: "asset", fileName: "assets/webzip-" + parts[1] + "-" + parts[2] + ".gz", source });
          }
        }
      },
    },
  };
}

export default defineConfig({
  // Windows workspace aliases must resolve to the same root as module paths.
  root: realpathSync(fileURLToPath(new URL(".", import.meta.url))),
  plugins: [react(), compressedWebAssets()],
  base: "./",
  server: { port: 5173, proxy: { "/api": "http://127.0.0.1:8765" } },
  build: { chunkSizeWarningLimit: 800 },
});
