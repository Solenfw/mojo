import type { Metadata } from 'next'
import { ThemeSync } from '@/components/theme-toggle'
import { THEME_SCRIPT } from '@/lib/theme'
import './globals.css'

export const metadata: Metadata = {
  title: 'Mojo',
  description: 'AI-powered Japanese language learning',
}

export default function RootLayout({
  children,
}: {
  children: React.ReactNode
}) {
  return (
    // The theme script sets <html>'s class before React hydrates, hence suppressHydrationWarning.
    <html lang="en" suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: THEME_SCRIPT }} />
      </head>
      <body className="font-sans">
        <ThemeSync />
        {children}
      </body>
    </html>
  )
}
