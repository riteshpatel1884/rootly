import "./globals.css";

export const metadata = {
  title: "Rootly — AI debugging agent",
  description: "Evidence-based root-cause analysis for your repositories",
};

// Runs before first paint so the saved (or system) theme is applied with no flash.
const themeScript = `(function(){try{var t=localStorage.getItem("rootly.theme");if(t!=="light"&&t!=="dark"){t=window.matchMedia("(prefers-color-scheme: light)").matches?"light":"dark"}document.documentElement.setAttribute("data-theme",t)}catch(e){document.documentElement.setAttribute("data-theme","dark")}})();`;

export default function RootLayout({ children }) {
  return (
    <html lang="en" data-theme="dark" suppressHydrationWarning>
      <head>
        <meta name="viewport" content="width=device-width, initial-scale=1" />
        <script dangerouslySetInnerHTML={{ __html: themeScript }} />
      </head>
      <body>{children}</body>
    </html>
  );
}