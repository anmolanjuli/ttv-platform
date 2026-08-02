/** @type {import('tailwindcss').Config} */
module.exports = {
  content: ["./src/**/*.{js,ts,jsx,tsx,mdx}"],
  theme: {
    extend: {
      colors: {
        pitch: {
          50: "#f0f7f4",
          100: "#dceee6",
          500: "#1f6b4a",
          700: "#144833",
          900: "#0c2a1e",
        },
        ink: {
          50: "#f6f4ef",
          900: "#1a1c18",
        },
      },
      fontFamily: {
        display: ["var(--font-display)", "Georgia", "serif"],
        sans: ["var(--font-sans)", "system-ui", "sans-serif"],
      },
    },
  },
  plugins: [],
};
