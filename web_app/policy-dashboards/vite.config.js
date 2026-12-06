import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Same dev port and output folder as the Create React App setup this replaced.
export default defineConfig({
  plugins: [react()],
  server: { port: 3000 },
  preview: { port: 3000 },
  build: { outDir: "build" },
  // *.smoke.jsx rather than *.test.jsx: web_app/ runs Vitest with its default include,
  // which would also collect *.test.* files from this nested app.
  test: { environment: "node", include: ["src/**/*.smoke.{js,jsx}"] },
});
