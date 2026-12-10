import type { Metadata } from "next";
import "./globals.css";
export const metadata: Metadata={title:"Seedwise — grow with confidence",description:"Identify seeds and get a personalized, science-backed germination plan."};
export default function RootLayout({children}:{children:React.ReactNode}){return <html lang="en"><body>{children}</body></html>}
