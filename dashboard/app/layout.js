import "./globals.css";

export const metadata = {
  title: "Rush Truck Centers — Voice AI Dashboard",
  description: "Live analytics for the Rush Truck Centers Voice AI agent",
};

export default function RootLayout({ children }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
