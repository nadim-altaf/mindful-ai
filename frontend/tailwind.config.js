/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      colors: {
        ink: "#16324f",
        mist: "#f4f9fc",
        teal: "#168f91",
        sky: "#dceff8"
      }
    }
  },
  plugins: []
};
