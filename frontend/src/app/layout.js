export const metadata = {
  title: "Research Agent",
  description: "Research answers with claims you can check",
};

export default function RootLayout({ children }) {
  return (
    <html lang="en">
      <body
        style={{
          margin: 0,
          background: "#f7f9fb",
          color: "#172033",
          fontFamily: "system-ui, sans-serif",
        }}
      >
        {children}
      </body>
    </html>
  );
}