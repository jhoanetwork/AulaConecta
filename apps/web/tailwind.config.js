/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      fontFamily: { sans: ["Inter", "ui-sans-serif", "system-ui", "sans-serif"] },
      colors: {
        brand: {
          50: "#EEF2FF", 100: "#E0E7FF", 200: "#C7D2FE", 400: "#818CF8",
          500: "#6366F1", 600: "#4F46E5", 700: "#4338CA", 900: "#1E1B4B",
        },
        mint: { 50: "#ECFDF5", 100: "#D1FAE5", 400: "#34D399", 500: "#10B981", 700: "#047857" },
      },
      boxShadow: { card: "0 1px 3px rgba(16,24,40,.06), 0 1px 2px rgba(16,24,40,.04)" },
    },
  },
  plugins: [],
};
