import type { Metadata } from 'next'
import { Inter, Unbounded } from 'next/font/google'
import Script from 'next/script'
import PlatformTopPadding from '../components/PlatformTopPadding'
import TgRoot from '../components/TgRoot'
import BottomNav from '../components/BottomNav'
import { AnalyticsProvider } from '../components/AnalyticsProvider'
import './globals.css'

export const metadata: Metadata = {
	title: 'MITAI Mini App',
	description: 'Telegram Mini App',
}

export const dynamic = "force-dynamic"

const inter = Inter({ subsets: ['latin'], variable: '--font-inter' })
const unbounded = Unbounded({ subsets: ['latin'], variable: '--font-unbounded' })

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
	return (
		<html lang="en" className={`${inter.variable} ${unbounded.variable}`}>
			<head>
				<Script src="https://telegram.org/js/telegram-web-app.js?59" strategy="afterInteractive" />
			</head>
			<body suppressHydrationWarning>
				<AnalyticsProvider>
					<TgRoot>
						<PlatformTopPadding>
							{children}
						</PlatformTopPadding>
						<BottomNav />
					</TgRoot>
				</AnalyticsProvider>
			</body>
		</html>
	)
}
