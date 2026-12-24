import solid from "@solidjs/vite-plugin";
import { defineConfig } from "vite-plus";
import { orpcPlugin } from "./server/vitePlugin";

export default defineConfig({
  fmt: {
    ignorePatterns: ["server/data/tokens.json", "public/selective-vocab.json"],
  },
  plugins: [solid(), orpcPlugin()],
});
