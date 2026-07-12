import { defineConfig } from "vitest/config"

export default defineConfig({
  test: {
    environment: "jsdom",
    globals: true
  },
  resolve: {
    alias: {
      "~api": new URL("./src/api", import.meta.url).pathname,
      "~types": new URL("./src/types.ts", import.meta.url).pathname
    }
  }
})
