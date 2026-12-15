import type { Config } from "tailwindcss";

const config: Config = {
  darkMode: "class",
  content: [
    "./src/pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        forest: {
          50: "#eef6f2",
          100: "#d6e9df",
          200: "#afd3c1",
          500: "#2d6a4f",
          700: "#1b4332",
          800: "#143326",
          900: "#0d2219",
        },
        sand: {
          50: "#fbf9f4",
          100: "#f7f3eb",
          200: "#efe7d8",
          300: "#e2d4bc",
          400: "#c9b38f",
        },
        graphite: {
          700: "#353d39",
          800: "#232926",
          900: "#161a18",
          950: "#0e1110",
        },
        terracotta: {
          500: "#c85a32",
          600: "#a84824",
        },
      },
      fontFamily: {
        sans: ["var(--font-sans)", "system-ui", "sans-serif"],
        arabic: ["var(--font-arabic)", "system-ui", "sans-serif"],
        mono: ["var(--font-mono)", "ui-monospace", "monospace"],
      },
    },
  },
  plugins: [],
};

export default config;
