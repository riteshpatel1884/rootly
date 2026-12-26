import "./globals.css";

export const metadata = {
  title: "Rootly: prompt injection eval",
  description: "Attack results before and after guardrails",
};

export default function RootLayout({ children }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
