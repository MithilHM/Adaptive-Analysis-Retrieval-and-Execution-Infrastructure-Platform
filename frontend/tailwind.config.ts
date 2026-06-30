import type { Config } from 'tailwindcss'

const config: Config = {
  content: [
    './pages/**/*.{js,ts,jsx,tsx,mdx}',
    './components/**/*.{js,ts,jsx,tsx,mdx}',
    './app/**/*.{js,ts,jsx,tsx,mdx}',
  ],
  theme: {
    extend: {
      colors: {
        lightbg: '#F8F9FA',
        lightsurface: '#FFFFFF',
        lightborder: '#E5E7EB',
        accent: {
          DEFAULT: '#4F46E5', // Indigo
          glow: 'rgba(79, 70, 229, 0.08)'
        },
        success: {
          DEFAULT: '#10B981', // Emerald
          glow: 'rgba(16, 185, 129, 0.08)'
        },
        warning: {
          DEFAULT: '#F59E0B', // Amber
          glow: 'rgba(245, 158, 11, 0.08)'
        },
        error: {
          DEFAULT: '#EF4444', // Red
          glow: 'rgba(239, 68, 68, 0.08)'
        },
        text: {
          primary: '#1F2937',
          secondary: '#6B7280'
        }
      },
      fontFamily: {
        mono: ['var(--font-jetbrains-mono)', 'JetBrains Mono', 'monospace'],
        sans: ['var(--font-roboto)', 'Roboto', 'Arial', 'sans-serif'],
      },
      animation: {
        'pulse-fast': 'pulse 1.5s cubic-bezier(0.4, 0, 0.6, 1) infinite',
        'glow-pulse': 'glowPulse 2s infinite alternate',
      },
      keyframes: {
        glowPulse: {
          '0%': { boxShadow: '0 0 4px rgba(79, 70, 229, 0.1)' },
          '100%': { boxShadow: '0 0 16px rgba(79, 70, 229, 0.3)' },
        }
      }
    },
  },
  plugins: [],
}

export default config;
