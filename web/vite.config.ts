import { defineConfig } from "vite";

// base "./" so the built site works from any sub-path (GitHub Pages) or the root (Cloudflare Pages).
export default defineConfig({ base: "./" });
