import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}"],
  theme: {
    extend: {
      fontFamily: { sans: ["Inter", "system-ui", "sans-serif"] },
      colors: {
        ink: "#0a0a0a",
        paper: "#fafafa",
        accent: "#e94560",
      },
    },
  },
  plugins: [],
};
export default config;
