import type { Config } from "tailwindcss";

const config: Config = {
  darkMode: ["class"],
  content: [
    "./app/**/*.{js,ts,jsx,tsx,mdx}",
    "./components/**/*.{js,ts,jsx,tsx,mdx}",
    "./hooks/**/*.{js,ts,jsx,tsx,mdx}",
    "./lib/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        bg: {
          main: "#07152F",
          sidebar: "#061329",
          card: "#10284A",
          cardAlt: "#142E52",
        },
        brand: {
          blue: "#3289F6",
          cyan: "#39C9E8",
          green: "#19D69A",
          orange: "#F6A43A",
          red: "#F05A72",
        },
        text: {
          primary: "#F5F8FF",
          secondary: "#A8B8D0",
        },
      },
      fontFamily: {
        sans: ["var(--font-inter)", "system-ui", "sans-serif"],
      },
    },
  },
  plugins: [],
};

export default config;
