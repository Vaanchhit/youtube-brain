import type { Config } from "tailwindcss"

export default {
  content: ["./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: "#161616",
        paper: "#fffdf8",
        line: "#ded8cd",
        signal: "#d72638",
        teal: "#127c78",
        citrus: "#e7a500"
      },
      boxShadow: {
        sidebar: "0 18px 60px rgba(20, 20, 20, 0.18)"
      }
    }
  },
  plugins: []
} satisfies Config
