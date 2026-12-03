import type { Config } from "tailwindcss";
const config: Config = {
  content: ["./app/**/*.{js,ts,jsx,tsx,mdx}", "./components/**/*.{js,ts,jsx,tsx,mdx}"],
  theme: { extend: { colors: { museum: { navy: "#0F172A", amber: "#F59E0B", sky: "#38BDF8" } } } },
  plugins: []
};
export default config;
