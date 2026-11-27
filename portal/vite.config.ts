import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Built, the portal is served by the catalog API from one origin. In development the API runs on its own port, and the
// dev server passes these paths through to it.
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      "/entities": "http://localhost:7007",
      "/teams": "http://localhost:7007",
      "/services": "http://localhost:7007",
    },
  },
});
