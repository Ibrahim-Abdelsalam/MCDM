/** @type {import('tailwindcss').Config} */
export default {
  darkMode: "class",
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: [
          '"Inter"',
          '-apple-system',
          'BlinkMacSystemFont',
          '"Segoe UI"',
          'Roboto',
          'sans-serif',
        ],
        mono: [
          '"JetBrains Mono"',
          'ui-monospace',
          'SFMono-Regular',
          'Menlo',
          'Monaco',
          'Consolas',
          'monospace',
        ],
      },
      colors: {
        brand: {
          50: "#f0f7f9",
          100: "#ddeaed",
          200: "#b5d5dc",
          300: "#80b6c4",
          400: "#4992a7",
          500: "#005a6d",
          600: "#0f4662",
          700: "#0d3c54",
          800: "#0a2e40",
          900: "#07202d",
          950: "#04141d",
        },
        slateBrand: {
          50: "#f4f6fa",
          100: "#e6eaf3",
          500: "#39466c",
          600: "#2d3755",
          700: "#222a41",
        },
      },
    },
  },
  plugins: [],
};
