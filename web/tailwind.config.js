/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        solar: {
          emerald: '#059669',
          teal: '#0D9488',
          sky: '#0284C7',
          amber: '#F59E0B',
          violet: '#7C3AED',
        },
      },
      animation: {
        'solar-float': 'solarFloat 12s ease-in-out infinite',
        'solar-glow': 'solarGlow 8s ease-in-out infinite',
        'fade-up': 'fadeUp 0.35s ease-out both',
      },
      keyframes: {
        solarFloat: {
          '0%, 100%': { transform: 'translateY(0px) translateX(0px)' },
          '50%': { transform: 'translateY(-14px) translateX(8px)' },
        },
        solarGlow: {
          '0%, 100%': { opacity: '0.35' },
          '50%': { opacity: '0.6' },
        },
        fadeUp: {
          '0%': { opacity: '0', transform: 'translateY(10px)' },
          '100%': { opacity: '1', transform: 'translateY(0)' },
        },
      },
    },
  },
  plugins: [],
}
